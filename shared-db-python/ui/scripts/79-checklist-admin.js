/* =====================================================================
   CHECKLIST ADMIN — Settings > Checklists. Organizes the same live
   `templates`/`instances` data the standalone Checklists app runs on
   (getTemplates()/getInstances() return the real arrays, not copies —
   creating or editing a checklist here is the same record everywhere)
   by department, using the same drill-down structure as Departments &
   Programs: department list → that department's checklists → a real
   item builder to actually build the checklist, plus a Reports page
   scoped to checklists, all inside Settings.
   ===================================================================== */
window.ChecklistAdmin = (function(){
  let currentDept = null;
  let builderState = null;
  let reportsDays = 1;
  const ITEM_TYPES = (window.Checklists && Checklists.ITEM_TYPES) || {
    checkbox:{label:'Checkbox',icon:'☑️'}, yesno:{label:'Yes / No',icon:'🔀'}, text:{label:'Text / Number',icon:'✏️'},
    photo:{label:'Photo',icon:'📷'}, video:{label:'Micro-video (<15s)',icon:'🎥'}, qr:{label:'Scan QR code',icon:'▦'}
  };
  // Same picklist as Settings > General > Add User's "User type" field,
  // so a checklist's audience is described in the same vocabulary as
  // everyone's actual account type.
  const USER_TYPES = ['Corporate','HR','Manager','Department Head','Supervisor','User','Online User','Admin'];
  // A checklist can also target specific job roles rather than (or in
  // addition to) a user type — e.g. every Bartender, whatever their
  // account type. The list offered here is never invented: it's exactly
  // the programs already defined for this department under Departments
  // & Programs, so a "job role" here is always a role someone can
  // actually be enrolled in.

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
  function allTemplates(){ return (window.Checklists && Checklists.getTemplates) ? Checklists.getTemplates() : []; }
  function allInstances(){ return (window.Checklists && Checklists.getInstances) ? Checklists.getInstances() : []; }
  function chip(kind, value, active){
    return `<div class="day-chip ${active?'active':''}" style="width:auto; padding:8px 14px; border-radius:999px;" data-value="${esc(value)}" onclick="ChecklistAdmin.toggleAssign('${kind}', this)">${esc(value)}</div>`;
  }

  // Real departments first, in their existing order — plus any checklist
  // department string already on the books that isn't a real department
  // yet, so nothing already created ever silently disappears.
  function deptBuckets(){
    const real = (window.Departments && Departments.getAllDepts) ? Departments.getAllDepts().map(d=>d.name) : [];
    const extra = [...new Set(allTemplates().map(t=>t.department))].filter(d=>d && !real.includes(d));
    return [...real, ...extra];
  }

  /* ---------- Level 1: departments ---------- */
  function renderDepts(){
    const tbody = document.getElementById('cka-depts-tbody');
    if(!tbody) return;
    const qEl = document.getElementById('cka-dept-search');
    const q = (qEl ? qEl.value : '').toLowerCase();
    const templates = allTemplates(), instances = allInstances();
    const weekAgo = Date.now() - 7*86400000;
    const buckets = deptBuckets().filter(d=>!q || d.toLowerCase().includes(q));
    tbody.innerHTML = buckets.map(dept=>{
      const list = templates.filter(t=>t.department===dept);
      const activeCount = list.filter(t=>t.active).length;
      const ids = new Set(list.map(t=>t.id));
      const flags = instances.filter(i=>{
        if(!ids.has(i.templateId) || !i.flagCount) return false;
        const when = i.completedAt || i.dueAt;
        return when && new Date(when).getTime() >= weekAgo;
      }).reduce((s,i)=>s+i.flagCount,0);
      return `<tr>
        <td><span class="psm-drag">⠿</span></td>
        <td><a class="op-title-link" onclick="ChecklistAdmin.openDept(${jsAttrStr(dept)})">${esc(dept)}</a></td>
        <td>${list.length ? `<a class="hist-link" onclick="ChecklistAdmin.openDept(${jsAttrStr(dept)})" style="cursor:pointer;">${list.length} checklist${list.length===1?'':'s'}</a>` : '<span style="color:var(--ink-400,#a39a89); font-size:12px;">No checklists yet</span>'}</td>
        <td>${activeCount} active</td>
        <td>${flags ? `<span style="color:var(--danger-600); font-weight:700;">⚑ ${flags}</span>` : '—'}</td>
        <td><span class="op-mini" style="cursor:pointer;" onclick="ChecklistAdmin.openDept(${jsAttrStr(dept)})" title="Manage checklists">⚙</span></td>
      </tr>`;
    }).join('') || '<tr><td colspan="6" style="text-align:center; color:var(--ink-400); padding:16px;">No departments match.</td></tr>';
  }

  function backToDepts(){
    currentDept = null;
    Settings.switchSub('checklistsdepts');
    renderDepts();
  }

  /* ---------- Level 2: one department's checklists ---------- */
  function openDept(dept){
    currentDept = dept;
    Settings.switchSub('checklistsonedept');
    document.getElementById('cka-dept-crumb').textContent = 'Settings / Checklists / ' + dept;
    document.getElementById('cka-dept-title').textContent = dept + ': Checklists';
    cancelNew();
    renderOneDept();
  }

  function renderOneDept(){
    const tbody = document.getElementById('cka-onedept-tbody');
    if(!tbody || !currentDept) return;
    const list = allTemplates().filter(t=>t.department===currentDept);
    tbody.innerHTML = list.map(t=>{
      const critCount = t.items.filter(i=>i.critical).length;
      const roles = (t.roles && t.roles.length) ? t.roles : (t.role ? [t.role] : []);
      const jrs = t.jobRoles || [];
      const assignedHtml = [
        roles.length ? esc(roles.join(', ')) : '',
        jrs.length ? `<span style="color:var(--gold-600);">${esc(jrs.join(', '))}</span>` : ''
      ].filter(Boolean).join('<br>') || '<span style="color:var(--ink-400);">Unassigned</span>';
      return `<tr>
        <td><span class="psm-drag">⠿</span></td>
        <td><a class="op-title-link" onclick="ChecklistAdmin.editChecklist('${t.id}')">${esc(t.name)}</a></td>
        <td style="text-transform:capitalize;">${esc(t.type)}</td>
        <td style="white-space:normal; max-width:220px;">${assignedHtml}</td>
        <td>${t.items.length}</td>
        <td>${critCount}</td>
        <td>${esc(t.dueTime)}</td>
        <td><label class="switch"><input type="checkbox" ${t.active?'checked':''} onchange="ChecklistAdmin.toggleActive('${t.id}')"><span class="slider"></span></label></td>
        <td><span class="op-mini" style="cursor:pointer;" onclick="ChecklistAdmin.editChecklist('${t.id}')" title="Edit">✎</span> <span class="op-mini danger" style="cursor:pointer;" onclick="ChecklistAdmin.removeChecklist('${t.id}')" title="Delete">🗑</span></td>
      </tr>`;
    }).join('') || `<tr><td colspan="9" style="text-align:center; color:var(--ink-400); padding:16px;">No checklists in ${esc(currentDept)} yet — create the first one above.</td></tr>`;
  }

  function toggleActive(id){
    const t = allTemplates().find(x=>x.id===id);
    if(!t) return;
    t.active = !t.active;
    renderOneDept();
  }
  function removeChecklist(id){
    const templates = allTemplates();
    const idx = templates.findIndex(x=>x.id===id);
    if(idx===-1) return;
    const t = templates[idx];
    templates.splice(idx,1);
    renderOneDept();
    if(window.DeleteLog) DeleteLog.softDelete('Checklists', t.name, t.department, ()=>{ templates.splice(idx,0,t); renderOneDept(); });
    else App.stub('Deleted: ' + t.name);
  }

  /* ---------- Step 1 (quick-create): Department is already known from
     context — just the Checklist name — then "build the checklist"
     opens the real builder, where it's assigned to any number of user
     types and/or job roles and the items get added. Same two-step
     shape as Departments & Programs' own "+ Create" flow. ---------- */
  function startNew(){
    const wrap = document.getElementById('cka-new-wrap');
    wrap.style.display = 'flex';
    document.getElementById('cka-new-name').value = '';
    document.getElementById('cka-new-name').focus();
  }
  function cancelNew(){
    const wrap = document.getElementById('cka-new-wrap');
    if(wrap) wrap.style.display = 'none';
  }
  function confirmNew(){
    const name = document.getElementById('cka-new-name').value.trim();
    if(!name){ App.stub('Give the checklist a name first'); return; }
    cancelNew();
    openBuilderFor({
      id:null, name, department:currentDept, type:'opening', roles:[], jobRoles:[], active:true,
      days:['Mon','Tue','Wed','Thu','Fri','Sat','Sun'], dueTime:'09:00', remindMins:15, items:[]
    });
  }

  /* ---------- Step 2: "build the checklist" — a real item builder ---------- */
  function editChecklist(id){
    const t = allTemplates().find(x=>x.id===id);
    if(!t) return;
    const state = JSON.parse(JSON.stringify(t));
    if(!state.roles) state.roles = state.role ? [state.role] : []; // migrate legacy single-role templates
    if(!state.jobRoles) state.jobRoles = [];
    openBuilderFor(state);
  }

  function openBuilderFor(state){
    builderState = state;
    Settings.switchSub('checklistsbuilder');
    document.getElementById('cka-b-crumb').textContent = 'Settings / Checklists / ' + builderState.department + ' / ' + (builderState.id ? 'Edit' : 'Create');
    document.getElementById('cka-b-heading').textContent = (builderState.id ? 'Edit: ' : 'New checklist — ') + builderState.name;
    document.getElementById('cka-b-dept').textContent = builderState.department;
    document.getElementById('cka-b-type').value = builderState.type;
    document.getElementById('cka-b-duetime').value = builderState.dueTime;
    document.getElementById('cka-b-usertypes').innerHTML = USER_TYPES.map(v=>chip('usertype', v, builderState.roles.includes(v))).join('');
    renderJobRoleChips();
    document.querySelectorAll('#cka-b-days .day-chip').forEach(c=> c.classList.toggle('active', builderState.days.includes(c.dataset.day)));
    renderBuilderItems();
  }

  function renderJobRoleChips(){
    const dept = (window.Departments && Departments.getAllDepts) ? Departments.getAllDepts().find(d=>d.name===builderState.department) : null;
    const roles = dept ? dept.programs.map(p=>p.title) : [];
    const el = document.getElementById('cka-b-jobroles');
    el.innerHTML = roles.length
      ? roles.map(v=>chip('jobrole', v, builderState.jobRoles.includes(v))).join('')
      : '<span style="font-size:12px; color:var(--ink-400);">This department has no programs yet — add one under Upload Central → Departments & Programs to offer job roles here.</span>';
  }

  function toggleAssign(kind, el){
    const v = el.dataset.value;
    const arr = kind==='usertype' ? builderState.roles : builderState.jobRoles;
    const i = arr.indexOf(v);
    if(i===-1) arr.push(v); else arr.splice(i,1);
    el.classList.toggle('active');
  }

  function backToOneDept(){
    Settings.switchSub('checklistsonedept');
    renderOneDept();
  }

  function setBType(v){ builderState.type = v; }
  function setDueTime(v){ builderState.dueTime = v; }

  function addItem(){
    builderState.items.push({ id:'cki'+Date.now()+Math.floor(Math.random()*1000), label:'', type:'checkbox', required:true, critical:false, helper:'', critConfig:null });
    renderBuilderItems();
  }
  function removeItem(id){
    builderState.items = builderState.items.filter(i=>i.id!==id);
    renderBuilderItems();
  }
  function updateItemField(id, field, value){
    const it = builderState.items.find(i=>i.id===id);
    if(!it) return;
    it[field] = value;
    if(field==='type'){ it.critical=false; it.critConfig=null; renderBuilderItems(); }
  }
  function toggleCritical(id){
    const it = builderState.items.find(i=>i.id===id);
    if(!it) return;
    it.critical = !it.critical;
    if(it.critical && !it.critConfig){
      it.critConfig = it.type==='text' ? {mode:'range', min:0, max:100, unit:''} : {mode:'yesno', safe:'yes'};
    }
    renderBuilderItems();
  }
  function setCritField(id, field, value){
    const it = builderState.items.find(i=>i.id===id);
    if(!it || !it.critConfig) return;
    it.critConfig[field] = value;
  }

  function renderBuilderItems(){
    const el = document.getElementById('cka-b-items');
    if(!el) return;
    el.innerHTML = builderState.items.map((it,i)=>{
      const critRow = !it.critical ? '' : (it.type==='text'
        ? `<div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap; margin-top:8px; font-size:11.5px; color:var(--ink-600);">Safe range
            <input class="tp-field-input" style="width:70px; padding:6px 8px;" type="number" value="${it.critConfig.min}" oninput="ChecklistAdmin.setCritField('${it.id}','min',this.value)">
            to <input class="tp-field-input" style="width:70px; padding:6px 8px;" type="number" value="${it.critConfig.max}" oninput="ChecklistAdmin.setCritField('${it.id}','max',this.value)">
            <input class="tp-field-input" style="width:60px; padding:6px 8px;" placeholder="unit" value="${esc(it.critConfig.unit||'')}" oninput="ChecklistAdmin.setCritField('${it.id}','unit',this.value)"></div>`
        : `<div style="display:flex; gap:8px; align-items:center; margin-top:8px; font-size:11.5px; color:var(--ink-600);">Safe answer
            <select class="tp-field-input" style="width:100px; padding:6px 8px;" onchange="ChecklistAdmin.setCritField('${it.id}','safe',this.value)">
              <option value="yes" ${it.critConfig.safe==='yes'?'selected':''}>Yes</option><option value="no" ${it.critConfig.safe==='no'?'selected':''}>No</option>
            </select></div>`);
      return `<div class="card" style="padding:12px 14px; margin-bottom:10px;">
        <div style="display:flex; gap:8px; flex-wrap:wrap; align-items:center;">
          <span style="cursor:grab; color:var(--ink-400);">⠿</span>
          <span style="font-size:11px; color:var(--ink-400); width:16px;">${i+1}.</span>
          <input class="tp-field-input" style="flex:2 1 220px;" placeholder="Item label (e.g. Walk-in cooler temperature)" value="${esc(it.label)}" oninput="ChecklistAdmin.updateItemField('${it.id}','label',this.value)">
          <select class="tp-field-input" style="flex:1 1 160px;" onchange="ChecklistAdmin.updateItemField('${it.id}','type',this.value)">
            ${Object.entries(ITEM_TYPES).map(([k,v])=>`<option value="${k}" ${it.type===k?'selected':''}>${v.icon} ${v.label}</option>`).join('')}
          </select>
          <label style="display:flex; align-items:center; gap:5px; font-size:11px; font-weight:600; color:var(--ink-600); white-space:nowrap;"><input type="checkbox" ${it.required?'checked':''} onchange="ChecklistAdmin.updateItemField('${it.id}','required',this.checked)"> Required</label>
          <label style="display:flex; align-items:center; gap:5px; font-size:11px; font-weight:600; color:var(--danger-600); white-space:nowrap;"><input type="checkbox" ${it.critical?'checked':''} onchange="ChecklistAdmin.toggleCritical('${it.id}')"> Critical</label>
          <span class="op-mini danger" style="cursor:pointer;" onclick="ChecklistAdmin.removeItem('${it.id}')" title="Remove item">🗑</span>
        </div>
        <input class="tp-field-input" style="margin-top:8px;" placeholder="Helper text (optional) — where to look, what counts as a pass" value="${esc(it.helper||'')}" oninput="ChecklistAdmin.updateItemField('${it.id}','helper',this.value)">
        ${critRow}
      </div>`;
    }).join('') || '<p style="color:var(--ink-400); font-size:12.5px;">No items yet — add the first one below.</p>';
    const count = document.getElementById('cka-b-count');
    if(count) count.textContent = builderState.items.length + ' item' + (builderState.items.length===1?'':'s') + ' · ' + builderState.items.filter(i=>i.critical).length + ' critical';
  }

  function saveChecklist(){
    if(!builderState.name){ App.stub('Give the checklist a name first'); return; }
    if(!builderState.items.length){ App.stub('Add at least one item before saving'); return; }
    if(!builderState.roles.length && !builderState.jobRoles.length){ App.stub('Assign at least one user type or job role first'); return; }
    // Kept for the standalone Checklists app's older single-role card
    // display, which still reads t.role — everything here reads the
    // real roles/jobRoles arrays instead.
    builderState.role = [...builderState.roles, ...builderState.jobRoles].join(', ') || 'Unassigned';
    const templates = allTemplates();
    if(builderState.id){
      const idx = templates.findIndex(t=>t.id===builderState.id);
      if(idx>-1) templates[idx] = builderState;
    } else {
      builderState.id = 't-' + Date.now();
      templates.unshift(builderState);
    }
    App.stub('Checklist saved: ' + builderState.name);
    backToOneDept();
  }

  document.getElementById('cka-b-days').addEventListener('click', (e)=>{
    const chip = e.target.closest('.day-chip');
    if(!chip || !builderState) return;
    chip.classList.toggle('active');
    builderState.days = Array.from(document.querySelectorAll('#cka-b-days .day-chip.active')).map(c=>c.dataset.day);
  });

  /* ---------- Reports — scoped to checklists, sourced from the same
     live instances the standalone app's own Reports view uses. ---------- */
  function openReports(){ renderReports(); }
  function setReportsPeriod(days, el){
    reportsDays = days;
    document.querySelectorAll('#set-view-checklistsreports .type-pill').forEach(p=>p.classList.toggle('active', p===el));
    renderReports();
  }
  function renderReports(){
    const statsEl = document.getElementById('cka-rp-stats');
    const tbody = document.getElementById('cka-rp-tbody');
    if(!statsEl || !tbody) return;
    const templates = allTemplates();
    const since = Date.now() - reportsDays*86400000;
    const inWindow = allInstances().filter(i=>{
      const when = i.completedAt || i.startedAt || i.dueAt;
      return when && new Date(when).getTime() >= since;
    });
    const completed = inWindow.filter(i=>i.status==='completed').length;
    const missed = inWindow.filter(i=>i.status==='missed' || i.status==='overdue').length;
    const flagged = inWindow.reduce((s,i)=>s+(i.flagCount||0),0);
    const rate = inWindow.length ? Math.round(100*completed/inWindow.length) : 0;
    const stat = (label,val,color)=>`<div class="card" style="padding:16px 18px;"><div style="font-size:10.5px; font-weight:700; text-transform:uppercase; letter-spacing:0.04em; color:var(--ink-400); margin-bottom:6px;">${label}</div><div style="font-family:var(--font-display,'Fraunces',serif); font-size:26px; font-weight:600; color:${color||'var(--navy-950)'};">${val}</div></div>`;
    statsEl.innerHTML = stat('Runs', inWindow.length) + stat('Completed', completed, 'var(--success-600)') + stat('Missed / Overdue', missed, missed?'var(--danger-600)':undefined) + stat('Completion rate', rate+'%');

    tbody.innerHTML = inWindow.slice().sort((a,b)=> new Date(b.completedAt||b.dueAt) - new Date(a.completedAt||a.dueAt)).map(i=>{
      const t = templates.find(x=>x.id===i.templateId) || {};
      const statusLabel = i.status==='completed' ? 'Completed' : i.status==='missed' ? 'Missed' : i.status==='overdue' ? 'Overdue' : 'Pending';
      const statusColor = i.status==='completed' ? 'var(--success-600)' : (i.status==='missed'||i.status==='overdue') ? 'var(--danger-600)' : 'var(--warning-600)';
      const when = i.completedAt ? new Date(i.completedAt).toLocaleString('en-US',{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}) : '—';
      return `<tr>
        <td>${esc(t.name||i.templateId)}</td><td>${esc(t.department||'—')}</td><td>${esc(i.assignedTo||'—')}</td>
        <td style="color:${statusColor}; font-weight:700;">${statusLabel}</td><td>${when}</td>
        <td>${i.flagCount ? `<span style="color:var(--danger-600); font-weight:700;">⚑ ${i.flagCount}</span>` : '—'}</td>
      </tr>`;
    }).join('') || '<tr><td colspan="6" style="text-align:center; color:var(--ink-400); padding:16px;">No runs in this period.</td></tr>';
  }

  return {
    renderDepts, backToDepts, openDept, toggleActive, removeChecklist,
    startNew, cancelNew, confirmNew, editChecklist, backToOneDept,
    toggleAssign, setBType, setDueTime, addItem, removeItem, updateItemField, toggleCritical, setCritField, saveChecklist,
    openReports, setReportsPeriod,
  };
})();

