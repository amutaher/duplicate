"""System Manager-only bulk permission preview and apply endpoints."""
import frappe
from frappe import _
from frappe.utils import cint
from duplicate.services.resource_filters import FIELDS, OPERATORS, normalize_filters, matching_names
from duplicate.services.permissions import (AUDIT, RIGHTS, KINDS, Snapshot, require_manager, check_role,
    doc_entry, resource_entry, digest, apply_entries, record_operation, lock_permission_operations)


def parse_settings(settings):
    s = frappe.parse_json(settings) if isinstance(settings,str) else settings
    if not isinstance(s,dict):
        frappe.throw(_('Invalid settings'))
    kinds = s.get('kinds', ['DocType','Report'])
    if not isinstance(kinds,list) or not kinds or not set(kinds) <= set(KINDS):
        frappe.throw(_('Select valid resource types'))
    permissions = s.get('permissions',list(AUDIT))
    if not isinstance(permissions,list) or not set(permissions) <= set(RIGHTS):
        frappe.throw(_('Invalid permission rights'))
    preset = s.get('preset','Audit')
    if preset not in ('Audit','Custom'):
        frappe.throw(_('Invalid permission preset'))
    if preset == 'Audit':
        permissions = list(AUDIT)
    owner = 0 if preset == 'Audit' else cint(s.get('if_owner'))
    if owner and 'report' in permissions:
        frappe.throw(_('Report cannot be combined with If Owner'))
    if 'DocType' in kinds:
        if not set(permissions) & {'read','select','write','create','submit','cancel'}:
            frappe.throw(_('Choose at least one basic permission'))
        if set(permissions) & {'submit','cancel','amend'} and 'write' not in permissions:
            frappe.throw(_('Submit, Cancel and Amend require Write'))
        if 'cancel' in permissions and 'submit' not in permissions:
            frappe.throw(_('Cancel requires Submit'))
        if 'import' in permissions and 'create' not in permissions:
            frappe.throw(_('Import requires Create'))
    names = s.get('names',[])
    if not isinstance(names,list) or any(not isinstance(n,str) for n in names):
        frappe.throw(_('Invalid resource selection'))
    # Explicit mode for Desk; preserve the historical create-if-missing API
    # when role_mode is omitted by external callers.
    mode = s.get('role_mode')
    if mode is not None and mode not in ('New', 'Existing'):
        frappe.throw(_('Invalid role mode'))
    create_role = mode == 'New' if mode is not None else bool(cint(s.get('create_role')))
    result = dict(role=s.get('role'),role_mode=mode,create_role=create_role,kinds=sorted(set(kinds)),
        app=s.get('app') or '',module=s.get('module') or '',search=(s.get('search') or '').strip(),
        origin=s.get('origin') or 'Any',doctype_type=s.get('doctype_type') or 'Any',
        report_type=s.get('report_type') or 'Any',ref_doctype=s.get('ref_doctype') or '',
        existing=s.get('existing') or 'Any',target_state=s.get('target_state') or 'Any',
        override_state=s.get('override_state') or 'Any',names=sorted(set(names)),preset=preset,
        permissions=sorted(set(permissions)),if_owner=owner, higher_levels=bool(cint(s.get('higher_levels'))),
        include_inactive=bool(cint(s.get('include_inactive'))),allow_pages=bool(cint(s.get('allow_pages'))))
    if result['origin'] not in ('Any','Standard','Custom') or result['doctype_type'] not in ('Any','Regular','Single','Submittable') or result['existing'] not in ('Any','Has target role','Missing target role','Has custom override','No custom override'):
        frappe.throw(_('Invalid filter value'))
    if result['target_state'] not in ('Any','Has target role','Missing target role') or result['override_state'] not in ('Any','Has custom override','No custom override'):
        frappe.throw(_('Invalid permission-state filter'))
    try:
        # Preserve the native tuples in normalized settings for the preview token.
        dynamic = normalize_filters(s.get('resource_filters', {}), result['kinds'])
    except ValueError as exc:
        frappe.throw(_(str(exc)))
    result['resource_filters'] = {kind: [[kind, *row] for row in rows] for kind, rows in dynamic.items()}
    return result


