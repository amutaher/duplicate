"""Shared v15 permission planner. All writes are custom; caller owns transaction."""
from collections import Counter, defaultdict
import hashlib
import json

import frappe
from frappe import _
from frappe.permissions import AUTOMATIC_ROLES, rights, setup_custom_perms
from frappe.utils import cint

RIGHTS = tuple(rights)
AUDIT = ('read', 'report', 'export')
EXCLUDED = {'DocType', 'DocField', 'DocPerm', 'Custom DocPerm', 'Patch Log', 'Module Def', 'Transaction Log'}
KINDS = ('DocType', 'Page', 'Report')


def require_manager():
    frappe.only_for('System Manager')


def lock_permission_operations():
    """Serialize app writers until DB commit/rollback; fail fast when another is active.

    This lock does not cover native Frappe editors or unrelated custom apps.
    """
    if frappe.flags.get('duplicate_permission_lock'):
        return
    lock = frappe.cache.lock(f'duplicate-permission-operation:{frappe.conf.db_name}', timeout=1800, thread_local=False)
    if not lock.acquire(blocking=False):
        frappe.throw(_('Another bulk permission operation is running. Try again after it finishes.'))
    frappe.flags.duplicate_permission_lock = lock

    def release():
        try:
            if lock.owned():
                lock.release()
        finally:
            frappe.flags.duplicate_permission_lock = None

    frappe.db.after_commit.add(release)
    frappe.db.after_rollback.add(release)


def check_role(role, create=False):
    if not isinstance(role, str) or not role.strip() or role != role.strip() or len(role) > 140:
        frappe.throw(_('Enter a valid role name.'))
    if role in AUTOMATIC_ROLES or role == 'System Manager' or frappe.db.exists('User Type', {'role': role}):
        frappe.throw(_('Automatic roles and System Manager cannot be managed as targets by this tool.'))
    existing = frappe.db.exists('Role', role)
    if not existing and not create:
        frappe.throw(_('Role does not exist: {0}').format(role))
    if existing and frappe.db.get_value('Role', role, 'disabled'):
        frappe.throw(_('The target role is disabled.'))
    return bool(existing)


def grouped(rows, key='parent'):
    out = defaultdict(list)
    for row in rows:
        out[row[key]].append(dict(row))
    return out


def get_rows(table, filters=None):
    return [dict(r) for r in frappe.get_all(table, filters=filters or {}, fields=['*'], order_by='name asc')]


def signature(row):
    return (row.get('role'), cint(row.get('permlevel')), cint(row.get('if_owner')),
            *(cint(row.get(k)) for k in RIGHTS))


def normalize_source(rows, role):
    """Merge duplicates only within identical ownership scope; never widen owner-only rights."""
    result = {}
    for row in rows:
        if row.get('role') != role:
            continue
        key = (cint(row.get('permlevel')), cint(row.get('if_owner')))
        values = result.setdefault(key, {k: 0 for k in RIGHTS})
        for k in RIGHTS:
            values[k] |= int(bool(cint(row.get(k))))
    return [dict(values, permlevel=level, if_owner=owner) for (level, owner), values in sorted(result.items())]


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()


class Snapshot:
    def __init__(self):
        self.domains = set(frappe.get_active_domains())
        self.modules = {r['name']: r.get('app_name') for r in frappe.get_all('Module Def', fields=['name', 'app_name'])}
        self.items = {
            'DocType': frappe.get_all('DocType', fields=['name','module','istable','issingle','custom','is_submittable','restrict_to_domain'], order_by='name'),
            'Page': frappe.get_all('Page', fields=['name','module','system_page','standard','restrict_to_domain'], order_by='name'),
            'Report': frappe.get_all('Report', fields=['name','module','disabled','is_standard','report_type','ref_doctype'], order_by='name'),
        }
        self.standard = grouped(get_rows('DocPerm'))
        self.custom = grouped(get_rows('Custom DocPerm'))
        self.overrides = defaultdict(list)
        for row in get_rows('Custom Role'):
            for kind in ('Page', 'Report'):
                if row.get(kind.lower()):
                    self.overrides[(kind,row[kind.lower()])].append(row)
        self.children = grouped(get_rows('Has Role'))

    def effective(self, name):
        return self.custom[name] or self.standard[name]

    def roles(self, parent, kind):
        return [r for r in self.children[parent] if r.get('parenttype') == kind and r.get('parentfield') == 'roles']

    def exclusion(self, kind, item, include_inactive=False):
        name = item['name']
        if kind == 'DocType':
            if item['istable']:
                return 'Child table'
            if name in EXCLUDED:
                return 'Protected framework DocType'
        if kind == 'Page' and item['system_page']:
            return 'System page'
        if kind == 'Report' and item['disabled']:
            return 'Disabled report'
        if not include_inactive and item.get('restrict_to_domain') and item['restrict_to_domain'] not in self.domains:
            return 'Inactive domain'
        if kind == 'Report' and not include_inactive:
            ref = next((d for d in self.items['DocType'] if d['name'] == item.get('ref_doctype')), None)
            if ref and ref.get('restrict_to_domain') and ref['restrict_to_domain'] not in self.domains:
                return 'Inactive reference domain'
        return None

    def resource(self, kind, item):
        name = item['name']
        overrides = self.overrides[(kind,name)]
        standard = self.roles(name, kind)
        if len(overrides) > 1 or (overrides and overrides[0].get('page') and overrides[0].get('report')):
            return None, standard, [], 'Ambiguous Custom Role documents'
        existing = overrides[0] if overrides else None
        rows = self.roles(existing['name'], 'Custom Role') if existing else standard
        if len(self.children[name]) != len(standard) or (existing and len(self.children[existing['name']]) != len(rows)):
            return existing, standard, rows, 'Ambiguous Has Role parent'
        if not rows:
            return existing, standard, rows, 'Empty override requires review' if existing and standard else 'Unrestricted resource'
        if any(not r.get('role') for r in rows):
            return existing, standard, rows, 'Invalid role row'
        if kind == 'Report' and existing and existing.get('ref_doctype') not in (None,'',item.get('ref_doctype')):
            return existing, standard, rows, 'Reference DocType mismatch'
        return existing, standard, rows, None


