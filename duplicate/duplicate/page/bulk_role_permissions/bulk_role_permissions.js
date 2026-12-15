// Frappe v15 native FilterGroup integration; scoped to this Desk page.
frappe.pages['bulk-role-permissions'].on_page_load = async function (wrapper) {
    const page = frappe.ui.make_app_page({parent: wrapper, title: __('Bulk Role Permissions'), single_column: true});
    const api = 'duplicate.api.bulk_permissions.';
    const call = async (method, args = {}) => (await frappe.call({method: api + method, args, freeze: true})).message;
    const meta = await call('get_filters');
    const kinds = ['DocType', 'Report', 'Page'];
    await Promise.all(kinds.map(kind => new Promise(resolve => frappe.model.with_doctype(kind, resolve))));
    const root = $('<div class="brp"></div>').appendTo(page.main);
    root.append(`<style>
        .brp{--brp-line:var(--border-color);padding:20px clamp(12px,2vw,28px) 28px;max-width:1440px;margin:auto}
        .brp .brp-intro{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;margin-bottom:20px}
        .brp .brp-intro p{margin:0;max-width:720px;color:var(--text-muted);font-size:13px;line-height:1.6}
        .brp .brp-section{border:1px solid var(--brp-line);border-radius:12px;margin-bottom:16px;background:var(--card-bg);padding:20px}
        .brp .brp-heading{display:flex;align-items:center;gap:10px;font-size:16px;font-weight:600;margin:0 0 6px;color:var(--text-color)}
        .brp .brp-step{display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;flex:0 0 26px;border-radius:8px;background:var(--control-bg);font-size:12px;font-weight:600;color:var(--text-color)}
        .brp .brp-hint{color:var(--text-muted);font-size:12px;line-height:1.55;margin-bottom:16px}
        .brp .brp-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px 24px;align-items:start}
        .brp .brp-flex{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px}
        .brp .brp-mode{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:12px}
        .brp .brp-mode .frappe-control,.brp .brp-options .frappe-control,.brp .brp-kinds .frappe-control{margin-bottom:0}
        .brp .brp-mode-status{font-size:12px;color:var(--text-muted)}
        .brp .brp-label{font-weight:600;font-size:12px;margin-bottom:8px;color:var(--text-color)}
        .brp .brp-subsection{border-top:1px solid var(--brp-line);padding-top:16px;margin-top:12px}
        .brp .brp-kinds{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
        .brp .brp-kinds>div{border:1px solid var(--brp-line);border-radius:8px;padding:10px 12px;min-width:0}
        .brp .brp-kinds>div.is-selected{background:var(--subtle-fg);border-color:var(--text-muted)}
        .brp .brp-options{margin-top:12px}
        .brp .brp-audit-note{border-radius:8px;background:var(--subtle-fg);padding:12px;margin:8px 0;color:var(--text-color);font-size:12px;line-height:1.6}
        .brp .brp-filter{border:1px solid var(--brp-line);border-radius:9px;margin-top:10px}
        .brp .brp-filter summary{padding:12px 14px;font-weight:600;cursor:pointer;line-height:1.5;color:var(--text-color)}
        .brp .brp-filter[open]>summary{border-bottom:1px solid var(--brp-line)}
        .brp .brp-filter-host{padding:12px 14px}
        .brp .brp-filter .filter-area{padding:0}
        .brp .brp-filter .filter-edit-area{overflow:visible}
        .brp .brp-filter .empty-filters{padding:10px 0;font-size:12px}
        .brp .brp-filter .filter-action-buttons{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap}
        .brp .brp-rights{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:10px;margin:10px 0}
        .brp .brp-rights label,.brp .brp-flex label{margin:0;font-weight:400;cursor:pointer}
        .brp .brp-actionbar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:16px 0 20px}
        .brp .brp-actionbar .btn{min-height:34px;padding-inline:14px}
        .brp .brp-empty{padding:32px 16px;text-align:center;background:var(--subtle-fg);border-radius:8px;color:var(--text-muted);font-size:13px;line-height:1.65}
        .brp .brp-metrics{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin-bottom:18px}
        .brp .brp-metric{padding:12px;background:var(--subtle-fg);border-radius:8px;min-width:0}
        .brp .brp-metric strong{display:block;font-size:23px;line-height:1.3;font-variant-numeric:tabular-nums;color:var(--text-color)}
        .brp .brp-metric span{font-size:11px;line-height:1.4}
        .brp .brp-table{max-height:560px;overflow:auto;margin-top:12px;border:1px solid var(--brp-line);border-radius:8px}
        .brp table{margin:0;min-width:780px;font-size:12px}
        .brp th{position:sticky;top:0;background:var(--subtle-fg);z-index:1;white-space:nowrap;padding:10px 12px}
        .brp td{vertical-align:top;overflow-wrap:anywhere;padding:10px 12px}
        .brp tbody tr:hover{background:var(--subtle-fg)}
        .brp .brp-resource{font-weight:600;color:var(--text-color)}
        .brp .brp-result-search{flex:1 1 220px;max-width:340px}
        .brp .brp-footer{justify-content:space-between;margin-top:12px}
        .brp .brp-review-actions{border-top:1px solid var(--brp-line);margin-top:16px;padding-top:14px;justify-content:space-between}
        @media(max-width:767px){.brp{padding:10px}.brp .brp-section{padding:14px}.brp .brp-grid{grid-template-columns:1fr;gap:4px}.brp .brp-kinds{grid-template-columns:1fr}.brp .brp-metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.brp .brp-filter .filter-edit-area{overflow:visible}.brp .brp-filter .filter-box{flex-wrap:wrap}.brp .brp-actionbar{align-items:flex-start}.brp .brp-result-search{max-width:none}}
    </style>`);
    const controls = {}, groups = {}, groupBoxes = {}, rightInputs = {};
    let preview = null, previewSettings = null, selected = new Set(), busy = false, revision = 0;
    let resultSearch = '', actionFilter = 'Changed', typeFilter = 'All', pageIndex = 0, pageSize = 50;
    let output, applyBtn, previewBtn, rightsBox, auditNote, pageWarning, roleLinkHost, newRoleHost, modeStatus, noKinds;
    const initialValues = [];
    const value = key => controls[key]?.get_value();
    const keyOf = row => `${row.kind}:${row.name}`;
    const text = (tag, cls, label, parent) => $(`<${tag}>`).addClass(cls).text(label).appendTo(parent);
    const button = (parent, label, cls, handler) => $('<button type="button">').addClass(`btn ${cls}`).text(__(label)).appendTo(parent).on('click', handler);
    function section(step, title, hint) {
        const box = $('<section class="brp-section"></section>').appendTo(root);
        const heading=$('<h2 class="brp-heading"></h2>').appendTo(box);
        text('span','brp-step',String(step),heading); text('span','',__(title),heading);
        if (hint) text('div','brp-hint',__(hint),box);
        return box;
    }
    function updateButtons() {
        if (previewBtn) previewBtn.prop('disabled',busy);
        if (applyBtn) applyBtn.prop('disabled',busy || !preview || !selected.size).text(preview && selected.size ? __('Apply {0} changes',[selected.size]) : __('Apply selected'));
        root.find('.brp-apply-bottom').prop('disabled',busy || !preview || !selected.size).text(preview && selected.size ? __('Apply {0} changes',[selected.size]) : __('Apply selected'));
    }
    function invalidate() {
        revision++; preview = null; previewSettings = null; selected.clear();
        if (output) { output.empty(); text('div','brp-empty',__('Configure the role and resource filters, then select Preview permissions to review the changes.'),output); }
        page.set_indicator(__('Preview required'),'orange'); updateButtons();
    }
    function makeControl(parent, fieldname, label, fieldtype, options, defaultValue, onchange) {
        const host = $('<div></div>').appendTo(parent);
        const ctl = frappe.ui.form.make_control({parent:host, df:{fieldname,label:__(label),fieldtype,options,
            onchange:() => { invalidate(); if(onchange) onchange(); }},render_input:true});
        controls[fieldname]=ctl;
        if(defaultValue !== undefined) initialValues.push(Promise.resolve(ctl.set_value(defaultValue)));
        if(fieldtype==='Data'||fieldtype==='Link') ctl.$input?.on('input',invalidate);
        return host;
    }
    function select(parent,key,label,options,initial,change) {
        return makeControl(parent,key,label,'Select',options.map(o=>typeof o==='string'?{value:o,label:__(o)}:o),initial,change);
    }
    function check(parent,key,label,initial,change) { return makeControl(parent,key,label,'Check',undefined,initial,change); }
    function visibleKinds() { return kinds.filter(k => value(`kind_${k}`)); }
    function syncVisibility() {
        const active=visibleKinds();
        for(const kind of kinds) if(groupBoxes[kind]) groupBoxes[kind].toggle(active.includes(kind));
        if(pageWarning) pageWarning.toggle(active.includes('Page'));
        if(rightsBox) rightsBox.toggle(value('preset')==='Custom' && active.includes('DocType'));
        if(auditNote) auditNote.toggle(value('preset')==='Audit' && active.includes('DocType'));
        for(const k of ['higher_levels','if_owner','preset']) if(controls[k]) controls[k].$wrapper.parent().toggle(active.includes('DocType') && (k!=='if_owner'||value('preset')==='Custom'));
        if(roleLinkHost) roleLinkHost.toggle(!!value('edit_existing'));
        if(newRoleHost) newRoleHost.toggle(!value('edit_existing'));
        if(modeStatus) modeStatus.text(value('edit_existing') ? __('Editing an existing role') : __('Creating a new role'));
        if(noKinds) noKinds.toggle(!active.length);
        for(const kind of kinds) controls[`kind_${kind}`]?.$wrapper.parent().toggleClass('is-selected',active.includes(kind));
    }
    const intro=$('<div class="brp-intro"></div>').appendTo(root);
    const roleSection=section(1,'Role and permissions','Choose a new role or edit an existing one. No user assignments are changed.');
    const mode=$('<div class="brp-mode"></div>').appendTo(roleSection);
    check(mode,'edit_existing','Edit Existing',0,syncVisibility);
    modeStatus=text('span','brp-mode-status','',mode);
    const roleGrid=$('<div class="brp-grid"></div>').appendTo(roleSection);
    const roleHost=$('<div></div>').appendTo(roleGrid);
    newRoleHost=makeControl(roleHost,'new_role','Role Name','Data',undefined,'');
    controls.new_role.$input.attr('placeholder',__('Enter new role name'));
    roleLinkHost=makeControl(roleHost,'existing_role','Role','Link','Role','');
    select(roleGrid,'preset','Permission Preset',['Audit','Custom'],'Audit',syncVisibility);
    const resourceSection=$('<div class="brp-subsection"></div>').appendTo(roleSection);
    text('div','brp-label',__('Resource types'),resourceSection);
    const kindsBox=$('<div class="brp-kinds"></div>').appendTo(resourceSection);
    for(const kind of kinds) check(kindsBox,`kind_${kind}`,kind==='DocType'?'DocTypes':kind==='Report'?'Reports':'Pages',kind==='Page'?0:1,syncVisibility);
    auditNote=text('div','brp-audit-note',__('Audit preset: Read · Report · Export. Single DocTypes receive Read only. Existing target rights at affected levels are replaced.'),resourceSection);
    rightsBox=$('<div></div>').appendTo(resourceSection);
    text('div','brp-hint',__('Custom rights — selected levels are replaced, not merged.'),rightsBox);
    const rightsGrid=$('<div class="brp-rights"></div>').appendTo(rightsBox);
    for(const right of meta.rights) {
        const label=$('<label></label>').appendTo(rightsGrid);
        rightInputs[right]=$('<input type="checkbox" class="mr-2">').prop('checked',['read','report','export'].includes(right)).appendTo(label).on('change',invalidate);
        label.append(document.createTextNode(__(right.charAt(0).toUpperCase()+right.slice(1))));
    }
    const options=$('<div class="brp-flex brp-options"></div>').appendTo(resourceSection);
    check(options,'higher_levels','Include higher field permission levels',0);
    check(options,'if_owner','Only If Owner (Custom)',0);
    pageWarning=$('<div class="alert alert-warning mt-2 mb-0"></div>').appendTo(roleSection);
    text('div','mb-2',__('Pages may expose operational actions. Review their server-side permission checks before granting access.'),pageWarning);
    check(pageWarning,'allow_pages','I acknowledge the risks of granting Page access',0);

    const scope=section(2,'Resource filters','Add conditions to each selected resource type. Conditions use AND; use In for multiple values. A group without conditions includes every eligible resource of that type.');
    noKinds=text('div','brp-empty',__('Select at least one resource type above.'),scope);
    const groupArea=$('<div></div>').appendTo(scope);
    // Data Export uses FilterGroup. These page-local subclasses restrict the native
    // field picker and operator list to our server allowlist (no global patching).
    class MetadataFilter extends frappe.ui.Filter {
        set_conditions(){super.set_conditions();this.conditions=this.conditions.filter(c=>meta.filter_operators.includes(c[0]));this.nested_set_conditions=[];}
        set_conditions_from_config(){} // no custom / arbitrary query operators
    }
    class MetadataFilterGroup extends frappe.ui.FilterGroup {
        _push_new_filter(doctype,fieldname,condition,value,hidden=false){
            const filter=new MetadataFilter({parent:this.wrapper,parent_doctype:this.doctype,doctype,
                fieldname,condition,value,hidden,index:this.filters.length+1,filter_fields:this.allowedFields,
                on_change:()=>this.on_change(),filter_list:this});
            this.filters.push(filter);
            return filter;
        }
    }
    for(const kind of kinds){
        const details=$('<details class="brp-filter" open></details>').appendTo(groupArea);
        const summary=text('summary','',__("{0} filters", [__(kind)])+' (0)',details);
        const host=$('<div class="brp-filter-host"></div>').appendTo(details);
        const allowedFields=meta.filter_fields[kind].map(field=>{
            // Mirror FieldSelect.build_options(): name is the standard ID Link.
            if(field==='name') return {...frappe.model.get_std_field('name'),fieldname:'name',fieldtype:'Link',label:__('ID'),options:kind,parent:kind};
            const df=frappe.meta.get_docfield(kind,field);
            return df ? {...df,parent:kind} : null;
        }).filter(Boolean);
        function updateGroupState(){
            const g=groups[kind]; if(!g)return;
            const count=g.filters.filter(f=>f.field).length;
            summary.text(__('{0} filters',[__(kind)])+' · '+(count?__('{0} conditions',[count]):__('All eligible')));
            g.toggle_empty_filters(count===0);
        }
        function filterChanged(){
            updateGroupState();
            // Native Filter emits on_change even on focusout without an edit.
            if(preview){try{if(JSON.stringify(settings())===JSON.stringify(previewSettings))return;}catch(e){/* invalid input must invalidate */}}
            invalidate();
        }
        const group=new MetadataFilterGroup({parent:host,doctype:kind,allowedFields,on_change:filterChanged});
        groups[kind]=group; groupBoxes[kind]=details;
        host.on('input change awesomplete-selectcomplete',':input',()=>{invalidate();updateGroupState();});
        host.on('click','.add-filter,.clear-filters,.remove-filter',()=>{invalidate();updateGroupState();});
        updateGroupState();
    }
    function getDynamicFilters(active){
        const out={};
        for(const kind of active){
            const group=groups[kind];
            for(const f of group.filters.filter(f=>f.field)){
                const picker=f.fieldselect;
                const option=picker.options.find(o=>o.doctype===picker.selected_doctype&&o.fieldname===picker.selected_fieldname);
                if(!option||picker.$input.val()!==option.label) frappe.throw(__('Select a valid field in each filter row.'));
            }
            out[kind]=group.get_filters().map(f=>f.slice(0,4));
        }
        return out;
    }
    function settings(){
        const active=visibleKinds();
        if (!active.length) frappe.throw(__('Select at least one resource type.'));
        const edit=!!value('edit_existing');
        const role=(value(edit?'existing_role':'new_role')||'').trim();
        if(!role) frappe.throw(edit?__('Select an existing role.'):__('Enter a new role name.'));
        return {role,role_mode:edit?'Existing':'New',create_role:edit?0:1,
            kinds:active,preset:active.includes('DocType')?value('preset'):'Audit',permissions:Object.keys(rightInputs).filter(r=>rightInputs[r].prop('checked')),
            higher_levels:active.includes('DocType')?value('higher_levels'):0,if_owner:active.includes('DocType')&&value('preset')==='Custom'?value('if_owner'):0,allow_pages:active.includes('Page')?value('allow_pages'):0,
            resource_filters:getDynamicFilters(active)};
    }
    const toolbar=$('<div class="brp-actionbar"></div>').appendTo(root);
    const leftActions=$('<div class="brp-flex"></div>').appendTo(toolbar);
    const rightActions=$('<div class="brp-flex"></div>').appendTo(toolbar);
    previewBtn=button(leftActions,'Preview permissions','btn-primary',async()=>{
        if(busy)return; const s=settings(); invalidate(); const version=revision; busy=true;updateButtons();
        try{const result=await call('preview',{settings:s});if(version!==revision||JSON.stringify(settings())!==JSON.stringify(s))return;showPreview(result,s);}finally{busy=false;updateButtons();}
    });
    applyBtn=button(rightActions,'Apply selected','btn-default',applySelected);
    button(leftActions,'Reset filters','btn-default',async()=>{
        if(busy)return;
        for(const g of Object.values(groups)){g.clear_filters();g.toggle_empty_filters(true);g.wrapper.closest('details').find('summary').text(__('{0} filters',[__(g.doctype)])+' · '+__('All eligible'));}
        invalidate();
    });
    page.add_inner_button(__('Operation History'),()=>frappe.set_route('List','Permission Operation Log'));
    output=section(3,'Review and apply','Select the changes to apply. Unchanged resources are never selected.');
    // render the preview in a separate body so the section title remains visible.
    output=$('<div></div>').appendTo(output);
    function showPreview(result,s){
        preview=result;previewSettings=s;selected=new Set(result.rows.filter(r=>r.action!=='Unchanged').map(keyOf));
        resultSearch='';actionFilter='Changed';typeFilter='All';pageIndex=0;
        page.set_indicator(__('Preview ready'),'blue');renderResults();
        output[0].scrollIntoView({block:'nearest',behavior:'smooth'});
    }
    function renderResults(){
        output.empty();
        const metrics=$('<div class="brp-metrics"></div>').appendTo(output);
        const selectedChanges=preview.rows.filter(r=>selected.has(keyOf(r))&&r.action!=='Unchanged').length;
        for(const [label,n] of [['Eligible',preview.rows.length],['Changes',preview.changed],['Unchanged',preview.rows.length-preview.changed],['Skipped',preview.skipped.length],['Selected changes',selectedChanges]]){
            const m=$('<div class="brp-metric"></div>').appendTo(metrics);text('strong','',String(n),m);text('span','text-muted',__(label),m);
        }
        if(!preview.changed)text('div','alert alert-info',__('No permission changes required for this scope. Choose All to inspect unchanged resources.'),output);
        if(preview.create_role)text('div','brp-hint',__('New role: {0} — created only when changes are applied.',[preview.role]),output);
        const tools=$('<div class="brp-flex"></div>').appendTo(output);
        const search=$('<input class="form-control input-xs brp-result-search" type="search">').attr({'placeholder':__('Search preview'),'aria-label':__('Search preview')}).val(resultSearch).appendTo(tools);
        function nativeSelect(parent,values,current,onchange){const el=$('<select class="form-control input-xs" style="width:auto"></select>').appendTo(parent);for(const v of values)$('<option>').val(v).text(__(v)).appendTo(el);el.val(current).on('change',()=>onchange(el.val()));return el;}
        nativeSelect(tools,['Changed','All','Unchanged','Initialize','Update'],actionFilter,v=>{actionFilter=v;pageIndex=0;drawTable();});
        nativeSelect(tools,['All',...kinds],typeFilter,v=>{typeFilter=v;pageIndex=0;drawTable();});
        const tableHost=$('<div></div>').appendTo(output);
        const selectionInfo=text('div','brp-hint mt-2','',output);
        function filtered(){const q=resultSearch.toLocaleLowerCase();return preview.rows.filter(r=>(actionFilter==='All'||(actionFilter==='Changed'?r.action!=='Unchanged':r.action===actionFilter))&&(typeFilter==='All'||r.kind===typeFilter)&&`${r.kind} ${r.name} ${r.module||''}`.toLocaleLowerCase().includes(q));}
        function syncCounts(){const n=preview.rows.filter(r=>selected.has(keyOf(r))&&r.action!=='Unchanged').length;metrics.find('.brp-metric').last().find('strong').text(n);selectionInfo.text(__('{0} changes selected across all result pages.',[n]));updateButtons();}
        const selectTools=$('<div class="brp-flex mt-2"></div>').insertBefore(tableHost);
        button(selectTools,'Select matching changes','btn-default btn-xs',()=>{filtered().filter(r=>r.action!=='Unchanged').forEach(r=>selected.add(keyOf(r)));drawTable();});
        button(selectTools,'Clear selection','btn-default btn-xs',()=>{selected.clear();drawTable();});
        search.on('input',()=>{resultSearch=search.val();pageIndex=0;drawTable();});
        function drawTable(){
            tableHost.empty();const rows=filtered(), pages=Math.max(1,Math.ceil(rows.length/pageSize));pageIndex=Math.min(pageIndex,pages-1);
            const slice=rows.slice(pageIndex*pageSize,(pageIndex+1)*pageSize);
            const scroller=$('<div class="brp-table"></div>').appendTo(tableHost), table=$('<table class="table table-sm"></table>').appendTo(scroller);
            const tr=$('<tr></tr>').appendTo($('<thead></thead>').appendTo(table));
            const all=$('<input type="checkbox">').attr('aria-label',__('Select current page')).appendTo($('<th></th>').appendTo(tr));
            for(const h of ['Resource','Module','Action','Before','After','Other duplicates'])text('th','',__(h),tr);
            const tbody=$('<tbody></tbody>').appendTo(table);const selectable=slice.filter(r=>r.action!=='Unchanged');
            function syncHeader(){const n=selectable.filter(r=>selected.has(keyOf(r))).length;all.prop('disabled',!selectable.length).prop('checked',n>0&&n===selectable.length).prop('indeterminate',n>0&&n<selectable.length);syncCounts();}
            for(const row of slice){
                const line=$('<tr></tr>').appendTo(tbody);const cb=$('<input type="checkbox">').attr('aria-label',row.name).prop('checked',selected.has(keyOf(row))).prop('disabled',row.action==='Unchanged').appendTo($('<td></td>').appendTo(line));
                cb.on('change',()=>{if(cb.prop('checked'))selected.add(keyOf(row));else selected.delete(keyOf(row));syncHeader();});
                const cell=$('<td></td>').appendTo(line);text('div','brp-resource',row.name,cell);text('div','text-muted',__(row.kind),cell);
                text('td','',row.module||'—',line);const action=$('<td></td>').appendTo(line);text('span',`indicator-pill ${row.action==='Unchanged'?'gray':row.action==='Initialize'?'blue':'orange'}`,__(row.action),action);
                text('td','',row.before||'—',line);text('td','',row.after||'—',line);text('td','',String(row.other_duplicates||0),line);
            }
            if(!slice.length)text('td','text-muted text-center',__('No matching resources.'),$('<tr></tr>').appendTo(tbody)).attr('colspan',7);
            all.on('change',()=>{for(const r of selectable){if(all.prop('checked'))selected.add(keyOf(r));else selected.delete(keyOf(r));}drawTable();});
            const footer=$('<div class="brp-flex brp-footer"></div>').appendTo(tableHost);
            text('span','text-muted',__('Showing {0}–{1} of {2}',[rows.length?pageIndex*pageSize+1:0,Math.min((pageIndex+1)*pageSize,rows.length),rows.length]),footer);
            const nav=$('<div class="brp-flex"></div>').appendTo(footer);
            nativeSelect(nav,['25','50','100'],String(pageSize),v=>{pageSize=Number(v);pageIndex=0;drawTable();});
            button(nav,'Previous','btn-default btn-xs',()=>{pageIndex--;drawTable();}).prop('disabled',pageIndex===0);
            text('span','text-muted',`${pageIndex+1} / ${pages}`,nav);
            button(nav,'Next','btn-default btn-xs',()=>{pageIndex++;drawTable();}).prop('disabled',pageIndex+1>=pages);
            syncHeader();
        }
        drawTable();
        const skips=$('<details class="mt-3"></details>').appendTo(output);text('summary','',__('Skipped resources ({0})',[preview.skipped.length]),skips);
        const list=$('<ul class="mt-2"></ul>').appendTo(skips);for(const r of preview.skipped)text('li','',`${r.kind} / ${r.name}: ${r.reason}`,list);
        const reviewActions=$('<div class="brp-flex brp-review-actions"></div>').appendTo(output);
        text('span','text-muted',__('Only the selected changes will be applied.'),reviewActions);
        button(reviewActions,'Apply selected','btn-primary brp-apply-bottom',applySelected);updateButtons();
    }
    function applySelected(){
        if(busy||!preview)return;
        const prior=preview,s=previewSettings;
        if(JSON.stringify(settings())!==JSON.stringify(s)){invalidate();frappe.msgprint(__('Filters changed. Preview again.'));return;}
        const chosen=prior.rows.filter(r=>selected.has(keyOf(r))&&r.action!=='Unchanged');
        if(!chosen.length)return;
        if(!s.allow_pages&&chosen.some(r=>r.kind==='Page')){frappe.msgprint(__('Acknowledge Page access and preview again.'));return;}
        const safeRole=$('<div>').text(s.role).html();
        frappe.confirm(__('Apply {0} changes for role {1}? This does not assign the role to users.',[chosen.length,safeRole]),async()=>{
            if(busy||preview!==prior||JSON.stringify(settings())!==JSON.stringify(s))return;
            busy=true;updateButtons();
            try{const result=await call('apply',{settings:s,token:prior.token,selected:chosen.map(keyOf)});
                invalidate();
                if(s.role_mode==='New'){await controls.edit_existing.set_value(1);await controls.existing_role.set_value(result.role);syncVisibility();}
                page.set_indicator(__('Applied'),'green');
                output.empty();text('div','brp-empty',__('Applied {0} changes to {1}. Preview again to verify the current permissions.',[result.changed,result.role]),output);
                frappe.msgprint(__('Applied {0} changes. Operation log: {1}',[result.changed,$('<div>').text(result.log).html()]));
            }finally{busy=false;updateButtons();}
        });
    }
    await Promise.all(initialValues);
    syncVisibility();invalidate();
};
