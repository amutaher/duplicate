frappe.ui.form.on('Role Duplicate', {
    refresh(frm) {
        frm.set_df_property('role_permissions','read_only',1);
        if (frm.is_new() || !frappe.user.has_role('System Manager')) return;
        frm.add_custom_button(__('Reload source permissions'), async () => {
            if (frm.is_dirty()) { frappe.msgprint(__('Save the document first.')); return; }
            await frappe.call({method:'duplicate.duplicate.doctype.role_duplicate.role_duplicate.load_role_permissions',args:{source_role:frm.doc.source_role,role_duplicate_name:frm.doc.name},freeze:true});
            frm.reload_doc();
        });
    },
    async create_role_button(frm) {
        if (frm.is_new() || frm.is_dirty()) {frappe.msgprint(__('Save the document first.'));return;}
        const api='duplicate.duplicate.doctype.role_duplicate.role_duplicate.';
        const args={role_duplicate_name:frm.doc.name};
        const {message:p}=await frappe.call({method:api+'preview_role_duplicate',args,freeze:true});
        const d=new frappe.ui.Dialog({title:__('Review Replication'),size:'extra-large',fields:[{fieldname:'body',fieldtype:'HTML'}],primary_action_label:__('Create Role'),primary_action:async()=>{
            const {message:r}=await frappe.call({method:api+'create_role_from_duplicate',args:{...args,token:p.token},freeze:true});
            d.hide();frappe.set_route('Form','Role',r.role_name);
        }});
        const box=d.fields_dict.body.$wrapper;
        $('<p></p>').text(__('Replication uses current effective permissions, not the stored preview.')).appendTo(box);
        const list=$('<div style="max-height:440px;overflow:auto"></div>').appendTo(box);
        for(const r of p.rows) $('<div class="border-bottom py-1"></div>').text(`${r.kind} / ${r.name}: ${r.after}`).appendTo(list);
        for(const r of p.skipped) $('<div class="text-muted"></div>').text(`${r.kind} / ${r.name}: ${r.reason}`).appendTo(list);
        d.show();
    }
});
