"""Isolated integration tests; do not commit or delete shared test data."""
import frappe
from frappe.tests.utils import FrappeTestCase


class TestUserPermissionManager(FrappeTestCase):
    def test_sync_preserves_unmanaged_permissions(self):
        frappe.set_user('Administrator')
        try:
            suffix=frappe.generate_hash(length=8)
            user=f'duplicate-test-{suffix}@example.com'
            frappe.get_doc(dict(doctype='User',email=user,first_name='Duplicate Test',enabled=1,send_welcome_email=0)).insert()
            role=f'Duplicate Test {suffix}'
            frappe.get_doc(dict(doctype='Role',role_name=role)).insert()
            manual=frappe.get_doc(dict(doctype='User Permission',user=user,allow='Role',for_value=role,apply_to_all_doctypes=1)).insert()
            manager=frappe.get_doc(dict(doctype='User Permission Manager',manager_name=f'Test {suffix}',is_active=0,user_field=user,
                user_permission_details=[dict(allow='Role',for_value=role,apply_to_all_doctypes=1)])).insert()
            manager.is_active=1
            with self.assertRaises(frappe.ValidationError):
                manager.create_user_permissions_for_user(user)
            self.assertTrue(frappe.db.exists('User Permission',manual.name))
            self.assertFalse(frappe.db.get_value('User Permission',manual.name,'user_permission_manager'))
        finally:
            frappe.db.rollback()
            frappe.clear_cache()
