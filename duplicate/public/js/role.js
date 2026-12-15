frappe.ui.form.on('Role', {
    refresh(frm) {
        if (frm.is_new() || !frappe.user.has_role('System Manager')) return;
        frm.remove_custom_button(__('Replicate Role'), __('Action'));
        frm.add_custom_button(__('Replicate Role'), () => duplicate_role_dialog(frm), __('Action'));
        frm.add_custom_button(__('Bulk Role Permissions'), () => frappe.set_route('bulk-role-permissions'), __('Action'));
        frm.add_custom_button(__('View Permissions Summary'), () => show_duplicate_summary(frm), __('View'));
    }
});

function duplicate_role_dialog(frm) {
    const api = 'duplicate.api.role_utils.';
    const d = new frappe.ui.Dialog({title: __('Replicate Role'), fields: [
        {fieldname:'new_role_name',fieldtype:'Data',label:__('New Role Name'),reqd:1,default:frm.doc.name+' Copy'},
        {fieldname:'copy_permissions',fieldtype:'Check',label:__('Copy DocType permissions'),default:1},
        {fieldname:'include_pages',fieldtype:'Check',label:__('Also copy Page access (may allow actions)'),default:0,depends_on:'eval:doc.copy_permissions'},
        {fieldname:'include_reports',fieldtype:'Check',label:__('Also copy Report access'),default:1,depends_on:'eval:doc.copy_permissions'}
    ],primary_action_label:__('Preview'),primary_action:async values=>{
        const args={source_role:frm.doc.name,...values};
        const {message:p}=await frappe.call({method:api+'preview_replication',args,freeze:true});
        const review = new frappe.ui.Dialog({title:__('Review Replication'),fields:[{fieldtype:'HTML',fieldname:'body'}],size:'extra-large',primary_action_label:__('Replicate'),primary_action:async()=>{
            const {message:r}=await frappe.call({method:api+'duplicate_role',args:{...args,token:p.token},freeze:true});
            review.hide();d.hide();frappe.set_route('Form','Role',r.new_role);
        }});
        const box=review.fields_dict.body.$wrapper;
        $('<p></p>').text(__('Resources to replicate: {0}; skipped: {1}',[p.rows.length,p.skipped.length])).appendTo(box);
        const list=$('<div style="max-height:420px;overflow:auto"></div>').appendTo(box);
        for(const r of p.rows) $('<div class="border-bottom py-1"></div>').text(`${r.kind} / ${r.name}: ${r.after}`).appendTo(list);
        for(const r of p.skipped) $('<div class="text-muted"></div>').text(`${r.kind} / ${r.name}: ${r.reason}`).appendTo(list);
        review.show();
    }});d.show();
}

async function show_duplicate_summary(frm) {
    const {message:d}=await frappe.call({method:'duplicate.api.role_utils.get_role_details',args:{role_name:frm.doc.name},freeze:true});
    const dialog=new frappe.ui.Dialog({title:__('Effective Permissions'),size:'extra-large',fields:[{fieldtype:'HTML',fieldname:'body'}]});
    const box=dialog.fields_dict.body.$wrapper;
    $('<p></p>').text(__('Standard rules: {0} · Custom rules: {1} · Pages: {2} · Reports: {3}',[d.doctype_permissions.length,d.custom_permissions.length,d.pages.length,d.reports.length])).appendTo(box);
    const list=$('<div style="max-height:460px;overflow:auto"></div>').appendTo(box);
    const rights=['select','read','write','create','delete','submit','cancel','amend','print','email','report','import','export','share'];
    for(const [label,rows] of [['Standard',d.doctype_permissions],['Custom',d.custom_permissions]]) for(const r of rows) $('<div class="border-bottom py-1"></div>').text(`${label} / ${r.parent} / L${r.permlevel}${r.if_owner?' (owner)':''}: ${rights.filter(k=>r[k]).join(', ')}`).appendTo(list);
    for(const [kind,rows] of [['Page',d.pages],['Report',d.reports]]) for(const r of rows) $('<div></div>').text(`${kind} / ${r}`).appendTo(list);
    dialog.show();
}
