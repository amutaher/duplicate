# Copyright (c) 2025, sammish and contributors
# For license information, please see license.txt
import frappe
from frappe import _
from frappe.model.document import Document
from duplicate.api.role_utils import duplicate_role, get_role_details, preview_replication
from duplicate.services.permissions import RIGHTS, require_manager


class RoleDuplicate(Document):
    def validate(self):
        require_manager()
        if self.source_role == self.new_role_name:
            frappe.throw(_('Source and target role must differ'))
        if self.source_role and self.has_value_changed('source_role'):
            self.load_source_role_permissions()

    def load_source_role_permissions(self):
        require_manager()
        details=get_role_details(self.source_role)
        self.set('role_permissions',[])
        for r in details['doctype_permissions']+details['custom_permissions']:
            # Field named import in the original schema; do not use import_data or import_.
            self.append('role_permissions',dict(document_type=r['parent'],permlevel=r['permlevel'],if_owner=r['if_owner'],**{k:r[k] for k in RIGHTS}))
        return details

    def create_new_role(self, token=None):
        require_manager()
        if not self.is_active:
            frappe.throw(_('This replication record is inactive'))
        result=duplicate_role(self.source_role,self.new_role_name,1,self.include_pages,self.include_reports,token)
        return dict(result,status='success',role_name=result['new_role'])


@frappe.whitelist(methods=['POST'])
def load_role_permissions(source_role,role_duplicate_name):
    require_manager()
    doc=frappe.get_doc('Role Duplicate',role_duplicate_name)
    doc.check_permission('write'); doc.source_role=source_role
    doc.load_source_role_permissions(); doc.save()
    return dict(status='success',permissions_count=len(doc.role_permissions))


@frappe.whitelist()
def preview_role_duplicate(role_duplicate_name):
    require_manager()
    doc=frappe.get_doc('Role Duplicate',role_duplicate_name); doc.check_permission('read')
    return preview_replication(doc.source_role,doc.new_role_name,1,doc.include_pages,doc.include_reports)


@frappe.whitelist(methods=['POST'])
def create_role_from_duplicate(role_duplicate_name,token=None):
    require_manager()
    doc=frappe.get_doc('Role Duplicate',role_duplicate_name); doc.check_permission('write')
    return doc.create_new_role(token)


@frappe.whitelist()
def get_role_permissions_preview(source_role):
    require_manager()
    return get_role_details(source_role)


@frappe.whitelist()
def test_doctype_permissions(source_role):
    require_manager()
    return get_role_details(source_role)