def doc_entry(snap, item, role, desired, replace_levels=None):
    name = item['name']
    effective = snap.effective(name)
    target = [r for r in effective if r.get('role') == role]
    untouched = [r for r in target if replace_levels is not None and cint(r.get('permlevel')) not in replace_levels]
    expected = [dict(r, role=role) for r in desired] + untouched
    # Exact semantic comparison includes duplicate counts.
    action = 'Unchanged' if Counter(map(signature,target)) == Counter(map(signature,expected)) else 'Update' if snap.custom[name] else 'Initialize'
    return dict(kind='DocType', name=name, module=item.get('module'), item=dict(item), action=action,
                standard=snap.standard[name], custom=snap.custom[name], expected=expected,
                levels=sorted(replace_levels) if replace_levels is not None else None,
                before=target, other_duplicates=sum(n-1 for n in Counter((r.get('role'),cint(r.get('permlevel')),cint(r.get('if_owner'))) for r in effective if r.get('role') != role).values() if n>1))


def resource_entry(snap, kind, item, role, source=None):
    existing, standard, rows, reason = snap.resource(kind,item)
    if reason:
        return None, reason
    roles = [r['role'] for r in rows]
    # Page direct checks union standard and custom; preserve navigation list exactly.
    if source is not None and source not in roles:
        if kind != 'Page' or source not in [r['role'] for r in standard]:
            return None, 'Source role not granted'
    expected = [r for r in roles if r != role] + [role]
    action = 'Unchanged' if roles.count(role) == 1 else 'Update' if existing else 'Initialize'
    return dict(kind=kind,name=item['name'],module=item.get('module'),item=dict(item),action=action,
                standard=standard,custom=rows if existing else [],override=existing,expected=expected,
                before=roles,other_duplicates=sum(n-1 for r,n in Counter(roles).items() if r != role and n>1)), None


