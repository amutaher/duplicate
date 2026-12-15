# Copyright (c) 2025, sammish and contributors
# For license information, please see license.txt
from contextlib import contextmanager
import frappe
from frappe import _
from frappe.model.document import Document
from duplicate.services.permissions import require_manager


def ensure_tracking_field():
    """Schema changes belong to install/migrate, not request transactions."""
    from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
    field = frappe.db.get_value('Custom Field',{'dt':'User Permission','fieldname':'user_permission_manager'},['fieldtype','options'],as_dict=True)
    if field:
        if field.fieldtype != 'Link' or field.options != 'User Permission Manager':
            frappe.throw(_('Existing user_permission_manager Custom Field has an incompatible type.'))
        if frappe.db.has_column('User Permission','user_permission_manager'):
            return
    create_custom_fields({'User Permission':[dict(fieldname='user_permission_manager',label='User Permission Manager',
        fieldtype='Link',options='User Permission Manager',hidden=1,read_only=1,no_copy=1,insert_after="hide_descendants",is_system_generated=1)]},ignore_validate=True)


def require_tracking_field():
    if not frappe.db.has_column('User Permission','user_permission_manager'):
        frappe.throw(_('Run bench migrate to install User Permission Manager tracking field.'))


@contextmanager
def managed_delete(manager):
    old=frappe.flags.get('duplicate_managed_delete')
    frappe.flags.duplicate_managed_delete=manager
    try:
        yield
    finally:
        frappe.flags.duplicate_managed_delete=old


class UserPermissionManager(Document):
    def validate(self):
        require_manager()
        if not self.user_permission_details:
            frappe.throw(_('Please add at least one User Permission Detail'))
        seen=set(); defaults=set()
        for detail in self.user_permission_details:
            if detail.apply_to_all_doctypes:
                detail.applicable_for=None
            elif not detail.applicable_for:
                frappe.throw(_("Select Applicable For or explicitly enable Apply To All DocTypes."))
            key=(detail.allow,detail.for_value,detail.applicable_for or '')
            if key in seen:
                frappe.throw(_('Duplicate permission entry'))
            seen.add(key)
            if detail.is_default:
                if detail.allow in defaults:
                    frappe.throw(_('Only one default per DocType is allowed'))
                defaults.add(detail.allow)

    def on_update(self):
        if self.is_active and (self.is_new() or self.has_value_changed('is_active') or self.has_value_changed('user_field') or self.has_value_changed('user_permission_details')):
            previous=self.get_doc_before_save()
            self.sync_user_permissions()
            # Preserve grants to other explicitly assigned users; only move primary assignment.
            if previous and previous.user_field and previous.user_field!=self.user_field:
                self.remove_existing_managed_permissions(previous.user_field)

    def get_target_users(self):
        return [self.user_field] if self.user_field else []

    def sync_user_permissions(self):
        require_manager()
        if not self.is_active:
            return
        for user in self.get_target_users():
            self.create_user_permissions_for_user(user)

    def create_user_permissions_for_user(self,user):
        require_manager(); require_tracking_field()
        self.validate()
        if not self.is_active or not frappe.db.get_value('User',user,'enabled'):
            frappe.throw(_('Active manager and valid User required'))
        # Delete stale managed rows only; never adopt or replace manual or foreign-manager rows.
        existing=frappe.get_all('User Permission',filters={'user':user,'user_permission_manager':self.name},fields=['name','allow','for_value','applicable_for'])
        desired={(d.allow,d.for_value,d.applicable_for or '') for d in self.user_permission_details}
        with managed_delete(self.name):
            for r in existing:
                if (r.allow,r.for_value,r.applicable_for or '') not in desired:
                    frappe.delete_doc('User Permission',r.name,ignore_permissions=True)
        for detail in self.user_permission_details:
            self.create_user_permission(user,detail)

    def create_user_permission(self,user,detail):
        require_tracking_field()
        filters=dict(user=user,allow=detail.allow,for_value=detail.for_value)
        candidates=frappe.get_all('User Permission',filters=filters,fields=['name','applicable_for','user_permission_manager'])
        matches=[r for r in candidates if (r.applicable_for or '')==(detail.applicable_for or '')]
        if len(matches)>1 or (matches and matches[0].user_permission_manager!=self.name):
            frappe.throw(_('Existing manual, duplicate or other-manager permission for {0}: {1}. Review before syncing.').format(user,detail.allow))
        if detail.is_default:
            defaults=frappe.get_all('User Permission',filters={'user':user,'allow':detail.allow,'is_default':1},fields=['name','user_permission_manager'])
            for row in defaults:
                if matches and row.name==matches[0].name:
                    continue
                if row.user_permission_manager!=self.name:
                    frappe.throw(_('Existing default belongs to another source for {0}.').format(detail.allow))
                frappe.db.set_value('User Permission',row.name,'is_default',0)
        values=dict(**filters,applicable_for=detail.applicable_for or None,
            apply_to_all_doctypes=int(not detail.applicable_for),is_default=detail.is_default or 0,
            hide_descendants=detail.hide_descendants or 0,user_permission_manager=self.name)
        if matches:
            doc=frappe.get_doc('User Permission',matches[0].name)
            doc.update(values);doc.save(ignore_permissions=True)
        else:
            frappe.get_doc(dict(doctype='User Permission',**values)).insert(ignore_permissions=True)

    def remove_existing_managed_permissions(self,user):
        require_tracking_field()
        rows=frappe.get_all('User Permission',filters={'user':user,'user_permission_manager':self.name},pluck='name')
        with managed_delete(self.name):
            for name in rows:
                frappe.delete_doc('User Permission',name,ignore_permissions=True)
        return len(rows)

    def ensure_user_permission_custom_field(self):
        # Compatibility with older callers; never perform DDL here.
        require_tracking_field()

    def on_trash(self):
        require_manager();require_tracking_field()
        with managed_delete(self.name):
            for name in frappe.get_all('User Permission',filters={'user_permission_manager':self.name},pluck='name'):
                frappe.delete_doc('User Permission',name,ignore_permissions=True)

    def missing_count(self):
        require_tracking_field()
        count=0
        for user in self.get_target_users():
            for d in self.user_permission_details:
                rows=frappe.get_all('User Permission',filters={'user':user,'allow':d.allow,'for_value':d.for_value,'user_permission_manager':self.name},fields=['applicable_for'])
                count+=int(not any((r.applicable_for or '')==(d.applicable_for or '') for r in rows))
        return count

    def check_and_recreate_missing_permissions(self):
        if self.is_active and self.missing_count():
            self.sync_user_permissions()


