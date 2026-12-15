import frappe
from frappe import _
from frappe.model.document import Document


class PermissionOperationLog(Document):
    def validate(self):
        if not self.is_new() or not frappe.flags.get('duplicate_log_insert'):
            frappe.throw(_('Operation logs are written only by the permission engine.'))

    def on_trash(self):
        if not frappe.flags.in_uninstall:
            frappe.throw(_('Operation logs are append-only.'))
