import frappe
from frappe import _
from duplicate.api.user_permission_utils import get_permission_statistics

def get_context(context):
    frappe.only_for("System Manager")
    context.title = _("User Permission Manager Dashboard")
    context.no_cache = 1
    context.managers = frappe.get_all('User Permission Manager',fields=['name','manager_name','description','is_active','user_field'],order_by='manager_name')
    for row in context.managers:
        row.permission_count=frappe.db.count('User Permission Details',{'parent':row.name,'parenttype':'User Permission Manager'})
    context.stats=get_permission_statistics()
    context.users=frappe.get_all('User',filters={'enabled':1,'user_type':'System User'},fields=['name','full_name'],order_by='full_name')