def get_manager(name,ptype='read'):
    require_manager()
    doc=frappe.get_doc('User Permission Manager',name); doc.check_permission(ptype)
    return doc


@frappe.whitelist(methods=['POST'])
def apply_permission_manager_to_user(manager_name,user_email):
    get_manager(manager_name,'write').create_user_permissions_for_user(user_email)
    return dict(success=True,message=_('Permissions applied successfully'))


@frappe.whitelist()
def get_user_permission_managers_for_user(user_email):
    require_manager();require_tracking_field()
    return frappe.db.sql('''SELECT DISTINCT up.user_permission_manager, upm.manager_name, upm.description
        FROM `tabUser Permission` up JOIN `tabUser Permission Manager` upm ON up.user_permission_manager=upm.name
        WHERE up.user=%s''',user_email,as_dict=True)


@frappe.whitelist()
def check_missing_permissions(manager_name):
    doc=get_manager(manager_name)
    count=doc.missing_count() if doc.is_active else 0
    return dict(missing_count=count,message=_('Found {0} missing permissions').format(count))


@frappe.whitelist(methods=['POST'])
def recreate_missing_permissions(manager_name):
    doc=get_manager(manager_name,'write')
    doc.check_and_recreate_missing_permissions()
    return dict(success=True,message=_('Missing permissions checked and synchronized'))


def prevent_managed_permission_deletion(doc,method=None):
    manager=doc.get('user_permission_manager')
    if manager and frappe.flags.get('duplicate_managed_delete')!=manager and frappe.db.get_value('User Permission Manager',manager,'is_active'):
        frappe.throw(_('This User Permission is managed by {0}. Modify the manager instead.').format(manager))
