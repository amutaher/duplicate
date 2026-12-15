"""Offline tests with a minimal Frappe DB/Document double; no site is touched."""
import copy
import json
import re
import sys
import types
import unittest
from collections import defaultdict
from unittest.mock import patch


class Row(dict):
    __getattr__ = dict.get
    __setattr__ = dict.__setitem__


class FakeDB:
    def __init__(self):
        self.data=defaultdict(list)
        self.after_commit=types.SimpleNamespace(add=lambda cb:None)
        self.after_rollback=types.SimpleNamespace(add=lambda cb:None)
    def rows(self,table,filters=None):
        filters=filters or {}
        if isinstance(filters, dict):
            return [r for r in self.data[table] if all(r.get(k)==v for k,v in filters.items())]
        def match(row, field, op, value):
            actual = row.get(field)
            if op == '=': return actual == value
            if op == '!=': return actual != value
            if op == 'in': return actual in value
            if op == 'not in': return actual not in value
            if op == 'is': return bool(actual) == (value == 'set')
            if op in ('like','not like'):
                pattern = ''.join('.*' if c=='%' else '.' if c=='_' else re.escape(c) for c in value)
                hit = bool(re.fullmatch(pattern, str(actual or ''), re.I))
                return hit if op == 'like' else not hit
            raise AssertionError(op)
        return [r for r in self.data[table] if all(match(r, *f) for f in filters)]
    def exists(self,table,filters):
        if isinstance(filters,str): filters={'name':filters}
        return bool(self.rows(table,filters))
    def get_value(self,table,name,field):
        rows=self.rows(table,{'name':name} if isinstance(name,str) else name)
        return rows[0].get(field) if rows else None
    def set_value(self,table,name,values):
        self.rows(table,{'name':name})[0].update(values)
    def delete(self,table,filters):
        self.data[table]=[r for r in self.data[table] if r not in self.rows(table,filters)]
    def sql(self,*args,**kwargs): return []


class FakeDoc(Row):
    def __init__(self,values):
        super().__init__(copy.deepcopy(values))
        if self.doctype=='Custom Role':
            self.roles=[Row(r) for r in self.get('roles',[])]
    def as_dict(self): return dict(self)
    def append(self,field,row): self[field].append(Row(row))
    def remove(self,row): self.roles.remove(row)
    def insert(self,ignore_permissions=True):
        self.name=self.name or self.role_name or f'generated-{len(db.data[self.doctype])+1:05}'
        self.save(ignore_permissions=True)
        return self
    def save(self,ignore_permissions=True):
        table=self.doctype
        vals={k:v for k,v in self.items() if k not in ('doctype','roles')}
        rows=db.rows(table,{'name':self.name})
        if rows: rows[0].update(vals)
        else: db.data[table].append(Row(vals))
        if table=='Custom Role':
            db.delete('Has Role',{'parent':self.name,'parenttype':'Custom Role','parentfield':'roles'})
            for i,r in enumerate(self.roles):
                db.data['Has Role'].append(Row(name=r.name or f'{self.name}-{i}',parent=self.name,parenttype='Custom Role',parentfield='roles',role=r.role,idx=i+1))
        return self


def get_doc(arg,name=None):
    if isinstance(arg,dict): return FakeDoc(arg)
    rows=db.rows(arg,{'name':name})
    values=dict(rows[0],doctype=arg)
    if arg=='Custom Role': values['roles']=db.rows('Has Role',{'parent':name,'parenttype':'Custom Role','parentfield':'roles'})
    return FakeDoc(values)


def get_all(table,filters=None,fields=None,order_by=None,pluck=None):
    rows=sorted(db.rows(table,filters),key=lambda r:r.name or '')
    if pluck: return [r[pluck] for r in rows]
    return [Row({k:r.get(k) for k in fields}) if fields and fields!=['*'] else Row(copy.deepcopy(r)) for r in rows]


def setup(parent):
    if not db.rows('Custom DocPerm',{'parent':parent}):
        db.data['Custom DocPerm'] += [Row(copy.deepcopy(r)) for r in db.rows('DocPerm',{'parent':parent})]


