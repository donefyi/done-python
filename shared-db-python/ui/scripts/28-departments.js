/* =====================================================================
   DEPARTMENTS — Settings / Upload Central / Departments. Departments
   own Programs; each Program's sessions are managed through the same
   Program Session Manager used everywhere else (drag-drop, headers,
   the lot) — reached via the ⚙ Sessions link on each program row.
   ===================================================================== */
window.Departments = (function(){
  let depts = [
    { id:'d1', name:'Bar Department', location:'Global', deptHead:'Admin', active:true, programs:[
      { id:'p1', title:'Guest Engagement and Beverage Storytelling', orientation:'', days:80, examOn:false, sessions:0, users:[], creator:'Mark Dickinson', active:true },
      { id:'p2', title:'Craft Cocktail Creation and Mixology Mastery', orientation:'', days:80, examOn:false, sessions:0, users:[], creator:'Mark Dickinson', active:true },
    ]},
    { id:'d2', name:'BOH', location:'Global', deptHead:'Admin', active:true, programs:[
      { id:'p3', title:'Housekeeping Excellence Program (BOH - Retail)', orientation:'', days:80, examOn:false, sessions:0, users:['Peter Cowan'], creator:'Mark Dickinson', active:true },
      { id:'p4', title:'Inventory Control and Food Cost Management', orientation:'', days:80, examOn:false, sessions:0, users:[], creator:'Mark Dickinson', active:true },
      { id:'p5', title:'Culinary Techniques and Consistency Standards', orientation:'', days:80, examOn:false, sessions:0, users:[], creator:'Mark Dickinson', active:true },
      { id:'p6', title:'Kitchen Food Safety and HACCP Compliance', orientation:'', days:80, examOn:false, sessions:0, users:[], creator:'Mark Dickinson', active:true },
    ]},
    { id:'d3', name:'Front of House', location:'Global', deptHead:'Admin', active:true, programs:[
      { id:'p7', title:'Handling Guest Complaints with Grace and Professionalism', orientation:'', days:80, examOn:false, sessions:0, users:[], creator:'Mark Dickinson', active:true },
      { id:'p8', title:'Reservation and Table Management Systems', orientation:'', days:80, examOn:false, sessions:0, users:[], creator:'Mark Dickinson', active:true },
    ]},
    { id:'d4', name:'Done Team — The Way We Work', location:'Global', deptHead:'Mark Dickinson', active:true, programs:[
      { id:'p9', title:'No sessions in program', orientation:'1 Session Orientation', days:80, examOn:true, sessions:0, users:['one session test user'], creator:'Mark Dickinson', active:true },
      { id:'p10', title:'Done Team', orientation:'Welcome to Done! Orientation Program', days:100, examOn:true, sessions:8, users:['Mark Dickinson','Harry Winston','Online User','Philippe Supervisor','Evan Donalds','Hiren Kevadiya'], creator:'Mark Dickinson', active:true },
    ]},
  ];
  let seq = 10;
  let currentDeptId = null;
  let movingProgram = null; // { deptId, progId } while the Move modal is open

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
  function persist(){ Store.set('departments', depts); }
  function getById(id){ return depts.find(d=>d.id===id); }
  function userCount(d){ const set = new Set(); d.programs.forEach(p=>p.users.forEach(u=>set.add(u))); return set.size; }

  async function load(){
    const saved = await Store.get('departments');
    if(saved && saved.length) depts = saved;
    renderList();
  }

  // ---------- Departments list ----------
  function renderList(){
    const tbody = document.getElementById('dept-tbody');
    if(!tbody) return;
    const q = (document.getElementById('dept-search').value || '').toLowerCase();
    const showAll = document.getElementById('dept-showall-toggle').checked;
    const visible = depts.filter(d=> !q || d.name.toLowerCase().includes(q));
    tbody.innerHTML = visible.map(d=>{
      const progList = showAll
        ? `<ol style="margin:0; padding-left:18px;">${d.programs.map(p=>`<li><a class="hist-link" onclick="Departments.openDeptPrograms('${d.id}')" style="cursor:pointer;">${esc(p.title)}</a></li>`).join('')}</ol>`
        : `<a class="hist-link" onclick="Departments.openDeptPrograms('${d.id}')" style="cursor:pointer;">${d.programs.length} program${d.programs.length===1?'':'s'}</a>`;
      return `<tr>
        <td><span class="psm-drag">⠿</span></td>
        <td><a class="op-title-link" onclick="Departments.openDeptPrograms('${d.id}')">${esc(d.name)}</a></td>
        <td>${esc(d.location)}</td>
        <td>${d.programs.length ? progList : '<span style="color:var(--ink-400,#a39a89); font-size:12px;">No programs yet</span>'}</td>
        <td>${esc(d.deptHead)}</td>
        <td>${userCount(d)}</td>
        <td><span class="op-mini" style="cursor:pointer;" onclick="Departments.openDeptPrograms('${d.id}')" title="Manage programs">⚙</span></td>
        <td><label class="switch"><input type="checkbox" ${d.active?'checked':''} onchange="Departments.toggleActive('${d.id}')"><span class="slider"></span></label></td>
        <td>${deleteDeptIconHtml(d.id)}</td>
      </tr>`;
    }).join('') || '<tr><td colspan="9" style="text-align:center; color:var(--ink-400); padding:16px;">No departments match.</td></tr>';
  }

  function deleteDeptIconHtml(id){
    if(CurrentUser.isAdmin()) return `<span class="op-mini danger" onclick="Departments.removeDepartment('${id}')" title="Delete">🗑</span>`;
    return `<span class="op-mini" style="opacity:.35; cursor:not-allowed;" onclick="App.stub('Contact admin to delete')" title="Contact admin to delete">🗑</span>`;
  }
  function deleteProgIconHtml(deptId, progId){
    if(CurrentUser.isAdmin()) return `<span class="op-mini danger" onclick="Departments.removeProgram('${deptId}','${progId}')" title="Delete">🗑</span>`;
    return `<span class="op-mini" style="opacity:.35; cursor:not-allowed;" onclick="App.stub('Contact admin to delete')" title="Contact admin to delete">🗑</span>`;
  }

  function toggleActive(id){ const d = getById(id); if(d){ d.active = !d.active; persist(); renderList(); } }

  function startNew(){
    document.getElementById('dept-new-wrap').style.display = 'flex';
    const input = document.getElementById('dept-new-input');
    input.value = ''; input.focus();
  }
  function cancelNew(){ document.getElementById('dept-new-wrap').style.display = 'none'; }
  function confirmNew(){
    const input = document.getElementById('dept-new-input');
    const name = input.value.trim();
    if(!name){ App.stub('Give the department a name first'); return; }
    seq++;
    depts.push({ id:'d'+seq, name, location:'Global', deptHead:'Admin', active:true, programs:[] });
    persist();
    cancelNew();
    renderList();
    App.stub('"'+name+'" created');
  }
  function removeDepartment(id){
    const idx = depts.findIndex(x=>x.id===id);
    if(idx===-1) return;
    const d = depts[idx];
    depts.splice(idx,1);
    persist();
    renderList();
    DeleteLog.softDelete('Department', d.name, d.programs.length+' program(s) inside', ()=>{ depts.splice(idx,0,d); persist(); renderList(); });
  }

  // ---------- Merge Departments ----------
  function openMergeModal(){
    const wrap = document.getElementById('dm-merge-list');
    wrap.innerHTML = depts.map(d=>`<label style="display:flex; align-items:center; gap:8px; padding:7px 0; font-size:12.5px;"><input type="checkbox" class="dm-merge-check" value="${d.id}"> ${esc(d.name)} <span style="color:var(--ink-400,#a39a89);">(${d.programs.length} programs)</span></label>`).join('');
    document.getElementById('dm-merge-name').value = '';
    Modals.open('mergedept');
  }
  function confirmMerge(){
    const ids = [...document.querySelectorAll('.dm-merge-check:checked')].map(c=>c.value);
    if(ids.length < 2){ App.stub('Select at least two departments to merge'); return; }
    const targets = depts.filter(d=>ids.includes(d.id));
    const newName = document.getElementById('dm-merge-name').value.trim() || targets[0].name;
    const merged = { id:targets[0].id, name:newName, location:targets[0].location, deptHead:targets[0].deptHead, active:true, programs:targets.reduce((acc,d)=>acc.concat(d.programs),[]) };
    depts = depts.filter(d=>!ids.includes(d.id));
    depts.unshift(merged);
    persist();
    renderList();
    Modals.close('mergedept');
    App.stub(ids.length+' departments merged into "'+newName+'"');
  }

  // ---------- one department's Programs page ----------
  function openDeptPrograms(id){
    currentDeptId = id;
    const d = getById(id);
    if(!d) return;
    document.getElementById('dp-title').textContent = d.name + ': Programs';
    document.getElementById('dp-crumb').textContent = 'Settings / Upload Central / Departments / ' + d.name;
    Settings.switchSub('deptprogramslist');
    renderPrograms();
  }
  function backToList(){
    Settings.switchSub('deptprograms');
    renderList();
  }

  function orientationOptions(selected){
    const opts = (window.OrientPrograms && OrientPrograms._programs) ? OrientPrograms._programs() : [];
    return `<option value=""${selected?'':' selected'}>—</option>` + opts.map(o=>`<option${o===selected?' selected':''}>${esc(o)}</option>`).join('');
  }

  function hasJD(p){ return !!(p.jobDescription && p.jobDescription.summary && p.jobDescription.summary.trim()); }

  function programRowHtml(d, p){
    const usersHtml = p.users.length
      ? `<ul style="margin:0; padding-left:16px;">${p.users.slice(0,6).map(u=>`<li style="font-size:11.5px;"><a class="hist-link" style="cursor:pointer;" onclick="Departments.viewUsers()">${esc(u)}</a></li>`).join('')}${p.users.length>6?`<li style="font-size:11px; color:var(--ink-400,#a39a89);">+${p.users.length-6} more</li>`:''}</ul>`
      : '<span style="color:var(--ink-400,#a39a89); font-size:11.5px;">—</span>';
    return `<tr>
      <td><span class="psm-drag">⠿</span></td>
      <td><b class="prog-title-link" onclick="Departments.openJD('${d.id}','${p.id}')">${esc(p.title)}</b><span class="prog-jd-flag ${hasJD(p)?'done':'missing'}" ${hasJD(p)?`onclick="event.stopPropagation(); Departments.openJDUserView('${d.id}','${p.id}')"`:''}>${hasJD(p)?'👁 User View':'⚠️ No JD'}</span></td>
      <td><select class="op-select" style="max-width:200px;" onchange="Departments.setOrientation('${d.id}','${p.id}',this.value)">${orientationOptions(p.orientation)}</select></td>
      <td><span class="op-mini" style="cursor:pointer; color:var(--gold-600); font-weight:700;" onclick="Departments.manageSessions('${d.id}','${p.id}')" title="Manage sessions">⚙ ${p.sessions||0}</span></td>
      <td style="text-align:center;"><label class="switch sm"><input type="checkbox" ${p.examOn?'checked':''} onchange="Departments.toggleExam('${d.id}','${p.id}')"><span class="slider"></span></label></td>
      <td><input class="tp-field-input" type="number" min="1" value="${p.days}" style="max-width:80px; padding:6px 8px;" onchange="Departments.setDays('${d.id}','${p.id}',this.value)"></td>
      <td>${usersHtml}</td>
      <td style="font-size:11.5px;">${esc(p.creator)}</td>
      <td><label class="switch"><input type="checkbox" ${p.active?'checked':''} onchange="Departments.toggleProgramActive('${d.id}','${p.id}')"><span class="slider"></span></label></td>
      <td>
        <div class="row-actions">
          ${deleteProgIconHtml(d.id, p.id)}
          <span class="op-mini" style="cursor:pointer;" onclick="Departments.copyProgram('${d.id}','${p.id}')" title="Copy program">⧉</span>
          <span class="op-mini" style="cursor:pointer;" onclick="Departments.openMoveModal('${d.id}','${p.id}')" title="Move to another department">⇄</span>
        </div>
      </td>
    </tr>`;
  }

  function renderPrograms(){
    const d = getById(currentDeptId);
    if(!d) return;
    const activeBody = document.getElementById('dp-active-tbody');
    const inactiveBody = document.getElementById('dp-inactive-tbody');
    const active = d.programs.filter(p=>p.active);
    const inactive = d.programs.filter(p=>!p.active);
    if(activeBody) activeBody.innerHTML = active.map(p=>programRowHtml(d,p)).join('') || '<tr><td colspan="9" style="text-align:center; color:var(--ink-400); padding:16px;">No active programs — create one above.</td></tr>';
    if(inactiveBody) inactiveBody.innerHTML = inactive.map(p=>programRowHtml(d,p)).join('') || '<tr><td colspan="9" style="text-align:center; color:var(--ink-400); padding:16px;">No data available in table</td></tr>';
  }

  function startNewProgram(){
    document.getElementById('dp-new-wrap').style.display = 'flex';
    const input = document.getElementById('dp-new-input');
    input.value = ''; input.focus();
  }
  function cancelNewProgram(){ document.getElementById('dp-new-wrap').style.display = 'none'; }
  function confirmNewProgram(){
    const input = document.getElementById('dp-new-input');
    const title = input.value.trim();
    if(!title){ App.stub('Give the program a name first'); return; }
    const d = getById(currentDeptId);
    seq++;
    d.programs.push({ id:'p'+seq, title, orientation:'', days:30, examOn:false, sessions:0, users:[], creator:'Mark Dickinson', active:true, jobDescription:null });
    persist();
    cancelNewProgram();
    renderPrograms();
    App.stub('"'+title+'" created');
  }

  function setOrientation(deptId, progId, val){
    const d = getById(deptId); const p = d && d.programs.find(x=>x.id===progId);
    if(p){ p.orientation = val; persist(); }
  }
  function toggleExam(deptId, progId){
    const d = getById(deptId); const p = d && d.programs.find(x=>x.id===progId);
    if(p){ p.examOn = !p.examOn; persist(); }
  }
  function setDays(deptId, progId, val){
    const d = getById(deptId); const p = d && d.programs.find(x=>x.id===progId);
    if(p){ p.days = parseInt(val,10) || p.days; persist(); }
  }
  function toggleProgramActive(deptId, progId){
    const d = getById(deptId); const p = d && d.programs.find(x=>x.id===progId);
    if(p){ p.active = !p.active; persist(); renderPrograms(); }
  }
  function setProgramSessionCount(deptId, progId, count){
    const d = getById(deptId); const p = d && d.programs.find(x=>x.id===progId);
    if(p){ p.sessions = count; persist(); renderPrograms(); }
  }
  function manageSessions(deptId, progId){
    const d = getById(deptId); const p = d && d.programs.find(x=>x.id===progId);
    if(!p) return;
    if(!hasJD(p)){
      App.stub('Add a Job Description to "' + p.title + '" before adding sessions — click its title to add one');
      return;
    }
    ProgramSessionManager.open(p.title, 'ProgramSessions', 'upload', 'deptprogramslist', {
      storageKey: deptId + '::' + progId,
      onBack: ()=> openDeptPrograms(deptId),
      onSave: (count)=> setProgramSessionCount(deptId, progId, count)
    });
  }

  let jdTarget = null; // { deptId, progId }
  function ensureJDViewModal(){
    if(document.getElementById('jdv-scrim')) return;
    const el = document.createElement('div');
    el.id = 'jdv-scrim';
    el.innerHTML = `
      <div class="jdv-panel" onclick="event.stopPropagation()">
        <div class="jdv-hero">
          <button class="jdv-close" onclick="Departments.closeJDUserView()" aria-label="Close">✕</button>
          <div class="jdv-eyebrow">Job Description · User View</div>
          <h2 class="jdv-title" id="jdv-title"></h2>
        </div>
        <div class="jdv-info-row">
          <div class="jdv-chip"><span class="ic">👤</span><div><div class="lbl">Reports to</div><div class="val" id="jdv-reportsto"></div></div></div>
          <div class="jdv-chip"><span class="ic">🤝</span><div><div class="lbl">Works with</div><div class="val" id="jdv-workswith"></div></div></div>
        </div>
        <div class="jdv-body">
          <div class="jdv-sect-title">What this role does</div>
          <p class="jdv-summary" id="jdv-summary"></p>
        </div>
      </div>`;
    document.body.appendChild(el);
    el.addEventListener('click', closeJDUserView);
  }

  let currentViewedJD = null; // {deptId, progId} while looking at a real program's JD; null on the generic default example

  function fmtDateTime(ts){
    return new Date(ts).toLocaleString('en-US', { month:'short', day:'numeric', year:'numeric', hour:'numeric', minute:'2-digit' });
  }
  function fmtDateShort(ts){
    return new Date(ts).toLocaleDateString('en-US', { month:'short', day:'numeric', year:'numeric' });
  }

  function openDefaultJD(){
    currentViewedJD = null;
    renderJobDescView();
    App.switchView('jobdesc');
  }

  function openJDUserView(deptId, progId){
    const d = getById(deptId); const p = d && d.programs.find(x=>x.id===progId);
    if(!p || !hasJD(p)) return;
    currentViewedJD = { deptId, progId };
    renderJobDescView();
    App.switchView('jobdesc');
  }
  function closeJDUserView(){
    const el = document.getElementById('jdv-scrim');
    if(el) el.classList.remove('open');
  }

  function editCurrentJD(){
    if(currentViewedJD){ openJD(currentViewedJD.deptId, currentViewedJD.progId); }
    else { App.stub("This is the default example — open a program's Job Description from Departments & Programs to edit a real one"); }
  }

  function renderAcceptState(p){
    const pending = document.getElementById('jdp-accept-pending');
    const done = document.getElementById('jdp-accept-done');
    const accs = (p.jobDescription && p.jobDescription.acceptances) || [];
    if(accs.length){
      pending.style.display = 'none';
      done.style.display = 'block';
      const last = accs[accs.length-1];
      document.getElementById('jdp-accept-note').textContent = 'Accepted by ' + last.by + ' on ' + fmtDateTime(last.at);
    } else {
      pending.style.display = 'block';
      done.style.display = 'none';
    }
  }

  async function acceptCurrentJD(){
    if(!currentViewedJD){
      await Store.set('my_jd_accepted', { by:'Mark Dickinson', at: Date.now() });
      renderDefaultJDAcceptState();
      App.stub('Accepted — recorded with a timestamp in Certification and Reports');
      if(window.MyProgress && MyProgress.returnAfterCompletion) MyProgress.returnAfterCompletion();
      return;
    }
    const d = getById(currentViewedJD.deptId); const p = d && d.programs.find(x=>x.id===currentViewedJD.progId);
    if(!p || !p.jobDescription) return;
    p.jobDescription.acceptances = p.jobDescription.acceptances || [];
    p.jobDescription.acceptances.push({ by:'Mark Dickinson', at: Date.now() });
    persist();
    renderAcceptState(p);
    App.stub('Accepted — recorded with a timestamp in Certification and Reports');
    if(window.MyProgress && MyProgress.returnAfterCompletion) MyProgress.returnAfterCompletion();
  }

  async function renderDefaultJDAcceptState(){
    const rec = await Store.get('my_jd_accepted');
    const pending = document.getElementById('jdp-accept-pending');
    const done = document.getElementById('jdp-accept-done');
    if(rec){
      pending.style.display = 'none';
      done.style.display = 'block';
      document.getElementById('jdp-accept-note').textContent = 'Accepted by ' + rec.by + ' on ' + fmtDateTime(rec.at);
    } else {
      pending.style.display = 'block';
      done.style.display = 'none';
    }
  }

  function renderJobDescView(){
    if(!currentViewedJD){
      // The generic default example — same hardcoded hero/deck content as
      // before, but now with a real accept flow too (this is Mark's own
      // role, and it needs the same Read & Accept gate every other JD has).
      document.getElementById('jdp-hero-row').style.display = '';
      document.getElementById('jdp-deck-card').style.display = '';
      document.getElementById('jdp-summary-card').style.display = 'none';
      document.getElementById('jdp-accept-card').style.display = '';
      renderDefaultJDAcceptState();
      return;
    }
    const d = getById(currentViewedJD.deptId); const p = d && d.programs.find(x=>x.id===currentViewedJD.progId);
    if(!p || !p.jobDescription) return;
    const jd = p.jobDescription;

    document.getElementById('jdp-title').textContent = jd.title || p.title;
    document.getElementById('jdp-subtitle').textContent = 'Job description · ' + d.name + (jd.updatedAt ? ' · last edited ' + fmtDateShort(jd.updatedAt) : '');

    // No real photo/video or company deck exists per-role — shown only on the generic example above.
    document.getElementById('jdp-hero-row').style.display = 'none';
    document.getElementById('jdp-deck-card').style.display = 'none';

    document.getElementById('jdp-chip-title').textContent = jd.title || p.title;
    document.getElementById('jdp-chip-reportsto').textContent = jd.reportsTo || '—';
    document.getElementById('jdp-chip-workswith').textContent = jd.worksWith || '—';

    const qualCard = document.getElementById('jdp-qual-card');
    if(jd.qualities && jd.qualities.length){
      qualCard.style.display = '';
      document.getElementById('jdp-qual-cloud').innerHTML = jd.qualities.map((q,i)=>`<span class="qual-pill${i%5===0?' lg':''}"><span class="dot"></span>${esc(q)}</span>`).join('');
    } else { qualCard.style.display = 'none'; }

    const quoteCard = document.getElementById('jdp-quote-card');
    if(jd.quote){ quoteCard.style.display = ''; document.getElementById('jdp-quote-text').textContent = jd.quote; }
    else { quoteCard.style.display = 'none'; }

    const cad = jd.cadence || {};
    const fillList = (id, arr)=>{ const el = document.getElementById(id); el.innerHTML = (arr&&arr.length) ? arr.map(x=>`<li>${esc(x)}</li>`).join('') : '<li style="color:var(--ink-400);">Nothing set</li>'; };
    fillList('jdp-cadence-daily', cad.daily);
    fillList('jdp-cadence-weekly', cad.weekly);
    fillList('jdp-cadence-monthly', cad.monthly);
    fillList('jdp-cadence-quarterly', cad.quarterly);

    document.getElementById('jdp-summary-card').style.display = '';
    document.getElementById('jdp-summary-text').textContent = jd.summary || '';

    document.getElementById('jdp-accept-card').style.display = '';
    renderAcceptState(p);
  }

  function renderJDLog(){
    const tbody = document.getElementById('jdlog-tbody');
    if(!tbody) return;
    const rows = [];
    depts.forEach(d=>{
      d.programs.forEach(p=>{
        if(p.jobDescription && p.jobDescription.acceptances){
          p.jobDescription.acceptances.forEach(a=> rows.push({ program:p.title, dept:d.name, by:a.by, at:a.at }));
        }
      });
    });
    rows.sort((a,b)=>b.at-a.at);
    const countEl = document.getElementById('jdlog-count');
    if(countEl) countEl.textContent = rows.length;
    tbody.innerHTML = rows.length
      ? rows.map(r=>`<tr><td>${esc(r.program)}</td><td>${esc(r.dept)}</td><td>${esc(r.by)}</td><td>${fmtDateTime(r.at)}</td></tr>`).join('')
      : '<tr><td colspan="4" style="text-align:center; color:var(--ink-400); padding:16px;">No acceptances recorded yet.</td></tr>';
  }

  function ensureJDModal(){
    if(document.getElementById('jd-scrim')) return;
    const el = document.createElement('div');
    el.id = 'jd-scrim';
    el.innerHTML = `
      <div class="jd-panel" onclick="event.stopPropagation()">
        <div class="jd-head">
          <div><b id="jd-modal-title">Job Description</b><span>Required before sessions can be added to this program</span></div>
          <div style="display:flex; align-items:center; gap:10px;">
            <button class="op-rte-ai-btn" onclick="Departments.openJDAssist()" type="button">✨ AI Assist</button>
            <button class="aia-close" onclick="Departments.closeJD()" aria-label="Close">✕</button>
          </div>
        </div>
        <div class="jd-body">
          <div class="jd-row"><span class="field-label">Job title</span><input type="text" id="jd-title"></div>
          <div class="jd-row"><span class="field-label">Reports to</span><input type="text" id="jd-reportsto" placeholder="e.g. Head Chef"></div>
          <div class="jd-row"><span class="field-label">Works with</span><input type="text" id="jd-workswith" placeholder="e.g. Kitchen team, Front of House"></div>
          <div class="jd-row"><span class="field-label">Qualities of the person in this position</span><input type="text" id="jd-qualities" placeholder="Comma-separated — e.g. Fired up, Reliable, Great with people"></div>
          <div class="jd-row"><span class="field-label">Job summary — one memorable line</span><input type="text" id="jd-quote" placeholder="e.g. You make every guest feel like a regular."></div>
          <div class="jd-row"><span class="field-label">Daily — mindset &amp; presence</span><textarea id="jd-daily" placeholder="One activity per line…" style="min-height:70px;"></textarea></div>
          <div class="jd-row"><span class="field-label">Weekly activities</span><textarea id="jd-weekly" placeholder="One activity per line…" style="min-height:70px;"></textarea></div>
          <div class="jd-row"><span class="field-label">Monthly activities</span><textarea id="jd-monthly" placeholder="One activity per line…" style="min-height:70px;"></textarea></div>
          <div class="jd-row"><span class="field-label">Quarterly activities</span><textarea id="jd-quarterly" placeholder="One activity per line…" style="min-height:70px;"></textarea></div>
          <div class="jd-row"><span class="field-label">Summary &amp; responsibilities</span><textarea id="jd-summary" placeholder="What this role is responsible for day to day…"></textarea></div>
        </div>
        <div class="jd-foot">
          <button class="jd-cancel" onclick="Departments.closeJD()">Cancel</button>
          <button class="jd-save" onclick="Departments.saveJD()">Save Job Description</button>
        </div>
      </div>`;
    document.body.appendChild(el);
    el.addEventListener('click', closeJD);
  }

  function linesToList(text){ return (text||'').split('\n').map(s=>s.trim()).filter(Boolean); }
  function listToLines(arr){ return (arr||[]).join('\n'); }
  function tagsToText(arr){ return (arr||[]).join(', '); }
  function textToTags(text){ return (text||'').split(',').map(s=>s.trim()).filter(Boolean); }

  function openJD(deptId, progId){
    const d = getById(deptId); const p = d && d.programs.find(x=>x.id===progId);
    if(!p) return;
    jdTarget = { deptId, progId };
    ensureJDModal();
    const jd = p.jobDescription || {};
    const cadence = jd.cadence || {};
    document.getElementById('jd-modal-title').textContent = 'Job Description — ' + p.title;
    document.getElementById('jd-title').value = jd.title || p.title;
    document.getElementById('jd-reportsto').value = jd.reportsTo || '';
    document.getElementById('jd-workswith').value = jd.worksWith || '';
    document.getElementById('jd-qualities').value = tagsToText(jd.qualities);
    document.getElementById('jd-quote').value = jd.quote || '';
    document.getElementById('jd-daily').value = listToLines(cadence.daily);
    document.getElementById('jd-weekly').value = listToLines(cadence.weekly);
    document.getElementById('jd-monthly').value = listToLines(cadence.monthly);
    document.getElementById('jd-quarterly').value = listToLines(cadence.quarterly);
    document.getElementById('jd-summary').value = jd.summary || '';
    document.getElementById('jd-scrim').classList.add('open');
  }
  function openJDAssist(){
    if(!jdTarget) return;
    const d = getById(jdTarget.deptId); const p = d && d.programs.find(x=>x.id===jdTarget.progId);
    AIAssist.open('jd', { deptName: d ? d.name : '', progTitle: p ? p.title : '' });
  }

  function closeJD(){
    const el = document.getElementById('jd-scrim');
    if(el) el.classList.remove('open');
  }
  function saveJD(){
    if(!jdTarget) return;
    const d = getById(jdTarget.deptId); const p = d && d.programs.find(x=>x.id===jdTarget.progId);
    if(!p) return;
    const summary = document.getElementById('jd-summary').value.trim();
    if(!summary){ App.stub('Add at least a summary before saving'); return; }
    const existing = p.jobDescription || {};
    p.jobDescription = {
      title: document.getElementById('jd-title').value.trim() || p.title,
      reportsTo: document.getElementById('jd-reportsto').value.trim(),
      worksWith: document.getElementById('jd-workswith').value.trim(),
      qualities: textToTags(document.getElementById('jd-qualities').value),
      quote: document.getElementById('jd-quote').value.trim(),
      cadence: {
        daily: linesToList(document.getElementById('jd-daily').value),
        weekly: linesToList(document.getElementById('jd-weekly').value),
        monthly: linesToList(document.getElementById('jd-monthly').value),
        quarterly: linesToList(document.getElementById('jd-quarterly').value),
      },
      summary,
      acceptances: existing.acceptances || [], // preserved across edits — a re-save doesn't erase who already accepted the prior version
      updatedAt: Date.now(),
    };
    persist();
    renderPrograms();
    closeJD();
    App.stub('Job Description saved for "' + p.title + '" — sessions can now be added');
  }
  function viewUsers(){
    const catEl = document.querySelector('#view-settings .cat-item[data-cat="general"]');
    if(catEl) Settings.selectCategory(catEl, 'general');
    Settings.switchSub('userslist');
  }

  function removeProgram(deptId, progId){
    const d = getById(deptId);
    if(!d) return;
    const idx = d.programs.findIndex(x=>x.id===progId);
    if(idx===-1) return;
    const p = d.programs[idx];
    d.programs.splice(idx,1);
    persist();
    renderPrograms();
    DeleteLog.softDelete('Department Program', p.title, d.name, ()=>{ d.programs.splice(idx,0,p); persist(); renderPrograms(); });
  }
  function copyProgram(deptId, progId){
    const d = getById(deptId);
    const p = d && d.programs.find(x=>x.id===progId);
    if(!p) return;
    seq++;
    const copy = { ...p, id:'p'+seq, title:p.title+' (copy)', users:[], sessions:0 };
    d.programs.push(copy);
    persist();
    renderPrograms();
    App.stub('"'+p.title+'" copied as "'+copy.title+'"');
  }

  function openMoveModal(deptId, progId){
    movingProgram = { deptId, progId };
    const sel = document.getElementById('dm-move-target');
    sel.innerHTML = depts.filter(d=>d.id!==deptId).map(d=>`<option value="${d.id}">${esc(d.name)}</option>`).join('');
    Modals.open('moveprogram');
  }
  function confirmMove(){
    if(!movingProgram) return;
    const { deptId, progId } = movingProgram;
    const toId = document.getElementById('dm-move-target').value;
    const from = getById(deptId), to = getById(toId);
    if(!from || !to) return;
    const idx = from.programs.findIndex(x=>x.id===progId);
    if(idx===-1) return;
    const [p] = from.programs.splice(idx,1);
    to.programs.push(p);
    persist();
    Modals.close('moveprogram');
    renderPrograms();
    App.stub('"'+p.title+'" moved to '+to.name);
    movingProgram = null;
  }

  load();
  function findUserProgram(userName){
    for(const d of depts){
      for(const p of (d.programs||[])){
        if((p.users||[]).includes(userName)) return { deptId:d.id, progId:p.id, deptName:d.name, progTitle:p.title, jdTitle: p.jobDescription ? p.jobDescription.title : null, sessions:p.sessions, orientation:p.orientation, examOn:!!p.examOn };
      }
    }
    return null;
  }
  function assignUserToProgram(deptId, progId, userName){
    const d = getById(deptId); const p = d && d.programs.find(x=>x.id===progId);
    if(!p) return;
    p.users = p.users || [];
    if(!p.users.includes(userName)) p.users.push(userName);
    persist();
  }

  return {
    renderList, toggleActive, startNew, cancelNew, confirmNew, removeDepartment,
    openMergeModal, confirmMerge,
    openDeptPrograms, backToList, startNewProgram, cancelNewProgram, confirmNewProgram,
    setOrientation, toggleExam, setDays, toggleProgramActive, manageSessions, viewUsers,
    removeProgram, copyProgram, openMoveModal, confirmMove,
    openJD, closeJD, saveJD, openJDAssist, openJDUserView, closeJDUserView, openDefaultJD,
    editCurrentJD, acceptCurrentJD, renderJobDescView, renderJDLog,
    getAllDepts: ()=>depts, findUserProgram, assignUserToProgram,
  };
})();

