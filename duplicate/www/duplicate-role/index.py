import frappe
from frappe import _
from duplicate.api.role_utils import get_all_roles_summary

def get_context(context):
    frappe.only_for("System Manager")
    context.title = _("Replicate Role")
    context.no_cache = 1
    context.roles = [r for r in get_all_roles_summary() if not r.disabled and r.name not in ("Administrator","All","Guest","Desk User")]