def throw(msg): raise RuntimeError(msg)


# The fake is installed only in this standalone test process.
frappe=types.ModuleType('frappe'); utils=types.ModuleType('frappe.utils'); perms=types.ModuleType('frappe.permissions')
perms.rights=('select','read','write','create','delete','submit','cancel','amend','print','email','report','import','export','share')
perms.AUTOMATIC_ROLES=('Administrator','Guest','All','Desk User'); perms.setup_custom_perms=setup
utils.cint=lambda v:int(v or 0)
frappe._=lambda s:s; frappe.throw=throw; frappe.only_for=lambda role:None
frappe.whitelist=lambda *a,**k:lambda fn:fn
frappe.get_all=get_all; frappe.get_doc=get_doc; frappe.get_active_domains=lambda:[]; frappe.clear_cache=lambda:None
frappe.get_meta=lambda name,cached=False:Row(allow_import=1,fields=[Row(permlevel=0),Row(permlevel=1)])
frappe.parse_json=json.loads; frappe.session=Row(user='Administrator'); frappe.flags=Row(); frappe.conf=Row(db_name='test'); frappe.cache=types.SimpleNamespace(lock=lambda *a,**k:types.SimpleNamespace(acquire=lambda **kw:True,owned=lambda:True,release=lambda:None))
sys.modules.update({'frappe':frappe,'frappe.utils':utils,'frappe.permissions':perms})
from duplicate.services.permissions import Snapshot, normalize_source, doc_entry, apply_entries, resource_entry, replicate_plan
from duplicate.api import bulk_permissions as bulk, role_utils


