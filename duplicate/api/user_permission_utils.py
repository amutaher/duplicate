import frappe
from frappe import _
from duplicate.services.permissions import require_manager
from duplicate.duplicate.doctype.user_permission_manager.user_permission_manager import get_manager, require_tracking_field


@frappe.whitelist()
def get_available_permission_managers():
    require_manager()
    managers=frappe.get_all('User Permission Manager',filters={'is_active':1},fields=['name','manager_name','description','user_field'],order_by='manager_name')
    for row in managers:
        row.permission_count=frappe.db.count('User Permission Details',{'parent':row.name,'parenttype':'User Permission Manager'})
    return managers


@frappe.whitelist()
def get_user_permissions_summary(user_email):
    require_manager(); require_tracking_field()
    rows=frappe.db.sql('''SELECT up.name,up.allow,up.for_value,up.applicable_for,
        up.apply_to_all_doctypes,up.apply_to_all_doctypes AS apply_to_all,up.is_default,up.user_permission_manager,upm.manager_name
        FROM `tabUser Permission` up LEFT JOIN `tabUser Permission Manager` upm ON up.user_permission_manager=upm.name
        WHERE up.user=%s ORDER BY up.allow,up.for_value''',user_email,as_dict=True)
    return dict(managed_permissions=[r for r in rows if r.user_permission_manager],manual_permissions=[r for r in rows if not r.user_permission_manager],total_permissions=len(rows))


@frappe.whitelist(methods=['POST'])
def bulk_apply_permission_manager(manager_name,user_emails):
    doc=get_manager(manager_name,'write')
    users=frappe.parse_json(user_emails) if isinstance(user_emails,str) else user_emails
    if not isinstance(users,list) or not users or len(users)>500:
        frappe.throw(_('Select 1–500 users'))
    results=[]
    for user in dict.fromkeys(users):
        doc.create_user_permissions_for_user(user)
        results.append(dict(user=user,success=True,message=_('Permissions applied successfully')))
    return dict(results=results)


@frappe.whitelist(methods=['POST'])
def remove_permission_manager_from_user(manager_name,user_email):
    count=get_manager(manager_name,'write').remove_existing_managed_permissions(user_email)
    return dict(success=True,deleted_count=count,message=_('Removed {0} managed permissions').format(count))


@frappe.whitelist()
def get_permission_manager_preview(manager_name):
    doc=get_manager(manager_name)
    return dict(manager_details=dict(name=doc.name,manager_name=doc.manager_name,description=doc.description,is_active=doc.is_active,user_field=doc.user_field),
        permission_details=[{k:r.get(k) for k in ('allow','for_value','applicable_for','apply_to_all_doctypes','is_default','hide_descendants')} for r in doc.user_permission_details],
        target_users=doc.get_target_users(),target_user_count=len(doc.get_target_users()))


@frappe.whitelist(methods=['POST'])
def sync_all_permission_managers():
    require_manager()
    names=frappe.get_all('User Permission Manager',filters={'is_active':1},pluck='name')
    results=[]
    for name in names:
        get_manager(name,'write').sync_user_permissions()
        results.append(dict(manager=name,success=True,message=_('Synced successfully')))
    return dict(results=results,total_managers=len(names),success_count=len(results))


@frappe.whitelist()
def get_permission_statistics():
    require_manager();require_tracking_field()
    total=frappe.db.count('User Permission Manager');active=frappe.db.count('User Permission Manager',{'is_active':1})
    perms=frappe.db.count('User Permission');managed=frappe.db.count('User Permission',{'user_permission_manager':['!=','']})
    return dict(total_managers=total,active_managers=active,inactive_managers=total-active,total_permissions=perms,managed_permissions=managed,manual_permissions=perms-managed,
        users_with_permissions=frappe.db.sql('SELECT COUNT(DISTINCT user) FROM `tabUser Permission`')[0][0],
        common_permissions=frappe.db.sql('SELECT `allow`,COUNT(*) AS count FROM `tabUser Permission` GROUP BY `allow` ORDER BY count DESC LIMIT 5',as_dict=True))
