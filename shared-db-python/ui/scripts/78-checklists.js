/* ============================================================
   MODULE: CHECKLISTS — integrated from the standalone build.
   ============================================================ */
window.Checklists = (function(){
  if (!document.getElementById('view-create')) return null;

  /* =========================================================
     DATA MODEL — mirrors the 5-table shape from the original
     spec (templates / items / schedules / instances / responses),
     just flattened into JS objects for this standalone build.
     ========================================================= */

  const ITEM_TYPES = {
    checkbox: { label:'Checkbox', icon:'☑️' },
    yesno:    { label:'Yes / No', icon:'🔀' },
    text:     { label:'Text / Number', icon:'✏️' },
    photo:    { label:'Photo', icon:'📷' },
    video:    { label:'Micro-video (<15s)', icon:'🎥' },
    qr:       { label:'Scan QR code', icon:'▦' }
  };

  let templates = [
    {
      id:'t-kitchen-open', name:'Kitchen — Opening Checklist', department:'Kitchen', type:'opening', active:true,
      role:'Supervisor', roles:['Supervisor'], jobRoles:[], days:['Mon','Tue','Wed','Thu','Fri','Sat','Sun'], dueTime:'07:00', remindMins:15,
      items:[
        { id:'i1', label:'Walk-in cooler temperature', type:'text', required:true, critical:true, helper:'Digital readout, left wall by the door', critConfig:{ mode:'range', min:1, max:4, unit:'°C' } },
        { id:'i2', label:'Freezer temperature', type:'text', required:true, critical:true, helper:'Walk-in freezer, back panel', critConfig:{ mode:'range', min:-22, max:-18, unit:'°C' } },
        { id:'i3', label:'Hand-wash stations stocked — soap & towels', type:'yesno', required:true, critical:true, helper:'', critConfig:{ mode:'yesno', safe:'yes' } },
        { id:'i4', label:'Fire suppression indicator light is green', type:'yesno', required:true, critical:true, helper:'Above the hood, kitchen line', critConfig:{ mode:'yesno', safe:'yes' } },
        { id:'i5', label:'Photo: prep line set up and clean', type:'photo', required:true, critical:false, helper:'' },
        { id:'i6', label:'Temperature log sheet signed', type:'checkbox', required:true, critical:false, helper:'' }
      ]
    },
    {
      id:'t-bar-close', name:'Bar — Closing Checklist', department:'Bar', type:'closing', active:true,
      role:'Supervisor', roles:['Supervisor'], jobRoles:[], days:['Mon','Tue','Wed','Thu','Fri','Sat','Sun'], dueTime:'23:30', remindMins:15,
      items:[
        { id:'i1', label:'Cash drawer reconciled to till report', type:'yesno', required:true, critical:true, helper:'', critConfig:{ mode:'yesno', safe:'yes' } },
        { id:'i2', label:'Liquor cabinet locked', type:'yesno', required:true, critical:true, helper:'', critConfig:{ mode:'yesno', safe:'yes' } },
        { id:'i3', label:'Photo: bar top wiped and clear', type:'photo', required:true, critical:false, helper:'' },
        { id:'i4', label:'Glassware washer emptied and switched off', type:'checkbox', required:true, critical:false, helper:'' },
        { id:'i5', label:'Ice well cleaned and covered', type:'checkbox', required:true, critical:false, helper:'' },
        { id:'i6', label:'Scan POS terminal tag to confirm shutdown', type:'qr', required:true, critical:false, helper:'Tag is on the underside of the terminal' }
      ]
    },
    {
      id:'t-foh-interim', name:'Front of House — Interim Checklist', department:'Front of House', type:'interim', active:true,
      role:'Department Head', roles:['Department Head'], jobRoles:['Handling Guest Complaints with Grace and Professionalism'], days:['Mon','Tue','Wed','Thu','Fri','Sat','Sun'], dueTime:'15:00', remindMins:10,
      items:[
        { id:'i1', label:'Restroom supplies stocked', type:'yesno', required:true, critical:false, helper:'' },
        { id:'i2', label:'Fire exit clear and unlocked', type:'yesno', required:true, critical:true, helper:'Rear exit, past the service corridor', critConfig:{ mode:'yesno', safe:'yes' } },
        { id:'i3', label:'Photo: dining room floor condition', type:'photo', required:true, critical:false, helper:'' },
        { id:'i4', label:'Covers seated vs. reservations', type:'text', required:true, critical:false, helper:'Enter the number seated so far' },
        { id:'i5', label:'Host stand tidy', type:'checkbox', required:true, critical:false, helper:'' }
      ]
    }
  ];

  function fmtTime(d){ return d.toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'}); }
  function daysAgo(n){ const d = new Date(); d.setDate(d.getDate()-n); return d; }
  function dateStr(d){ return d.toISOString().slice(0,10); }

  let instances = [];
  let alerts = [];
  let alertSeq = 0;

  function seedInstances(){
    const today = new Date();
    instances = [
      // TODAY — pending, ready to actually fill in live
      { id:'r1', templateId:'t-kitchen-open', businessDate:dateStr(today), assignedTo:'Sally Rowe', status:'pending', dueAt: setTime(today,'07:00'), startedAt:null, completedAt:null, responses:{}, flagCount:0 },
      // TODAY — already completed, with one critical flag, to show history + escalation worked
      { id:'r2', templateId:'t-bar-close', businessDate:dateStr(today), assignedTo:'Peter Cowan', status:'completed', dueAt: setTime(today,'23:30'),
        startedAt: setTime(today,'23:12'), completedAt: setTime(today,'23:21'),
        responses:{ i1:{value:'yes',flagged:false}, i2:{value:'no',flagged:true,comment:'Cabinet was open — key had been left in it, locked and reported to duty manager.'}, i3:{value:'photo:captured',flagged:false}, i4:{value:true,flagged:false}, i5:{value:true,flagged:false}, i6:{value:'qr:DONE-POS-014',flagged:false} },
        flagCount:1 },
      // TODAY — overdue, never started, to show the missed-deadline notification
      { id:'r3', templateId:'t-foh-interim', businessDate:dateStr(today), assignedTo:'Herman Hodge', status:'overdue', dueAt: setTime(today,'15:00'), startedAt:null, completedAt:null, responses:{}, flagCount:0 },
    ];
    // history for weekly/monthly report trend data
    for(let n=1; n<=13; n++){
      const day = daysAgo(n);
      const dstr = dateStr(day);
      [{t:'t-kitchen-open', a:'Sally Rowe', due:'07:00'}, {t:'t-bar-close', a:'Peter Cowan', due:'23:30'}, {t:'t-foh-interim', a:'Herman Hodge', due:'15:00'}].forEach((cfg, idx)=>{
        const flagged = (n===4 && idx===0) || (n===9 && idx===2);
        instances.push({
          id:'h'+n+'-'+idx, templateId:cfg.t, businessDate:dstr, assignedTo:cfg.a,
          status: (n===6 && idx===1) ? 'missed' : 'completed',
          dueAt: setTime(day,cfg.due), startedAt: setTime(day,cfg.due), completedAt: setTime(day,cfg.due),
          responses:{}, flagCount: flagged ? 1 : 0
        });
      });
    }
  }
  function setTime(baseDate, hm){
    const [h,m] = hm.split(':').map(Number);
    const d = new Date(baseDate); d.setHours(h,m,0,0); return d;
  }
  seedInstances();

  function pushAlert(kind, title, body){
    alertSeq++;
    alerts.unshift({ id:'a'+alertSeq, kind, title, body, at:new Date() });
    renderAlerts();
    if(kind !== 'note') showToast(kind==='instant' ? '🔴' : kind==='overdue' ? '⏰' : '📋', title, body);
  }
  // seed a couple of alerts that "already happened" so the panel isn't empty on load
  pushAlert('instant', 'Liquor cabinet not locked', 'Bar — Closing Checklist · Peter Cowan · flagged the moment it was answered');
  pushAlert('rollup', 'Bar Closing submitted with 1 flag', 'Peter Cowan · 23:21 · see the run for details');
  pushAlert('overdue', 'Front of House Interim is overdue', 'Due 3:00 PM, never started · Herman Hodge notified');

  /* =========================================================
     ROLE / PERMISSIONS
     ========================================================= */
  const ROLES = {
    user:    { name:'Sally Rowe',     title:'User',        can:{ create:false, review:false } },
    manager: { name:'Herman Hodge',   title:'Dept. Head',  can:{ create:false, review:true  } },
    admin:   { name:'Mark Dickinson', title:'HR / Admin',  can:{ create:true,  review:true  } }
  };
  let currentRole = 'user';

  function applyRolePermissions(){
    const r = ROLES[currentRole];
    document.getElementById('lockCreate').style.display = r.can.create ? 'none' : 'inline';
    document.getElementById('lockReports').style.display = r.can.review ? 'none' : 'inline';
    document.querySelectorAll('.role-opt').forEach(o=> o.classList.toggle('active', o.dataset.role===currentRole));
  }

  function guardedSwitchView(name){
    const r = ROLES[currentRole];
    if(name==='create' && !r.can.create){ showToast('🔒','HR / Admin only','Ask an admin to build or edit checklist templates.'); return; }
    if(name==='reports' && !r.can.review){ showToast('🔒','Needs review access','Supervisors, Dept. Heads and above can see Reports.'); return; }
    switchView(name);
  }

  function switchView(name){
    document.querySelectorAll('.nav-item[data-view]').forEach(n=> n.classList.toggle('active', n.dataset.view===name));
    document.querySelectorAll('.view').forEach(v=> v.classList.remove('active'));
    document.getElementById('view-'+name).classList.add('active');
    const titles = { create:['Create Checklist','Build once, run every day'], fill:['Fill In Checklist','My Checklists Today'], reports:['Reports','Consolidated results'] };
    document.getElementById('topCrumb').textContent = titles[name][0];
    document.getElementById('topTitle').textContent = titles[name][1];
    if(name==='create') renderTemplateList();
    if(name==='fill') renderTodayGrid();
    if(name==='reports') renderReports();
  }

  /* =========================================================
     TOASTS + ALERTS PANEL
     ========================================================= */
  function showToast(icon, title, body){
    let layer = document.getElementById('ckToastLayer');
    if(!layer){
      layer = document.createElement('div');
      layer.id = 'ckToastLayer';
      layer.style.cssText = 'position:fixed; top:18px; right:18px; z-index:500; display:flex; flex-direction:column; gap:8px; max-width:340px;';
      document.body.appendChild(layer);
    }
    const el = document.createElement('div');
    el.className = 'card';
    el.style.cssText = 'padding:12px 14px; display:flex; gap:10px; align-items:flex-start; animation:fadein .25s ease;';
    el.innerHTML = '<div style="width:30px;height:30px;border-radius:9px;background:var(--gold-100);display:flex;align-items:center;justify-content:center;font-size:14px;flex:none;">'+icon+'</div><div><b style="display:block;font-size:12px;color:var(--navy-950);margin-bottom:2px;">'+title+'</b><span style="font-size:10.5px;color:var(--ink-600);line-height:1.4;">'+body+'</span></div>';
    layer.appendChild(el);
    setTimeout(()=>{ el.style.transition='opacity .3s ease'; el.style.opacity='0'; setTimeout(()=> el.remove(), 320); }, 5000);
  }

  function renderAlerts(){
    const list = document.getElementById('alertsList');
    const badge = document.getElementById('bellBadge');
    if(!alerts.length){
      list.innerHTML = '<div class="alerts-empty">No alerts right now.</div>';
      badge.hidden = true;
      return;
    }
    badge.hidden = false;
    badge.textContent = alerts.length > 9 ? '9+' : alerts.length;
    list.innerHTML = alerts.map(a=>{
      const ic = a.kind==='instant' ? '🔴' : a.kind==='overdue' ? '⏰' : '📋';
      return '<div class="alert-row"><div class="alert-ic '+a.kind+'">'+ic+'</div><div class="alert-body"><b>'+a.title+'</b><span>'+a.body+'</span><span class="tm">'+fmtTime(a.at)+'</span></div></div>';
    }).join('');
  }
  document.getElementById('bellBtn').addEventListener('click', ()=>{
    document.getElementById('alertsPanel').classList.toggle('show');
    document.getElementById('alertsScrim').classList.toggle('show');
  });
  document.getElementById('alertsScrim').addEventListener('click', ()=>{
    document.getElementById('alertsPanel').classList.remove('show');
    document.getElementById('alertsScrim').classList.remove('show');
  });
  document.getElementById('alertsClear').addEventListener('click', ()=>{
    alerts = []; renderAlerts();
  });

  /* =========================================================
     CREATE VIEW — template list
     ========================================================= */
  function renderTemplateList(){
    const grid = document.getElementById('tplGrid');
    const cards = templates.map(t=>{
      const critCount = t.items.filter(i=>i.critical).length;
      return '<div class="card tpl-card">'
        + '<div class="tpl-card-top"><div><div class="tpl-dept">'+t.department+'</div><h4>'+t.name+'</h4></div><span class="type-tag '+t.type+'">'+t.type+'</span></div>'
        + '<div class="tpl-meta"><div><b>'+t.items.length+'</b>Items</div><div><b>'+critCount+'</b>Critical</div></div>'
        + '<div class="tpl-sched">Assigned to <b>'+t.role+'</b> · Due '+t.dueTime+' · '+(t.days.length===7?'Every day':t.days.length+' days/week')+'</div>'
        + '<div class="tpl-actions"><button onclick="Checklists.editTemplate(\''+t.id+'\')">✎ Edit</button><button onclick="Checklists.duplicateTemplate(\''+t.id+'\')">⧉ Duplicate</button>'
        + '<label class="switch sm" style="margin-left:auto;"><input type="checkbox" '+(t.active?'checked':'')+' onchange="Checklists.toggleActive(\''+t.id+'\')"><span class="slider"></span></label></div>'
        + '</div>';
    }).join('');
    grid.innerHTML = cards + '<div class="tpl-new-card" onclick="Checklists.newTemplate()"><div class="plus">+</div>New Checklist</div>';
  }
  function toggleActive(id){ const t = templates.find(x=>x.id===id); t.active = !t.active; showToast('✓', t.active?'Activated':'Paused', t.name); }
  function duplicateTemplate(id){
    const t = templates.find(x=>x.id===id);
    const copy = JSON.parse(JSON.stringify(t));
    copy.id = 't-'+Date.now();
    copy.name = t.name + ' (copy)';
    templates.push(copy);
    renderTemplateList();
    showToast('⧉','Duplicated', copy.name);
  }

  /* =========================================================
     CREATE VIEW — builder
     ========================================================= */
  let builderState = null; // { id|null, name, department, type, items:[], role, days, dueTime, remindMins }
  let itemSeq = 0;

  function newTemplate(){
    builderState = { id:null, name:'', department:'Kitchen', type:'opening', items:[], role:'Supervisor', days:['Mon','Tue','Wed','Thu','Fri','Sat','Sun'], dueTime:'07:00', remindMins:15 };
    openBuilder();
  }
  function editTemplate(id){
    const t = templates.find(x=>x.id===id);
    builderState = JSON.parse(JSON.stringify(t));
    openBuilder();
  }
  function openBuilder(){
    document.getElementById('create-list-panel').style.display = 'none';
    document.getElementById('create-builder-panel').style.display = 'block';
    document.getElementById('b-name').value = builderState.name;
    document.getElementById('b-dept').value = builderState.department;
    document.getElementById('b-role').value = builderState.role;
    document.getElementById('b-duetime').value = builderState.dueTime;
    document.getElementById('b-remind').value = String(builderState.remindMins);
    document.querySelectorAll('#b-type-row .type-pill').forEach(p=> p.classList.toggle('active', p.dataset.type===builderState.type));
    document.querySelectorAll('#b-days .day-chip').forEach(c=> c.classList.toggle('active', builderState.days.includes(c.dataset.day)));
    renderBuilderItems();
    renderPreview();
  }
  function backToList(){
    document.getElementById('create-builder-panel').style.display = 'none';
    document.getElementById('create-list-panel').style.display = 'block';
    renderTemplateList();
  }
  function setType(el, type){
    builderState.type = type;
    document.querySelectorAll('#b-type-row .type-pill').forEach(p=> p.classList.toggle('active', p===el));
    renderPreview();
  }
  document.getElementById('b-days').addEventListener('click', (e)=>{
    const chip = e.target.closest('.day-chip'); if(!chip) return;
    chip.classList.toggle('active');
    builderState.days = Array.from(document.querySelectorAll('#b-days .day-chip.active')).map(c=>c.dataset.day);
    renderPreview();
  });

  function addItem(){
    itemSeq++;
    builderState.items.push({ id:'ni'+itemSeq, label:'', type:'checkbox', required:true, critical:false, helper:'', critConfig:null, attachments:[] });
    renderBuilderItems();
    renderPreview();
  }
  function removeItem(id){
    builderState.items = builderState.items.filter(i=>i.id!==id);
    renderBuilderItems();
    renderPreview();
  }
  function toggleAttachment(id, kind){
    const it = builderState.items.find(i=>i.id===id);
    if(!it.attachments) it.attachments = [];
    const idx = it.attachments.indexOf(kind);
    if(idx>-1) it.attachments.splice(idx,1); else it.attachments.push(kind);
    renderBuilderItems();
    renderPreview();
  }
  function updateItem(id, field, value){
    const it = builderState.items.find(i=>i.id===id);
    it[field] = value;
    if(field==='type'){
      // changing type swaps the whole control for this row — a full rebuild is correct here,
      // and it's an onchange (fires once on selection), not continuous typing, so no focus issue
      it.critConfig = null; it.critical = false;
      renderBuilderItems();
      renderPreview();
    } else if(field==='label'){
      // typed character-by-character — never touch #b-items here, or the input loses focus
      // on every keystroke. Just keep the live preview in sync.
      renderPreview();
    }
    // 'helper' and 'required' don't affect anything else on screen — update the model and stop.
  }
  function toggleCritical(id){
    const it = builderState.items.find(i=>i.id===id);
    it.critical = !it.critical;
    if(it.critical && !it.critConfig){
      if(it.type==='yesno' || it.type==='checkbox') it.critConfig = { mode:'yesno', safe:'yes' };
      else if(it.type==='text') it.critConfig = { mode:'range', min:0, max:10, unit:'' };
      else it.critConfig = { mode:'review' };
    }
    renderBuilderItems();
    renderPreview();
  }
  function setCritRange(id, field, value){
    const it = builderState.items.find(i=>i.id===id);
    it.critConfig[field] = field==='unit' ? value : parseFloat(value);
    renderPreview();
  }
  function setCritYesNo(id, safe){
    const it = builderState.items.find(i=>i.id===id);
    it.critConfig.safe = safe;
    renderBuilderItems();
    renderPreview();
  }

  function renderBuilderItems(){
    const wrap = document.getElementById('b-items');
    wrap.innerHTML = builderState.items.map((it,idx)=>{
      let critBlock = '';
      if(it.critical){
        if(it.critConfig.mode==='range'){
          critBlock = '<div class="critical-config"><div class="cc-label">🔴 Safe range for this critical item</div>'
            + '<div class="cc-range-row"><input class="field-input" type="number" value="'+it.critConfig.min+'" oninput="Checklists.setCritRange(\''+it.id+'\',\'min\',this.value)"><span>to</span><input class="field-input" type="number" value="'+it.critConfig.max+'" oninput="Checklists.setCritRange(\''+it.id+'\',\'max\',this.value)"><input class="field-input" style="width:60px;" placeholder="unit" value="'+(it.critConfig.unit||'')+'" oninput="Checklists.setCritRange(\''+it.id+'\',\'unit\',this.value)"></div></div>';
        } else if(it.critConfig.mode==='yesno'){
          critBlock = '<div class="critical-config"><div class="cc-label">🔴 Which answer is safe?</div>'
            + '<div class="cc-yn-row"><div class="cc-yn-btn '+(it.critConfig.safe==='yes'?'picked':'')+'" onclick="Checklists.setCritYesNo(\''+it.id+'\',\'yes\')">Yes is safe</div><div class="cc-yn-btn '+(it.critConfig.safe==='no'?'picked':'')+'" onclick="Checklists.setCritYesNo(\''+it.id+'\',\'no\')">No is safe</div></div></div>';
        } else {
          critBlock = '<div class="critical-config"><div class="cc-label">🔴 Critical — sent for manager review</div><div class="cc-note">Photo, video and QR criticals can\u2019t be auto-checked here — every submission routes to Reports for a human look.</div></div>';
        }
      }
      const typeOpts = Object.keys(ITEM_TYPES).map(k=> '<option value="'+k+'" '+(it.type===k?'selected':'')+'>'+ITEM_TYPES[k].label+'</option>').join('');
      const attKinds = ['photo','video','qr'].filter(k=> k !== it.type);
      const atts = it.attachments || [];
      const attachRow = '<div class="attach-row"><span class="attach-label">Also attach:</span>'
        + attKinds.map(k=> '<div class="attach-chip '+(atts.includes(k)?'active':'')+'" onclick="Checklists.toggleAttachment(\''+it.id+'\',\''+k+'\')">'+ITEM_TYPES[k].icon+' '+ITEM_TYPES[k].label.replace(' code','').replace('Scan QR','QR')+'</div>').join('')
        + '</div>';
      return '<div class="item-row">'
        + '<div class="item-row-top"><div class="item-num">'+(idx+1)+'</div>'
        + '<input class="field-input" style="flex:1;" placeholder="What needs checking?" value="'+(it.label||'').replace(/"/g,'&quot;')+'" oninput="Checklists.updateItem(\''+it.id+'\',\'label\',this.value)">'
        + '<div class="item-del" onclick="Checklists.removeItem(\''+it.id+'\')">✕</div></div>'
        + '<div class="item-row-opts">'
        + '<select class="field-select item-type-select" onchange="Checklists.updateItem(\''+it.id+'\',\'type\',this.value)">'+typeOpts+'</select>'
        + '<label class="item-toggle"><input type="checkbox" '+(it.required?'checked':'')+' onchange="Checklists.updateItem(\''+it.id+'\',\'required\',this.checked)" style="accent-color:var(--gold-600);">Required</label>'
        + '<label class="item-toggle"><input type="checkbox" '+(it.critical?'checked':'')+' onchange="Checklists.toggleCritical(\''+it.id+'\')" style="accent-color:var(--danger-600);">🔴 Critical</label>'
        + '</div>'
        + attachRow
        + critBlock
        + '<input class="field-input helper-input" placeholder="Helper text (optional) — where it is, what to look for" value="'+(it.helper||'').replace(/"/g,'&quot;')+'" oninput="Checklists.updateItem(\''+it.id+'\',\'helper\',this.value)">'
        + '</div>';
    }).join('') || '<div class="pv-empty">No items yet — add the first one below.</div>';
  }

  function renderPreview(){
    if(!builderState) return;
    const name = document.getElementById('b-name') ? document.getElementById('b-name').value : builderState.name;
    builderState.name = name;
    const dept = document.getElementById('b-dept').value;
    const box = document.getElementById('b-preview');
    if(!name && !builderState.items.length){
      box.innerHTML = '<div class="pv-empty">Start typing — this updates as you build.</div>';
      return;
    }
    box.innerHTML = '<div class="pv-dept">'+dept+' · <span class="type-tag '+builderState.type+'" style="padding:2px 8px;">'+builderState.type+'</span></div>'
      + '<h5>'+(name||'Untitled checklist')+'</h5>'
      + builderState.items.map(it=> '<div class="pv-item"><span class="pic">'+ITEM_TYPES[it.type].icon+'</span>'+(it.label||'Untitled item')+((it.attachments&&it.attachments.length)?'<span class="attach-tags">'+it.attachments.map(a=>ITEM_TYPES[a].icon).join(''):'')+(it.critical?'<span class="crit-dot"></span>':'')+'</div>').join('');
  }

  function saveTemplate(){
    const name = document.getElementById('b-name').value.trim();
    if(!name || !builderState.items.length){ showToast('⚠️','Almost there', 'Give it a name and at least one item first.'); return; }
    builderState.name = name;
    builderState.department = document.getElementById('b-dept').value;
    builderState.role = document.getElementById('b-role').value;
    builderState.dueTime = document.getElementById('b-duetime').value;
    builderState.remindMins = parseInt(document.getElementById('b-remind').value,10);
    if(builderState.id){
      const idx = templates.findIndex(t=>t.id===builderState.id);
      templates[idx] = builderState;
    } else {
      builderState.id = 't-'+Date.now();
      builderState.active = true;
      templates.push(builderState);
    }
    showToast('✓','Saved', name + ' is ready to run.');
    backToList();
  }

  /* =========================================================
     FILL IN VIEW — today grid
     ========================================================= */
  function statusLabel(st, flagCount){
    if(st==='pending') return {cls:'pending', txt:'Not started'};
    if(st==='progress') return {cls:'progress', txt:'In progress'};
    if(st==='overdue' || st==='missed') return {cls:'overdue', txt: st==='missed' ? 'Missed' : 'Overdue'};
    if(st==='completed') return flagCount>0 ? {cls:'completed flagged', txt:flagCount+' flagged'} : {cls:'completed', txt:'Completed'};
    return {cls:'pending', txt:st};
  }
  function todaysInstancesForRole(){
    const today = dateStr(new Date());
    const r = ROLES[currentRole];
    return instances.filter(i=>{
      if(i.businessDate !== today) return false;
      const t = templates.find(x=>x.id===i.templateId);
      if(!t) return false;
      if(currentRole==='admin') return true;
      if(currentRole==='manager') return t.role==='Department Head' || t.role==='Supervisor' || t.role==='Manager';
      return t.role==='Supervisor'; // demo: Sally (User) covers Supervisor-scheduled runs she's assigned to
    });
  }
  function renderTodayGrid(){
    const grid = document.getElementById('todayGrid');
    const list = todaysInstancesForRole();
    document.getElementById('fillBadge').hidden = true;
    const railBadge = document.getElementById('checklists-badge');
    if(railBadge) railBadge.textContent = '';
    const openCount = list.filter(i=> i.status==='pending' || i.status==='overdue').length;
    if(openCount>0){
      document.getElementById('fillBadge').hidden = false; document.getElementById('fillBadge').textContent = openCount;
      if(railBadge) railBadge.textContent = openCount;
    }
    if(!list.length){
      grid.innerHTML = '<div class="today-empty">Nothing assigned to you today. Enjoy the quiet.</div>';
      return;
    }
    grid.innerHTML = list.map(inst=>{
      const t = templates.find(x=>x.id===inst.templateId);
      const s = statusLabel(inst.status, inst.flagCount);
      const doneCt = Object.keys(inst.responses||{}).length;
      const pct = t.items.length ? Math.round((doneCt/t.items.length)*100) : 0;
      const clickable = inst.status==='pending' || inst.status==='progress';
      return '<div class="card run-card" '+(clickable?'onclick="Checklists.openRunner(\''+inst.id+'\')"':'onclick="Checklists.viewCompleted(\''+inst.id+'\')"')+'>'
        + '<div class="run-card-top"><span class="type-tag '+t.type+'">'+t.type+'</span><span class="status-tag '+s.cls+'"><span class="d"></span>'+s.txt+'</span></div>'
        + '<div class="rc-dept">'+t.department+'</div><h4>'+t.name+'</h4>'
        + '<div class="rc-due">Due <b>'+t.dueTime+'</b> · '+t.items.length+' items</div>'
        + (inst.status==='pending' ? '' : '<div class="rc-progress-track"><div class="rc-progress-fill" style="width:'+pct+'%;"></div></div><div class="rc-progress-label">'+doneCt+' / '+t.items.length+'</div>')
        + '</div>';
    }).join('');
  }

  /* =========================================================
     FILL IN VIEW — the runner
     ========================================================= */
  let activeInstance = null, activeTemplate = null, runStartedAt = null;

  function openRunner(instId){
    activeInstance = instances.find(i=>i.id===instId);
    activeTemplate = templates.find(t=>t.id===activeInstance.templateId);
    if(activeInstance.status==='pending'){ activeInstance.status='progress'; activeInstance.startedAt = new Date(); }
    runStartedAt = activeInstance.startedAt || new Date();
    document.getElementById('fill-today-panel').style.display = 'none';
    document.getElementById('fill-results-panel').style.display = 'none';
    document.getElementById('fill-runner-panel').style.display = 'block';
    document.getElementById('r-dept').textContent = activeTemplate.department;
    document.getElementById('r-name').textContent = activeTemplate.name;
    document.getElementById('r-due').innerHTML = 'Due <b>'+activeTemplate.dueTime+'</b> · assigned to <b>'+activeTemplate.role+'</b>';
    document.getElementById('r-typetag').textContent = activeTemplate.type;
    document.getElementById('r-typetag').className = 'type-tag '+activeTemplate.type;
    renderRunnerItems();
  }
  function backToToday(){
    activeInstance = null; activeTemplate = null;
    document.getElementById('fill-runner-panel').style.display = 'none';
    document.getElementById('fill-results-panel').style.display = 'none';
    document.getElementById('fill-today-panel').style.display = 'block';
    renderTodayGrid();
  }
  function viewCompleted(instId){
    // read-only peek — reuse the drill-in panel for consistency
    openDrill(instId);
  }

  function renderRunnerItems(){
    const wrap = document.getElementById('r-items');
    wrap.innerHTML = activeTemplate.items.map(it=> renderRunnerItem(it)).join('');
    updateRunnerProgress();
  }

  function renderRunnerItem(it){
    const resp = activeInstance.responses[it.id];
    const flagged = resp && resp.flagged;
    let control = '';
    if(it.type==='checkbox'){
      const checked = resp && resp.value===true;
      control = '<div class="ri-checkbox-row" onclick="Checklists.answerItem(\''+it.id+'\',\'checkbox\', '+(!checked)+')"><div class="ri-checkbox '+(checked?'checked':'')+'">'+(checked?'✓':'')+'</div><span>Mark as done</span></div>';
    } else if(it.type==='yesno'){
      const val = resp ? resp.value : null;
      const safe = it.critConfig ? it.critConfig.safe : null;
      const yesCls = val==='yes' ? (safe && safe!=='yes' ? 'picked-fail' : 'picked-safe') : '';
      const noCls  = val==='no'  ? (safe && safe!=='no'  ? 'picked-fail' : 'picked-safe') : '';
      control = '<div class="ri-yn-row"><div class="ri-yn-btn '+yesCls+'" onclick="Checklists.answerItem(\''+it.id+'\',\'yesno\',\'yes\')">Yes</div><div class="ri-yn-btn '+noCls+'" onclick="Checklists.answerItem(\''+it.id+'\',\'yesno\',\'no\')">No</div></div>';
    } else if(it.type==='text'){
      const val = resp ? resp.value : '';
      const unit = it.critConfig ? (it.critConfig.unit||'') : '';
      control = '<div class="ri-text-row"><input class="field-input" type="text" placeholder="Enter a value" value="'+(val||'')+'" onchange="Checklists.answerItem(\''+it.id+'\',\'text\',this.value)">'+(unit?'<span class="ri-unit">'+unit+'</span>':'')+'</div>'
        + (it.critConfig && it.critConfig.mode==='range' ? '<div class="ri-range-hint">Safe range: '+it.critConfig.min+'–'+it.critConfig.max+unit+'</div>' : '');
    } else if(it.type==='photo' || it.type==='video'){
      const has = resp && resp.value;
      const accept = it.type==='photo' ? 'image/*' : 'video/*';
      const capIcon = it.type==='photo' ? '📷' : '🎥';
      let statusTxt = it.type==='photo' ? 'Tap to take or choose a photo' : 'Tap to record or choose a clip — keep it under 15s';
      let statusCls = '';
      if(has){
        if(it.type==='video' && resp.durationWarn){ statusTxt = 'Captured — ' + resp.durationLabel + ' (over 15s, consider a shorter retake)'; statusCls='warn'; }
        else { statusTxt = it.type==='photo' ? 'Photo captured ✓' : 'Captured — ' + (resp.durationLabel||'') + ' ✓'; statusCls='ok'; }
      }
      control = '<div class="ri-capture-row"><div class="ri-capture-box" onclick="document.getElementById(\'file-'+it.id+'\').click()">'
        + (has ? (it.type==='photo' ? '<img src="'+resp.previewUrl+'">' : '<video src="'+resp.previewUrl+'" muted></video>') : capIcon)
        + '</div><input type="file" id="file-'+it.id+'" accept="'+accept+'" capture="environment" style="display:none;" onchange="Checklists.handleCapture(\''+it.id+'\',\''+it.type+'\',this)">'
        + '<div class="ri-capture-txt"><b>'+ITEM_TYPES[it.type].label+'</b><span class="'+statusCls+'">'+statusTxt+'</span></div></div>';
    } else if(it.type==='qr'){
      const has = resp && resp.value;
      control = '<div class="ri-capture-row"><div class="ri-capture-box" onclick="document.getElementById(\'file-'+it.id+'\').click()">'+(has?'✓':'▦')+'</div>'
        + '<input type="file" id="file-'+it.id+'" accept="image/*" capture="environment" style="display:none;" onchange="Checklists.handleQrCapture(\''+it.id+'\',this)">'
        + '<div class="ri-capture-txt"><b>Scan QR code</b><span class="'+(has?'ok':'')+'">'+(has ? 'Decoded: '+resp.value.replace('qr:','') : 'Tap to photograph the QR tag — decoded right here, no app needed')+'</span></div></div>';
    }
    let attachBlock = '';
    if(it.attachments && it.attachments.length){
      attachBlock = '<div class="ritem-attach">' + it.attachments.map(kind=>{
        const media = (resp && resp.media && resp.media[kind]) || null;
        const fileId = 'file-'+it.id+'-att-'+kind;
        if(kind==='qr'){
          return '<div class="ritem-attach-label">▦ Also scan a QR code</div>'
            + '<div class="ri-capture-row"><div class="ri-capture-box" onclick="document.getElementById(\''+fileId+'\').click()">'+(media?'✓':'▦')+'</div>'
            + '<input type="file" id="'+fileId+'" accept="image/*" capture="environment" style="display:none;" onchange="Checklists.handleQrCapture(\''+it.id+'\',this,\'qr\')">'
            + '<div class="ri-capture-txt"><b>Scan QR code</b><span class="'+(media?'ok':'')+'">'+(media ? 'Decoded: '+media.value : 'Tap to photograph the tag')+'</span></div></div>';
        }
        const accept = kind==='video' ? 'video/*' : 'image/*';
        const icon = kind==='photo' ? '📷' : '🎥';
        let statusTxt = kind==='photo' ? 'Tap to take or choose a photo' : 'Tap to record a clip — keep it under 15s';
        let statusCls = '';
        if(media){
          if(kind==='video' && media.durationWarn){ statusTxt = 'Captured — '+media.durationLabel+' (over 15s)'; statusCls='warn'; }
          else { statusTxt = (kind==='photo' ? 'Photo' : 'Video') + ' captured ✓'; statusCls='ok'; }
        }
        return '<div class="ritem-attach-label">'+icon+' Also attach a '+kind+'</div>'
          + '<div class="ri-capture-row"><div class="ri-capture-box" onclick="document.getElementById(\''+fileId+'\').click()">'
          + (media ? (kind==='photo' ? '<img src="'+media.previewUrl+'">' : '<video src="'+media.previewUrl+'" muted></video>') : icon)
          + '</div><input type="file" id="'+fileId+'" accept="'+accept+'" capture="environment" style="display:none;" onchange="Checklists.handleCapture(\''+it.id+'\',\''+kind+'\',this,\''+kind+'\')">'
          + '<div class="ri-capture-txt"><b>'+ITEM_TYPES[kind].label+'</b><span class="'+statusCls+'">'+statusTxt+'</span></div></div>';
      }).join('') + '</div>';
    }
    const needsComment = flagged;
    const comment = resp ? (resp.comment||'') : '';
    return '<div class="card ritem '+(flagged?'flagged':'')+'" id="ritem-'+it.id+'">'
      + '<div class="ritem-top"><div><p class="ritem-label">'+it.label+'</p>'+(it.helper?'<span class="ritem-helper">'+it.helper+'</span>':'')+'</div>'
      + '<div class="ritem-badges">'+(it.critical?'<span class="ritem-badge critical">Critical</span>':'')+(it.required?'<span class="ritem-badge required">Required</span>':'')+(resp?'<span class="ritem-badge done">✓</span>':'')+'</div></div>'
      + control
      + attachBlock
      + '<div class="ri-comment">'+(needsComment?'<div class="ri-comment-req">A comment is expected on flagged items</div>':'')+'<textarea class="field-input" placeholder="Comment (optional)" onchange="Checklists.setComment(\''+it.id+'\',this.value)">'+comment+'</textarea></div>'
      + '</div>';
  }

  function evaluateCritical(it, value){
    if(!it.critical || !it.critConfig) return { flagged:false };
    if(it.critConfig.mode==='range'){
      const n = parseFloat(value);
      if(isNaN(n)) return { flagged:false };
      const fail = n < it.critConfig.min || n > it.critConfig.max;
      return { flagged: fail, reason: fail ? (it.label+' is '+n+(it.critConfig.unit||'')+' — outside the safe range of '+it.critConfig.min+'–'+it.critConfig.max+(it.critConfig.unit||'')) : '' };
    }
    if(it.critConfig.mode==='yesno'){
      const fail = value !== it.critConfig.safe;
      return { flagged: fail, reason: fail ? (it.label+' was answered "'+value+'" — expected "'+it.critConfig.safe+'"') : '' };
    }
    return { flagged:false };
  }

  function answerItem(itemId, kind, value){
    const it = activeTemplate.items.find(i=>i.id===itemId);
    let storedValue = value;
    if(kind==='checkbox'){
      const critEval = it.critical ? evaluateCritical(it, value ? 'yes':'no') : {flagged:false};
      storedValue = value;
      setResponse(it, storedValue, critEval);
    } else {
      const critEval = evaluateCritical(it, value);
      setResponse(it, value, critEval);
    }
    renderRunnerItems();
  }
  function setResponse(it, value, critEval){
    const prevFlagged = activeInstance.responses[it.id] && activeInstance.responses[it.id].flagged;
    activeInstance.responses[it.id] = { value, flagged: critEval.flagged, comment: (activeInstance.responses[it.id]||{}).comment||'' };
    if(critEval.flagged && !prevFlagged){
      pushAlert('instant', it.label+' flagged', activeTemplate.name+' · '+ROLES[currentRole].name+' · '+critEval.reason);
    }
  }
  function setComment(itemId, text){
    if(!activeInstance.responses[itemId]) activeInstance.responses[itemId] = { value:null, flagged:false, comment:'' };
    activeInstance.responses[itemId].comment = text;
  }

  function handleCapture(itemId, type, input, slot){
    const file = input.files && input.files[0];
    if(!file) return;
    if(!activeInstance.responses[itemId]) activeInstance.responses[itemId] = { value:null, flagged:false, comment:'' };
    const url = URL.createObjectURL(file);
    if(type==='photo'){
      if(slot){
        if(!activeInstance.responses[itemId].media) activeInstance.responses[itemId].media = {};
        activeInstance.responses[itemId].media[slot] = { previewUrl:url };
      } else {
        Object.assign(activeInstance.responses[itemId], { value:'photo:captured', previewUrl:url });
      }
      renderRunnerItems();
    } else {
      const probe = document.getElementById('durationProbe');
      probe.src = url;
      probe.onloadedmetadata = function(){
        const dur = probe.duration;
        const warn = dur > 15;
        const durationLabel = dur.toFixed(1)+'s';
        if(slot){
          if(!activeInstance.responses[itemId].media) activeInstance.responses[itemId].media = {};
          activeInstance.responses[itemId].media[slot] = { previewUrl:url, durationWarn:warn, durationLabel };
        } else {
          Object.assign(activeInstance.responses[itemId], { value:'video:captured', previewUrl:url, durationWarn:warn, durationLabel });
        }
        renderRunnerItems();
      };
    }
  }
  function handleQrCapture(itemId, input, slot){
    const file = input.files && input.files[0];
    if(!file) return;
    const img = new Image();
    img.onload = function(){
      const canvas = document.getElementById('qrCanvas');
      canvas.width = img.width; canvas.height = img.height;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(img,0,0);
      const imageData = ctx.getImageData(0,0,canvas.width,canvas.height);
      let code = null;
      try { code = window.jsQR ? window.jsQR(imageData.data, imageData.width, imageData.height) : null; } catch(e){}
      if(code && code.data){
        if(!activeInstance.responses[itemId]) activeInstance.responses[itemId] = { value:null, flagged:false, comment:'' };
        if(slot){
          if(!activeInstance.responses[itemId].media) activeInstance.responses[itemId].media = {};
          activeInstance.responses[itemId].media.qr = { value: code.data };
        } else {
          activeInstance.responses[itemId].value = 'qr:'+code.data;
        }
      } else {
        showToast('⚠️','No QR code found','Try again with the tag centered and in focus.');
      }
      renderRunnerItems();
    };
    img.src = URL.createObjectURL(file);
  }

  function isItemFullyAnswered(it){
    const resp = activeInstance.responses[it.id];
    if(resp === undefined) return false;
    if(it.attachments && it.attachments.length){
      if(!resp.media) return false;
      for(let i=0;i<it.attachments.length;i++){ if(!resp.media[it.attachments[i]]) return false; }
    }
    return true;
  }

  function updateRunnerProgress(){
    const total = activeTemplate.items.length;
    const done = activeTemplate.items.filter(i=> isItemFullyAnswered(i)).length;
    const flags = Object.values(activeInstance.responses).filter(r=>r.flagged).length;
    document.getElementById('r-progfill').style.width = (total?Math.round(done/total*100):0)+'%';
    document.getElementById('r-progtext').textContent = done+' of '+total+' complete';
    document.getElementById('r-flagtext').textContent = flags ? flags+' flagged' : '';
    const requiredItems = activeTemplate.items.filter(i=>i.required);
    const allRequiredDone = requiredItems.every(i=> isItemFullyAnswered(i));
    document.getElementById('r-submit-btn').disabled = !allRequiredDone;
  }

  function submitRun(){
    activeInstance.status = 'completed';
    activeInstance.completedAt = new Date();
    const flaggedEntries = activeTemplate.items
      .map(it=> ({ it, resp: activeInstance.responses[it.id] }))
      .filter(x=> x.resp && x.resp.flagged);
    activeInstance.flagCount = flaggedEntries.length;

    if(flaggedEntries.length){
      const summary = flaggedEntries.map(x=> x.it.label).join('; ');
      pushAlert('rollup', activeTemplate.name+' submitted with '+flaggedEntries.length+' flag'+(flaggedEntries.length>1?'s':''), ROLES[currentRole].name+' · '+fmtTime(new Date())+' · '+summary);
    } else {
      pushAlert('note', activeTemplate.name+' submitted clean', ROLES[currentRole].name+' · no flags');
    }

    const secs = Math.max(1, Math.round((new Date() - runStartedAt)/1000));
    const mins = Math.floor(secs/60), rem = secs%60;
    const timeLabel = mins>0 ? mins+'m '+rem+'s' : rem+'s';

    document.getElementById('fill-runner-panel').style.display = 'none';
    document.getElementById('fill-results-panel').style.display = 'block';
    const icon = document.getElementById('res-icon');
    icon.className = 'results-icon ' + (flaggedEntries.length ? 'flagged' : 'clean');
    icon.textContent = flaggedEntries.length ? '⚠️' : '✓';
    document.getElementById('res-title').textContent = flaggedEntries.length ? 'Submitted — with items to review' : 'Checklist complete';
    document.getElementById('res-sub').textContent = activeTemplate.name + ' · ' + fmtTime(new Date());
    document.getElementById('res-done').textContent = Object.keys(activeInstance.responses).length + ' / ' + activeTemplate.items.length;
    document.getElementById('res-time').textContent = timeLabel;
    document.getElementById('res-flags').textContent = flaggedEntries.length;

    const flagsListBox = document.getElementById('res-flags-list');
    if(flaggedEntries.length){
      flagsListBox.style.display = 'block';
      document.getElementById('res-flags-rows').innerHTML = flaggedEntries.map(x=>
        '<div class="rf-row"><span class="ic">🔴</span><div><b>'+x.it.label+'</b><span>'+(x.resp.comment ? x.resp.comment : 'No comment added — the manager alert has the detail.')+'</span></div></div>'
      ).join('');
    } else {
      flagsListBox.style.display = 'none';
    }
  }

  /* =========================================================
     REPORTS VIEW
     ========================================================= */
  let currentPeriod = 'daily';
  function setPeriod(el, p){
    currentPeriod = p;
    document.querySelectorAll('.period-tab').forEach(t=> t.classList.toggle('active', t===el));
    renderReports();
  }
  function periodInstances(){
    const now = new Date();
    const cutoffDays = currentPeriod==='daily' ? 1 : currentPeriod==='weekly' ? 7 : 30;
    const cutoff = new Date(now); cutoff.setDate(cutoff.getDate() - cutoffDays);
    return instances.filter(i=>{
      const d = new Date(i.dueAt);
      if(d < cutoff) return false;
      if(currentRole==='admin') return true;
      const t = templates.find(x=>x.id===i.templateId);
      if(currentRole==='manager') return t && (t.role==='Department Head' || t.role==='Supervisor' || t.role==='Manager');
      return false;
    });
  }
  function renderReports(){
    document.getElementById('rpScopeNote').textContent = currentRole==='admin' ? 'Showing every department' : 'Showing your department';
    const list = periodInstances();
    const total = list.length;
    const completed = list.filter(i=>i.status==='completed').length;
    const missed = list.filter(i=>i.status==='missed' || i.status==='overdue').length;
    const flagged = list.reduce((s,i)=> s+(i.flagCount||0), 0);
    const rate = total ? Math.round((completed/total)*100) : 0;

    document.getElementById('rpStatGrid').innerHTML =
      '<div class="card rp-stat good"><b>'+rate+'%</b><span>Completion rate</span></div>'
      + '<div class="card rp-stat"><b>'+total+'</b><span>Checklists run</span></div>'
      + '<div class="card rp-stat danger"><b>'+flagged+'</b><span>Critical flags</span></div>'
      + '<div class="card rp-stat warn"><b>'+missed+'</b><span>Missed / overdue</span></div>'
      + '<div class="card rp-stat"><b>9m</b><span>Avg. minutes</span></div>';
    // (average minutes is illustrative for this demo — a real build would compute it from startedAt/completedAt on each instance)
    // (average minutes is illustrative for the demo — a real build would compute from startedAt/completedAt)
    document.getElementById('rpStatGrid').children[4].querySelector('b').textContent = '9m';

    const rows = list.slice().sort((a,b)=> new Date(b.dueAt)-new Date(a.dueAt));
    document.getElementById('rpTableBody').innerHTML = rows.length ? rows.map(inst=>{
      const t = templates.find(x=>x.id===inst.templateId);
      const s = statusLabel(inst.status, inst.flagCount);
      return '<tr onclick="Checklists.openDrill(\''+inst.id+'\')">'
        + '<td><div class="rp-name-chip"><b>'+t.name+'</b><span>'+t.department+'</span></div></td>'
        + '<td><span class="type-tag '+t.type+'">'+t.type+'</span></td>'
        + '<td>'+inst.assignedTo+'</td>'
        + '<td><span class="status-tag '+s.cls+'"><span class="d"></span>'+s.txt+'</span></td>'
        + '<td>'+(inst.completedAt ? fmtTime(new Date(inst.completedAt)) : '—')+'</td>'
        + '<td><span class="rp-flag-ct '+(inst.flagCount>0?'has':'none')+'">'+(inst.flagCount>0 ? '🔴 '+inst.flagCount : '—')+'</span></td>'
        + '</tr>';
    }).join('') : '<tr class="rp-empty-row"><td colspan="6">Nothing in this period yet.</td></tr>';
  }

  /* =========================================================
     DRILL-IN PANEL — used from Reports table and from "view completed" on Fill In
     ========================================================= */
  function openDrill(instId){
    const inst = instances.find(i=>i.id===instId);
    const t = templates.find(x=>x.id===inst.templateId);
    document.getElementById('d-dept').textContent = t.department;
    document.getElementById('d-name').textContent = t.name;
    document.getElementById('d-meta').textContent = inst.assignedTo + ' · ' + inst.businessDate + (inst.completedAt ? ' · completed '+fmtTime(new Date(inst.completedAt)) : ' · '+statusLabel(inst.status,0).txt);
    document.getElementById('d-items').innerHTML = t.items.map(it=>{
      const r = inst.responses[it.id];
      const val = !r ? '<span class="drill-item-val">Not answered</span>'
        : (typeof r.value === 'boolean') ? '<span class="drill-item-val '+(r.flagged?'fail':'')+'">'+(r.value?'Done':'Not done')+'</span>'
        : String(r.value).startsWith('photo:') ? '<span class="drill-item-val">📷 Photo on file</span>'
        : String(r.value).startsWith('video:') ? '<span class="drill-item-val">🎥 Video on file</span>'
        : String(r.value).startsWith('qr:') ? '<span class="drill-item-val">▦ '+r.value.replace('qr:','')+'</span>'
        : '<span class="drill-item-val '+(r.flagged?'fail':'')+'">'+r.value+(it.critConfig&&it.critConfig.unit?it.critConfig.unit:'')+'</span>';
      return '<div class="drill-item '+(r&&r.flagged?'flagged':'')+'"><div class="drill-item-top"><b>'+it.label+'</b>'+val+'</div>'
        + (r && r.comment ? '<div class="drill-comment">"'+r.comment+'"</div>' : '')
        + '</div>';
    }).join('');
    const canReview = ROLES[currentRole].can.review;
    document.getElementById('d-review-box').style.display = canReview ? 'block' : 'none';
    document.getElementById('d-review-input').value = inst.managerComment || '';
    document.getElementById('d-review-save').onclick = function(){
      inst.managerComment = document.getElementById('d-review-input').value;
      showToast('✓','Comment saved','Logged on this run for the record.');
      closeDrill();
    };
    document.getElementById('drillScrim').classList.add('show');
    document.getElementById('drillPanel').classList.add('show');
  }
  function closeDrill(){
    document.getElementById('drillScrim').classList.remove('show');
    document.getElementById('drillPanel').classList.remove('show');
  }
  document.getElementById('drillScrim').addEventListener('click', closeDrill);
  document.getElementById('drillClose').addEventListener('click', closeDrill);

  /* =========================================================
     NAV + ROLE SWITCHING + BOOT
     ========================================================= */
  document.querySelectorAll('.nav-item[data-view]').forEach(item=>{
    item.addEventListener('click', ()=> guardedSwitchView(item.dataset.view));
  });
  document.querySelectorAll('.role-opt').forEach(opt=>{
    opt.addEventListener('click', ()=>{
      currentRole = opt.dataset.role;
      applyRolePermissions();
      showToast('👤','Viewing as '+ROLES[currentRole].name, ROLES[currentRole].title+' permissions now apply');
      const active = document.querySelector('.nav-item.active');
      const activeView = active ? active.dataset.view : 'fill';
      if((activeView==='create' && !ROLES[currentRole].can.create) || (activeView==='reports' && !ROLES[currentRole].can.review)){
        switchView('fill');
      } else {
        switchView(activeView);
      }
    });
  });

  applyRolePermissions();
  renderAlerts();
  renderTodayGrid();

  return {
    newTemplate, editTemplate, duplicateTemplate, toggleActive, backToList, setType, addItem, removeItem, updateItem, toggleCritical, setCritRange, setCritYesNo, toggleAttachment, saveTemplate, renderPreview,
    openRunner, backToToday, viewCompleted, answerItem, setComment, handleCapture, handleQrCapture, submitRun,
    setPeriod, openDrill,
    getTemplates: ()=>templates,
    getInstances: ()=>instances,
    ITEM_TYPES,
  };
})();