def apply_entries(entries, role):
    """Verify original records and other roles before transaction success."""
    frappe.db.after_rollback.add(lambda: frappe.clear_cache())
    for entry in entries:
        if entry['action'] == 'Unchanged':
            continue
        kind, name = entry['kind'], entry['name']
        if kind == 'DocType':
            if get_rows('DocPerm', {'parent':name}) != entry['standard'] or get_rows('Custom DocPerm', {'parent':name}) != entry['custom']:
                frappe.throw(_('Permissions changed since preview: {0}').format(name))
            setup_custom_perms(name)
            current = get_rows('Custom DocPerm', {'parent':name})
            original = entry['custom'] or entry['standard']
            others = [r for r in current if r['role'] != role]
            if Counter(map(signature,others)) != Counter(map(signature,[r for r in original if r['role'] != role])):
                frappe.throw(_('Standard permission copy failed: {0}').format(name))
            levels = entry['levels']
            selected = [r for r in current if r['role'] == role and (levels is None or cint(r['permlevel']) in levels)]
            # Reuse matching rows and remove only redundant target rows.
            wanted = [r for r in entry['expected'] if levels is None or cint(r['permlevel']) in levels]
            for values in wanted:
                clean = {k:cint(values.get(k)) for k in (*RIGHTS,'permlevel','if_owner')}
                match = next((r for r in selected if cint(r['permlevel']) == clean['permlevel'] and cint(r['if_owner']) == clean['if_owner']),None)
                if match:
                    selected.remove(match)
                    if signature(match) != signature(dict(clean,role=role)):
                        frappe.db.set_value('Custom DocPerm',match['name'],clean)
                else:
                    frappe.get_doc(dict(doctype='Custom DocPerm',parent=name,parenttype='DocType',parentfield='permissions',role=role,**clean)).insert(ignore_permissions=True)
            for row in selected:
                frappe.db.delete('Custom DocPerm',{'name':row['name']})
            final = get_rows('Custom DocPerm',{'parent':name})
            if Counter(map(signature,[r for r in final if r['role']==role])) != Counter(map(signature,entry['expected'])) or [r for r in final if r['role']!=role] != others or get_rows('DocPerm',{'parent':name}) != entry['standard']:
                frappe.throw(_('Permission verification failed: {0}').format(name))
        else:
            field = kind.lower()
            found = get_rows('Custom Role',{field:name})
            old = entry['override']
            if found != ([old] if old else []):
                frappe.throw(_('Custom Role changed: {0}').format(name))
            standard_filters = {'parent':name,'parenttype':kind,'parentfield':'roles'}
            if get_rows('Has Role',standard_filters) != entry['standard']:
                frappe.throw(_('Standard roles changed: {0}').format(name))
            if old:
                doc = frappe.get_doc('Custom Role',old['name'])
                if get_rows('Has Role',{'parent':doc.name,'parenttype':'Custom Role','parentfield':'roles'}) != entry['custom']:
                    frappe.throw(_('Custom roles changed: {0}').format(name))
                kept = False
                for row in list(doc.roles):
                    if row.role == role:
                        if kept:
                            doc.remove(row)
                        kept = True
                if not kept:
                    doc.append('roles',{'role':role})
                doc.save(ignore_permissions=True)
            else:
                args = dict(doctype='Custom Role',roles=[{'role':r} for r in entry['expected']])
                args[field] = name
                if kind == 'Report':
                    args['ref_doctype'] = entry['item'].get('ref_doctype')
                doc = frappe.get_doc(args).insert(ignore_permissions=True)
            final = frappe.get_doc('Custom Role',doc.name)
            if Counter(r.role for r in final.roles) != Counter(entry['expected']) or len(get_rows('Custom Role',{field:name})) != 1 or get_rows('Has Role',standard_filters) != entry['standard']:
                frappe.throw(_('Resource verification failed: {0}').format(name))
    if any(e['action'] != 'Unchanged' for e in entries):
        frappe.db.after_commit.add(lambda: frappe.clear_cache())


def record_operation(role, operation, entries, skipped, settings):
    changed = [e for e in entries if e['action'] != 'Unchanged']
    doc = frappe.get_doc(dict(doctype='Permission Operation Log',target_role=role,operation=operation,
        performed_by=frappe.session.user,changed_count=len(changed),
        details=json.dumps(dict(settings=settings,changes=changed,skipped=skipped),default=str,ensure_ascii=False,indent=2)))
    previous = frappe.flags.get("duplicate_log_insert")
    frappe.flags.duplicate_log_insert = True
    try:
        doc.insert(ignore_permissions=True)
    finally:
        frappe.flags.duplicate_log_insert = previous
    return doc.name


def replicate_plan(source, target, snap=None, include_pages=True, include_reports=True):
    snap = snap or Snapshot()
    entries, skipped = [], []
    for kind, items in snap.items.items():
        if (kind == 'Page' and not include_pages) or (kind == 'Report' and not include_reports):
            continue
        for item in items:
            name = item['name']
            if kind == 'DocType':
                # Protected DocTypes use standard metadata, but cannot be replicated via custom overrides.
                source_rows = snap.standard[name] if name in EXCLUDED else snap.effective(name)
                desired = normalize_source(source_rows,source)
                if not desired:
                    continue
                reason = snap.exclusion(kind,item,True)
                if not reason:
                    entries.append(doc_entry(snap,item,target,desired))
                    continue
            else:
                existing, standard, rows, issue = snap.resource(kind,item)
                source_present = source in [r.get('role') for r in rows] or (kind=='Page' and source in [r.get('role') for r in standard])
                if not source_present:
                    # Ambiguous overrides must be surfaced if any contains source.
                    if issue and any(source in [r.get('role') for r in snap.roles(o['name'],'Custom Role')] for o in snap.overrides[(kind,name)]):
                        skipped.append(dict(kind=kind,name=name,reason=issue))
                    continue
                reason = snap.exclusion(kind,item,True) or issue
                if not reason:
                    entry, reason = resource_entry(snap,kind,item,target,source)
                    if entry:
                        entries.append(entry)
                        continue
            skipped.append(dict(kind=kind,name=name,reason=reason))
    return entries,skipped
