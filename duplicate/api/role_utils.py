"""Role replication through the shared custom-permission engine."""
import frappe
from frappe import _
from frappe.utils import cint
from duplicate.services.permissions import (Snapshot,require_manager,check_role,replicate_plan,
    apply_entries,record_operation,digest,normalize_source,EXCLUDED,lock_permission_operations)
from duplicate.api.bulk_permissions import display


def source_doc(source):
    if not frappe.db.exists('Role',source):
        frappe.throw(_('Source role does not exist'))
    if source in ('Administrator','All','Guest','Desk User'):
        frappe.throw(_('Automatic roles cannot be replicated'))
    doc=frappe.get_doc('Role',source)
    if doc.disabled:
        frappe.throw(_('Disabled roles cannot be replicated'))
    return doc


def prepare(source,target,copy_permissions=True,include_pages=True,include_reports=True):
    doc=source_doc(source)
    if check_role(target,True):
        frappe.throw(_('Target role already exists'))
    options=dict(source=source,target=target,copy_permissions=bool(cint(copy_permissions)),include_pages=bool(cint(include_pages)),include_reports=bool(cint(include_reports)))
    entries,skipped=replicate_plan(source,target,include_pages=options['include_pages'],include_reports=options['include_reports']) if options['copy_permissions'] else ([],[])
    return doc,options,entries,skipped,digest([frappe.session.user,doc.as_dict(),options,entries,skipped])


@frappe.whitelist()
def preview_replication(source_role,new_role_name,copy_permissions=1,include_pages=1,include_reports=1):
    require_manager()
    _,options,entries,skipped,token=prepare(source_role,new_role_name,copy_permissions,include_pages,include_reports)
    return dict(token=token,options=options,skipped=skipped,rows=[dict(kind=e['kind'],name=e['name'],after=display(e,e['expected'])) for e in entries])


@frappe.whitelist(methods=['POST'])
def duplicate_role(source_role,new_role_name,copy_permissions=True,include_pages=True,include_reports=True,token=None):
    require_manager()
    lock_permission_operations()
    doc,options,entries,skipped,current=prepare(source_role,new_role_name,copy_permissions,include_pages,include_reports)
    if token is not None and token!=current:
        frappe.throw(_('Replication preview is stale. Preview again.'))
    new=frappe.get_doc(dict(doctype='Role',role_name=new_role_name,is_custom=0,
        desk_access=doc.desk_access,two_factor_auth=doc.two_factor_auth,restrict_to_domain=doc.restrict_to_domain))
    new.insert(ignore_permissions=True)
    apply_entries(entries,new_role_name)
    log=record_operation(new_role_name,'Replicate Role',entries,skipped,options)
    return dict(success=True,message=_('Role replicated successfully.'),new_role=new.name,log=log,
        permissions_count=sum(len(e['expected']) for e in entries if e['kind']=='DocType'),
        page_count=sum(e['kind']=='Page' for e in entries),report_count=sum(e['kind']=='Report' for e in entries),skipped=skipped)


def copy_role_permissions(source_role,target_role):
    """Compatibility helper: additive to existing target for Page/Report, exact on matched DocTypes."""
    require_manager(); lock_permission_operations(); source_doc(source_role); check_role(target_role)
    if source_role==target_role:
        frappe.throw(_('Source and target must differ'))
    entries,skipped=replicate_plan(source_role,target_role)
    apply_entries(entries,target_role)
    return record_operation(target_role,'Replicate Role',entries,skipped,dict(source=source_role))


@frappe.whitelist()
def get_role_details(role_name):
    require_manager()
    doc=frappe.get_doc('Role',role_name)
    snap=Snapshot(); standard=[]; custom=[]; pages=[]; reports=[]
    for item in snap.items['DocType']:
        name=item['name']; effective=snap.standard[name] if name in EXCLUDED else snap.effective(name)
        dest=custom if snap.custom[name] and name not in EXCLUDED else standard
        dest.extend(dict(r,parent=name,role=role_name) for r in normalize_source(effective,role_name))
    for kind,dest in [('Page',pages),('Report',reports)]:
        for item in snap.items[kind]:
            _,std,rows,issue=snap.resource(kind,item)
            if not issue and (role_name in [r['role'] for r in rows] or kind=='Page' and role_name in [r['role'] for r in std]):
                dest.append(item['name'])
    return dict(role=doc.as_dict(),doctype_permissions=standard,custom_permissions=custom,pages=pages,reports=reports,
                total_permissions=len(standard)+len(custom)+len(pages)+len(reports))


@frappe.whitelist(methods=['POST'])
def bulk_duplicate_roles(roles_data):
    require_manager()
    data=frappe.parse_json(roles_data) if isinstance(roles_data,str) else roles_data
    if not isinstance(data,list) or not data or len(data)>50:
        frappe.throw(_('Select 1–50 roles'))
    results=[]
    for row in data:
        result=duplicate_role(row['source_role'],row['new_role_name'],row.get('copy_permissions',True),row.get('include_pages',True),row.get('include_reports',True))
        results.append(dict(source_role=row['source_role'],new_role_name=row['new_role_name'],result=result))
    return dict(results=results)


@frappe.whitelist()
def get_all_roles_summary():
    require_manager()
    roles=frappe.get_all('Role',fields=['name','disabled','desk_access','two_factor_auth','restrict_to_domain','is_custom'],order_by='name')
    snap=Snapshot()
    from collections import Counter
    standard,custom=Counter(),Counter()
    for item in snap.items['DocType']:
        name=item['name']; rows=snap.standard[name] if name in EXCLUDED else snap.effective(name)
        counts=custom if snap.custom[name] and name not in EXCLUDED else standard
        counts.update(r for r,l,o in {(r['role'],cint(r['permlevel']),cint(r['if_owner'])) for r in rows})
    resource=Counter()
    for kind in ('Page','Report'):
        for item in snap.items[kind]:
            _,std,rows,issue=snap.resource(kind,item)
            if not issue:
                resource.update(set(r['role'] for r in rows) | (set(r['role'] for r in std) if kind=='Page' else set()))
    for row in roles:
        row.update(doctype_permissions=standard[row.name],custom_permissions=custom[row.name],permission_count=standard[row.name]+custom[row.name]+resource[row.name])
    return roles
