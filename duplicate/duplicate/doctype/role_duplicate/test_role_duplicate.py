"""Integration test intended for a disposable Frappe v15 test site."""
import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.permissions import setup_custom_perms
from duplicate.api.role_utils import preview_replication, duplicate_role


class TestRoleDuplicate(FrappeTestCase):
    def test_clone_effective_permissions_without_standard_writes(self):
        frappe.set_user('Administrator')
        savepoint = 'duplicate_role_test'
        frappe.db.savepoint(savepoint)
        try:
            suffix = frappe.generate_hash(length=8)
            source, target = f'Duplicate Test Source {suffix}', f'Duplicate Test Target {suffix}'
            frappe.get_doc(dict(doctype='Role',role_name=source,desk_access=1)).insert()
            standard = frappe.get_all('DocPerm',filters={'parent':'ToDo'},fields=['*'],order_by='name')
            setup_custom_perms('ToDo')
            frappe.get_doc(dict(doctype='Custom DocPerm',parent='ToDo',parenttype='DocType',parentfield='permissions',role=source,permlevel=0,read=1,report=1)).insert()
            p = preview_replication(source,target,include_pages=0,include_reports=0)
            r = duplicate_role(source,target,include_pages=0,include_reports=0,token=p['token'])
            rows = frappe.get_all('Custom DocPerm',filters={'parent':'ToDo','role':target},fields=['read','report','write','permlevel'])
            self.assertEqual(len(rows),1)
            self.assertEqual((rows[0].read,rows[0].report,rows[0].write,rows[0].permlevel),(1,1,0,0))
            self.assertEqual(standard,frappe.get_all('DocPerm',filters={'parent':'ToDo'},fields=['*'],order_by='name'))
            self.assertFalse(frappe.db.exists('DocPerm',{'role':target}))
            self.assertTrue(frappe.db.exists('Permission Operation Log',r['log']))
        finally:
            # A full rollback also releases the transaction-scoped operation lock.
            frappe.db.rollback()
            frappe.clear_cache()