def plan(settings):
    s = parse_settings(settings)
    exists = check_role(s['role'],s['create_role'])
    if s['role_mode'] == 'New' and exists:
        frappe.throw(_('Role already exists. Enable Edit Existing to modify it.'))
    snap = Snapshot()
    filtered_names = matching_names(frappe.get_all, normalize_filters(s['resource_filters'], s['kinds']))
    entries, skipped = [], []
    matched = set()
    for kind in s['kinds']:
        for item in snap.items[kind]:
            name = item['name']; key = f'{kind}:{name}'
            if kind in filtered_names and name not in filtered_names[kind]:
                continue
            module = item.get('module') or ''
            custom = bool(item.get('custom')) if kind=='DocType' else item.get('standard' if kind=='Page' else 'is_standard') != 'Yes'
            if s['app'] and snap.modules.get(module) != s['app'] or s['module'] and module != s['module']:
                continue
            if s['search'] and s['search'].casefold() not in name.casefold() or s['names'] and key not in s['names']:
                continue
            if s['origin'] != 'Any' and custom != (s['origin']=='Custom'):
                continue
            if kind=='DocType' and s['doctype_type']!='Any':
                if s['doctype_type']=='Regular' and item['issingle'] or s['doctype_type']=='Single' and not item['issingle'] or s['doctype_type']=='Submittable' and not item['is_submittable']:
                    continue
            if kind=='Report' and (s['report_type']!='Any' and item['report_type']!=s['report_type'] or s['ref_doctype'] and item['ref_doctype']!=s['ref_doctype']):
                continue
            reason = snap.exclusion(kind,item,s['include_inactive'])
            if kind=='DocType':
                rows = snap.effective(name); has_override = bool(snap.custom[name]); has_role = any(r['role']==s['role'] for r in rows)
            else:
                override, standard, rows, issue = snap.resource(kind,item)
                has_override = bool(snap.overrides[(kind,name)])
                has_role = any(r['role']==s['role'] for r in rows)
                reason = reason or issue
            if s['existing']=='Has target role' and not has_role or s['existing']=='Missing target role' and has_role or s['existing']=='Has custom override' and not has_override or s['existing']=='No custom override' and has_override:
                continue
            if (s['target_state']=='Has target role' and not has_role or s['target_state']=='Missing target role' and has_role
                or s['override_state']=='Has custom override' and not has_override or s['override_state']=='No custom override' and has_override):
                continue
            matched.add(key)
            if reason:
                skipped.append(dict(kind=kind,name=name,reason=reason)); continue
            if kind=='DocType':
                permitted = set(s['permissions'])
                if item['issingle']:
                    permitted -= {'report','export','import','create','delete','submit','cancel','amend'}
                if not item['is_submittable']:
                    permitted -= {'submit','cancel','amend'}
                if 'import' in permitted and not frappe.get_meta(name,cached=False).allow_import:
                    permitted.remove('import')
                if not permitted & {'read','select','write','create','submit','cancel'}:
                    skipped.append(dict(kind=kind,name=name,reason='No applicable basic rights')); continue
                levels={0}
                # Audit preset normalizes pre-existing higher rules, without granting new levels by default.
                if s['preset']=='Audit':
                    levels.update(cint(r['permlevel']) for r in rows if r['role']==s['role'])
                if s['higher_levels']:
                    levels.update(cint(f.permlevel) for f in frappe.get_meta(name,cached=False).fields if cint(f.permlevel)>0)
                desired=[]
                for level in sorted(levels):
                    allowed=permitted if level==0 else permitted & {'read','write'}
                    if not allowed:
                        continue
                    desired.append(dict({r:int(r in allowed) for r in RIGHTS},permlevel=level,if_owner=s['if_owner'] if level==0 else 0))
                entry=doc_entry(snap,item,s['role'],desired,{r['permlevel'] for r in desired})
            else:
                entry, reason=resource_entry(snap,kind,item,s['role'])
                if not entry:
                    skipped.append(dict(kind=kind,name=name,reason=reason)); continue
            entries.append(entry)
    missing=set(s['names'])-matched
    if missing:
        frappe.throw(_('Selected resources no longer match filters: {0}').format(', '.join(sorted(missing))))
    token=digest([frappe.session.user,s,exists,entries,skipped])
    return s,exists,entries,skipped,token


def summarize(s, exists, entries, skipped, token):
    return dict(token=token,role=s['role'],create_role=not exists,skipped=skipped,
        rows=[dict(kind=e['kind'],name=e['name'],module=e['module'],action=e['action'],before=display(e,e['before']),after=display(e,e['expected']),other_duplicates=e['other_duplicates']) for e in entries],
        changed=sum(e['action']!='Unchanged' for e in entries))


def display(e, rows):
    if e['kind']!='DocType':
        return ', '.join(rows)
    return '; '.join('L{0}{1}: {2}'.format(cint(r.get('permlevel')),' owner' if cint(r.get('if_owner')) else '', ', '.join(k for k in RIGHTS if cint(r.get(k)))) for r in rows)


@frappe.whitelist()
def get_filters():
    require_manager()
    modules=frappe.get_all('Module Def',fields=['name','app_name'],order_by='name')
    return dict(apps=sorted({m.app_name for m in modules if m.app_name}),modules=modules,rights=RIGHTS,
        filter_fields={kind:list(fields) for kind,fields in FIELDS.items()},filter_operators=OPERATORS)


@frappe.whitelist()
def preview(settings):
    require_manager()
    return summarize(*plan(settings))


@frappe.whitelist(methods=['POST'])
def apply(settings, token, selected=None):
    require_manager()
    lock_permission_operations()
    s,exists,entries,skipped,current=plan(settings)
    if token!=current:
        frappe.throw(_('Preview is stale. Refresh the preview before applying.'))
    if selected is not None:
        selected = frappe.parse_json(selected) if isinstance(selected,str) else selected
        if not isinstance(selected,list) or not selected or any(not isinstance(k,str) for k in selected):
            frappe.throw(_('Select eligible resources from the preview.'))
        keys = {f"{e['kind']}:{e['name']}" for e in entries}
        if not set(selected) <= keys:
            frappe.throw(_('Selection does not match the preview.'))
        entries = [e for e in entries if f"{e['kind']}:{e['name']}" in selected]
        s = dict(s, selected=sorted(set(selected)))
    if any(e['kind']=='Page' and e['action']!='Unchanged' for e in entries) and not s['allow_pages']:
        frappe.throw(_('Explicitly acknowledge Page access and preview again.'))
    if not entries:
        frappe.throw(_('No eligible resources matched the filters.'))
    # Lock existing target role and re-plan; use no explicit commits in web requests.
    if exists:
        frappe.db.sql('SELECT name FROM `tabRole` WHERE name=%s FOR UPDATE',s['role'])
        if plan(settings)[-1]!=current:
            frappe.throw(_('Permissions changed; preview again.'))
    else:
        frappe.get_doc(dict(doctype='Role',role_name=s['role'],desk_access=1,is_custom=0)).insert(ignore_permissions=True)
    apply_entries(entries,s['role'])
    log=record_operation(s['role'],'Bulk Update',entries,skipped,s)
    return dict(log=log,changed=sum(e['action']!='Unchanged' for e in entries),role=s['role'])