class TestPermissions(unittest.TestCase):
    def setUp(self):
        global db
        db=FakeDB(); frappe.db=db; frappe.flags=Row()
        db.data['Module Def']=[Row(name='Accounts',app_name='erpnext')]
        for name,table,single in [('Invoice',0,0),('Settings',0,1),('Child',1,0),('DocType',0,0)]:
            db.data['DocType'].append(Row(name=name,module='Accounts',istable=table,issingle=single,custom=0,is_submittable=int(name=='Invoice'),restrict_to_domain=None))
        db.data['Role']=[Row(name='Source',role_name='Source',disabled=0,desk_access=1,two_factor_auth=0,restrict_to_domain=None),Row(name='Other',role_name='Other',disabled=0),Row(name='Super Audit',role_name='Super Audit',disabled=0)]
        db.data['DocPerm']=[self.perm('std-1','Invoice','Source',read=1,report=1),self.perm('std-2','Invoice','Other',read=1,write=1),self.perm('std-3','Settings','Other',read=1)]
        db.data['Page']=[Row(name='stock-balance',module='Accounts',system_page=0,standard='Yes'),Row(name='free-page',module='Accounts',system_page=0,standard='Yes'),Row(name='system-page',module='Accounts',system_page=1,standard='Yes')]
        db.data['Report']=[Row(name='Ledger',module='Accounts',disabled=0,is_standard='Yes',report_type='Script Report',ref_doctype='Invoice')]
        db.data['Has Role']=[Row(name='h1',parent='stock-balance',parenttype='Page',parentfield='roles',role='Source'),Row(name='h2',parent='stock-balance',parenttype='Page',parentfield='roles',role='Other'),Row(name='h3',parent='Ledger',parenttype='Report',parentfield='roles',role='Source')]
    def perm(self,name,parent,role,permlevel=0,if_owner=0,**rights):
        return Row(dict({k:0 for k in perms.rights},name=name,parent=parent,role=role,permlevel=permlevel,if_owner=if_owner, parenttype='DocType',parentfield='permissions'),**rights)
    def settings(self,**kwargs):
        return dict(role='Super Audit',kinds=['DocType','Page','Report'],allow_pages=1,**kwargs)
    def test_full_audit_and_idempotence(self):
        s=self.settings(); before=copy.deepcopy(db.data['DocPerm']); p=bulk.preview(s)
        self.assertEqual(p['changed'],4); self.assertFalse(db.data['Custom DocPerm'])
        result=bulk.apply(s,p['token']); self.assertEqual(result['changed'],4)
        self.assertEqual(db.data['DocPerm'],before)
        audit=db.rows('Custom DocPerm',{'role':'Super Audit'})
        self.assertEqual(len(audit),2); self.assertEqual({r['parent']:r['report'] for r in audit},{'Invoice':1,'Settings':0})
        self.assertEqual(bulk.preview(s)['changed'],0)
    def test_existing_override_never_restores_standard(self):
        db.data['Custom DocPerm']=[self.perm('c1','Invoice','Other',read=1)]
        p=bulk.preview(self.settings());bulk.apply(self.settings(),p['token'])
        self.assertFalse(db.rows('Custom DocPerm',{'parent':'Invoice','role':'Source'}))
        self.assertEqual(db.rows('Custom DocPerm',{'name':'c1'})[0]['write'],0)
    def test_audit_dedup_and_higher_level(self):
        db.data['Custom DocPerm']=[self.perm('c1','Invoice','Super Audit',read=1,write=1),self.perm('c2','Invoice','Super Audit',if_owner=1,read=1),self.perm('c3','Invoice','Super Audit',permlevel=2,write=1)]
        s=self.settings(higher_levels=1); p=bulk.preview(s);bulk.apply(s,p['token'])
        rows=db.rows('Custom DocPerm',{'parent':'Invoice','role':'Super Audit'})
        self.assertEqual(sorted(r['permlevel'] for r in rows),[0,1,2]); self.assertTrue(all(r['read'] and not r['write'] and not r['if_owner'] for r in rows))
    def test_owner_scopes_retained_and_duplicate_source_merged(self):
        rows=[self.perm('1','Invoice','Source',read=1),self.perm('2','Invoice','Source',report=1),self.perm('3','Invoice','Source',if_owner=1,write=1),self.perm('4','Invoice','Source',permlevel=1,read=1)]
        normalized=normalize_source(rows,'Source')
        self.assertEqual(len(normalized),3); self.assertFalse(normalized[0]['write']); self.assertTrue(normalized[1]['write']); self.assertTrue(normalized[0]['report'])
    def test_replication_custom_precedence_and_resources(self):
        db.data['Custom DocPerm']=[self.perm('c1','Invoice','Other',read=1), self.perm('c2','Invoice','Source',permlevel=0,read=1)]
        p=role_utils.preview_replication('Source','Clone'); r=role_utils.duplicate_role('Source','Clone',token=p['token'])
        self.assertEqual(r['page_count'],1);self.assertEqual(r['report_count'],1)
        row=db.rows('Custom DocPerm',{'parent':'Invoice','role':'Clone'})[0];self.assertFalse(row['report'])
        self.assertFalse(db.rows('DocPerm',{'role':'Clone'}))
    def test_stale_preview_and_page_optin(self):
        s=self.settings();p=bulk.preview(s);db.data['DocPerm'][0]['write']=1
        with self.assertRaisesRegex(RuntimeError,'stale'):bulk.apply(s,p['token'])
        s['allow_pages']=0;p=bulk.preview(s)
        with self.assertRaisesRegex(RuntimeError,'acknowledge'):bulk.apply(s,p['token'])
    def test_existing_custom_role_preserved_and_dedup(self):
        db.data['Custom Role']=[Row(name='cr1',page='stock-balance')]
        db.data['Has Role'] += [Row(name='h4',parent='cr1',parenttype='Custom Role',parentfield='roles',role='Other'),Row(name='h5',parent='cr1',parenttype='Custom Role',parentfield='roles',role='Super Audit'),Row(name='h6',parent='cr1',parenttype='Custom Role',parentfield='roles',role='Super Audit')]
        s=self.settings();p=bulk.preview(s);bulk.apply(s,p['token'])
        self.assertEqual(sorted(r.role for r in db.rows('Has Role',{'parent':'cr1'})),['Other','Super Audit'])
    def test_filters_and_unrestricted_exclusions(self):
        s=self.settings(app='erpnext',module='Accounts',names=['Page:free-page','DocType:Child','DocType:Invoice']);p=bulk.preview(s)
        self.assertEqual([r['name'] for r in p['rows']],['Invoice']);self.assertEqual(len(p['skipped']),2)
    def test_selected_subset_bound_to_original_preview(self):
        s=self.settings();p=bulk.preview(s)
        with self.assertRaisesRegex(RuntimeError,'Selection'):
            bulk.apply(s,p['token'],['DocType:Missing'])
        r=bulk.apply(s,p['token'],['DocType:Invoice']);self.assertEqual(r['changed'],1)
        self.assertFalse(db.data['Custom Role']);self.assertEqual(len(db.rows('Custom DocPerm',{'role':'Super Audit'})),1)

    def test_non_manager_denied(self):
        with patch.object(frappe,'only_for',side_effect=RuntimeError('Denied')):
            with self.assertRaisesRegex(RuntimeError,'Denied'):bulk.preview(self.settings())
            with self.assertRaisesRegex(RuntimeError,'Denied'):role_utils.duplicate_role('Source','Clone')
    def test_ambiguous_override_skipped(self):
        db.data['Custom Role']=[Row(name='cr1',page='stock-balance'),Row(name='cr2',page='stock-balance')]
        p=bulk.preview(self.settings());self.assertTrue(any(r['name']=='stock-balance' and 'Ambiguous' in r['reason'] for r in p['skipped']))

    def test_dynamic_filters_per_type_and_and_logic(self):
        s=self.settings(resource_filters={
            'DocType': [['DocType','module','in',['Accounts','Stock']],['DocType','name','like','%voice'],['DocType','issingle','=',0]],
            'Report': [['Report','report_type','=','Script Report'],['Report','ref_doctype','=','Invoice']],
            'Page': [['Page','name','=','does-not-exist']],
        })
        p=bulk.preview(s)
        self.assertEqual({(r['kind'],r['name']) for r in p['rows']},{('DocType','Invoice'),('Report','Ledger')})
        r=bulk.apply(s,p['token']);self.assertEqual(r['changed'],2)
        self.assertEqual(bulk.preview(s)['changed'],0)
        self.assertFalse(db.rows('Custom Role',{'page':'stock-balance'}))
    def test_repeated_field_and_empty_result_no_fallback(self):
        s=self.settings(resource_filters={'DocType': [['DocType','name','like','%Invoice%'],['DocType','name','not like','%Invoice%']], 'Report':[['Report','name','=','none']], 'Page':[['Page','name','=','none']]})
        p=bulk.preview(s);self.assertFalse(p['rows']);self.assertFalse(p['skipped'])
        with self.assertRaisesRegex(RuntimeError,'No eligible'):bulk.apply(s,p['token'])
    def test_invalid_dynamic_filters_fail_closed(self):
        bad=[{'DocType':[['DocType','name','like','']]}, {'DocType':[['DocPerm','role','=','Other']]},
             {'Report':[['Report','query','like','%a%']]}, {'Page':[['Page','name','arbitrary','a']]},
             {'Page':[['Page','name','in',[]]]}, {'DocType':[['DocType','issingle','=',2]]},
             {'DocType':[['DocType','issingle','!=',0]]}, {'Other':[]}, {'DocType':[['DocType','name','=',[]]]}]
        for filters in bad:
            with self.subTest(filters=filters), self.assertRaises(RuntimeError):bulk.preview(self.settings(resource_filters=filters))
        self.assertFalse(db.data['Custom DocPerm'])
    def test_dynamic_filter_scope_stale_and_selection(self):
        s=self.settings(resource_filters={'DocType':[['DocType','name','=','Invoice']]})
        p=bulk.preview(s)
        with self.assertRaisesRegex(RuntimeError,'Selection'):bulk.apply(s,p['token'],['DocType:Settings'])
        s['resource_filters']['DocType'][0][3]='Settings'
        with self.assertRaisesRegex(RuntimeError,'stale'):bulk.apply(s,p['token'])
    def test_metadata_change_invalidates_dynamic_scope(self):
        s=self.settings(resource_filters={'Report':[['Report','report_type','=','Script Report']]})
        p=bulk.preview(s);db.data['Report'][0]['report_type']='Query Report'
        with self.assertRaisesRegex(RuntimeError,'stale'):bulk.apply(s,p['token'])
    def test_dynamic_filters_intersect_legacy_scope_and_exclusions(self):
        s=self.settings(module='Accounts',existing='Missing target role',resource_filters={'DocType':[['DocType','name','in',['Invoice','Child','DocType']]],'Page':[['Page','system_page','=',1]],'Report':[['Report','name','is','set']]})
        p=bulk.preview(s)
        self.assertEqual({r['name'] for r in p['rows']},{'Invoice','Ledger'})
        self.assertEqual({r['name'] for r in p['skipped']},{'Child','DocType','system-page'})
        self.assertEqual(bulk.get_filters()['filter_fields']['Page'],['name','page_name','title','module','restrict_to_domain','standard','system_page'])
    def test_combined_target_and_override_state(self):
        db.data['Custom DocPerm']=[self.perm('c1','Invoice','Other',read=1)]
        p=bulk.preview(self.settings(target_state='Missing target role',override_state='Has custom override'))
        self.assertEqual([r['name'] for r in p['rows']],['Invoice'])
        with self.assertRaises(RuntimeError):bulk.preview(self.settings(target_state='invalid'))

    def test_checkbox_and_list_normalization(self):
        from duplicate.services.resource_filters import normalize_filters
        filters=normalize_filters({'DocType':[['DocType','issingle','=',False],['DocType','module','in',['Stock','Accounts','Stock']]]},['DocType'])
        self.assertEqual(filters,{'DocType':[['issingle','=',0],['module','in',['Accounts','Stock']]]})
        with self.assertRaises(ValueError):normalize_filters({'Page':[]},['DocType'])


    def test_explicit_new_role_mode_rejects_existing_role(self):
        with self.assertRaisesRegex(RuntimeError, 'Role already exists'):
            bulk.preview(self.settings(role_mode='New', create_role=1))
        self.assertFalse(db.data['Custom DocPerm'])

    def test_explicit_existing_mode_requires_existing_role(self):
        s=self.settings(role_mode='Existing',create_role=1)
        s['role']='Missing Role'
        with self.assertRaisesRegex(RuntimeError, 'Role does not exist'):
            bulk.preview(s)
        self.assertFalse(db.data['Custom DocPerm'])

    def test_new_role_mode_creates_then_existing_mode_verifies(self):
        s=self.settings(role_mode='New',create_role=0,resource_filters={
            'DocType':[['DocType','name','=','Invoice']],
            'Report':[['Report','name','=','Ledger']],
            'Page':[['Page','name','=','stock-balance']],
        })
        s['role']='New Audit'
        p=bulk.preview(s)
        self.assertTrue(p['create_role'])
        self.assertEqual(p['changed'],3)
        bulk.apply(s,p['token'])
        self.assertTrue(db.exists('Role','New Audit'))
        s['role_mode']='Existing'
        self.assertEqual(bulk.preview(s)['changed'],0)

    def test_new_role_created_between_preview_and_apply_is_rejected(self):
        s=self.settings(role_mode='New');s['role']='New Audit'
        p=bulk.preview(s)
        db.data['Role'].append(Row(name='New Audit',role_name='New Audit',disabled=0))
        with self.assertRaisesRegex(RuntimeError, 'Role already exists'):
            bulk.apply(s,p['token'])
        self.assertFalse(db.data['Custom DocPerm'])

    def test_legacy_create_if_missing_mode_and_invalid_mode(self):
        self.assertFalse(bulk.preview(self.settings(create_role=1))['create_role'])
        with self.assertRaisesRegex(RuntimeError, 'Invalid role mode'):
            bulk.preview(self.settings(role_mode='unknown'))


if __name__=='__main__': unittest.main()
