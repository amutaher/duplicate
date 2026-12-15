import frappe
from frappe.core.doctype.role.role import Role
from duplicate.api.role_utils import duplicate_role


class DuplicateRole(Role):
    @frappe.whitelist(methods=['POST'])
    def replicate_role(self, cur_role, new_role, include_pages=0):
        """Keep the standard Frappe v15 RPC contract; use the corrected engine."""
        return duplicate_role(cur_role,new_role,include_pages=include_pages)['new_role']
