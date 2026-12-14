/* =====================================================================
   EVALUATIONS — the employee-facing "Evaluation" page, rendered live
   from whatever the admin configured in the Evaluation Builder. Reached
   from Certification's "Evaluation completed by manager" requirement.
   ===================================================================== */
window.Evaluations = (function(){
  let currentKey = 'default';
  let currentData = null;

  async function loadAssigned(){
    // Everyone gets the Default Evaluation in this demo unless a specific
    // department/program override is assigned — that assignment table
    // already exists in Settings > Evaluation & HR > Evaluations.
    currentKey = 'default';
    const saved = await Store.get('evaluation_default');
    currentData = saved || JSON.parse(JSON.stringify(EvalBuilder.SEED.default));
    if(document.getElementById('ev-body-mount')) render();
  }

  function renderFromData(key, data){
    currentKey = key;
    currentData = data;
    render();
  }

  function render(){
    const mount = document.getElementById('ev-body-mount');
    if(!mount || !currentData) return;

    const textQs = currentData.questions.filter(q=>q.type==='text');
    const sliderQs = currentData.questions.filter(q=>q.type==='slider');
    const sharedNote = q => q.mode==='both' ? ' <span style="font-weight:400; font-size:10px; color:var(--ink-400);">(shared with your manager)</span>' : '';

    const textHtml = textQs.map((q,i)=>`
      <div class="ev-card">
        <div class="ev-q-label"><span class="dot"></span>${q.text}${sharedNote(q)}</div>
        <textarea class="ev-textarea" id="ev-text-${i}" placeholder="Type your answer…"></textarea>
      </div>`).join('');

    const sliderHtml = sliderQs.map((q,i)=>{
      const graduated = q.scaleStyle !== 'free';
      return `<div class="ev-card">
        <div class="ev-q-label"><span class="dot"></span>${q.text}${sharedNote(q)}</div>
        ${graduated ? `<div class="ev-slider-nums">${[0,1,2,3,4,5,6,7,8,9,10].map(n=>`<span>${n}</span>`).join('')}</div>` : ''}
        <input type="range" min="0" max="10" value="5" class="ev-slider" id="ev-slider-${i}">
      </div>`;
    }).join('');

    mount.innerHTML = `
      <div class="ev-top">
        <div class="ev-profile">
          <div class="ev-avatar">MD</div>
          <b>Mark Dickinson</b>
          <span>Done Team</span>
          <span>Admin</span>
        </div>
        <div class="ev-meta">Start date: <b>01 Jan 2026</b><br>Last login: <b>${new Date().toISOString().slice(0,19).replace('T',' ')}</b></div>
        <div class="ev-scale-head">Slide the scale to show us how you feel</div>
      </div>
      <div class="ev-grid">
        <div class="ev-col-text">${textHtml || '<p style="color:var(--ink-400); font-size:12px;">No text questions on this evaluation.</p>'}</div>
        <div class="ev-col-slider">${sliderHtml || '<p style="color:var(--ink-400); font-size:12px;">No scale questions on this evaluation.</p>'}</div>
      </div>
      <div class="ev-foot">
        <button class="ev-send" onclick="Evaluations.submit()">SEND</button>
        <button class="ev-cancel" onclick="App.switchView('cert')">CANCEL</button>
      </div>
    `;
  }

  function submit(){
    const mount = document.getElementById('ev-body-mount');
    Store.set('evaluation_response_' + currentKey, { submittedDate: new Date().toISOString().slice(0,10) });
    const req = [...document.querySelectorAll('#view-cert .cert-req')].find(r=>r.textContent.includes('Evaluation completed'));
    if(req){ const chk = req.querySelector('.chk'); chk.classList.remove('skip'); chk.textContent = '✓'; }
    mount.innerHTML = `<div class="ev-sent-state"><div class="ic">✓</div><h2>Evaluation sent</h2><p>Thanks for taking the time — your manager will follow up if there's anything to discuss.</p></div>`;
    App.stub('Evaluation submitted');
  }

  loadAssigned();

  return { renderFromData, submit, loadAssigned };
})();

/* =====================================================================
   SESSIONS PAGE FACTORY — powers Orientation Sessions, Program Sessions,
   Advanced Program Sessions, and Accreditation Sessions. One shared
   implementation so all four stay in sync instead of drifting.
   cfg: { prefix, area, exportName, programOptions, defaultSessions }
   ===================================================================== */
function SessionsPageFactory(cfg){
  const ns = cfg.ns;
  let sessions = cfg.defaultSessions;
  let filter = 'all', selected = new Set();
  const pageSize = 25;
  let page = 1;
  let previousFilters;
  const createdIds = new Set(); // which rows in `sessions` were created by the user, vs. the hardcoded defaults — only these get persisted back

  // Full session content (description, video link, etc.) is kept
  // separately from the lightweight list row, keyed by this session's
  // real id — so it survives edits, refreshes, and re-opening the
  // Question Builder without ever going missing.
  function fullKey(id){ return 'session_full_' + ns + '_' + id; }
  function listKey(){ return 'sessions_extra_' + ns; }

  async function persistList(){
    const created = sessions.filter(s=>createdIds.has(s.id));
    await Store.set(listKey(), created);
  }

  async function loadPersistedSessions(){
    const saved = await Store.get(listKey());
    if(saved && saved.length){
      saved.forEach(s=>{
        if(!sessions.some(x=>x.id===s.id)){ sessions.unshift(s); createdIds.add(s.id); }
      });
      render();
    }
  }

  async function loadRealQuestionCounts(){
    for(const s of sessions){
      const saved = await Store.get('session_questions_' + ns + '_' + s.id);
      if(saved) s.questions = saved.length;
    }
    render();
  }

  function renderFilterPills(){
    const el = document.getElementById(cfg.prefix+'-status-filter');
    if(!el) return;
    const counts = { all:sessions.length, active:sessions.filter(s=>s.active).length, inactive:sessions.filter(s=>!s.active).length };
    el.innerHTML = ['all','active','inactive'].map(f=>
      `<div class="si-status-pill ${f===filter?'active':''}" onclick="${ns}.setFilter('${f}')">${f[0].toUpperCase()+f.slice(1)} (${counts[f]})</div>`
    ).join('');
  }
  function setFilter(f){ filter = f; render(); }

  function chip(on, label){
    return `<span class="si-chip ${on?'on':'off'}" title="${label}">${on?'✓':'–'}</span>`;
  }

  function fillProgramFilter(){
    const sel = document.getElementById(cfg.prefix+'-progfilter');
    if(!sel || sel.dataset.filled) return;
    const opts = (typeof cfg.programOptions === 'function') ? cfg.programOptions() : cfg.programOptions;
    sel.innerHTML = `<option value="">${cfg.progAllLabel}</option>` + opts.map(p=>`<option>${p}</option>`).join('');
    sel.dataset.filled = '1';
  }

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  function render(){
    const search = document.getElementById(cfg.prefix+'-search');
    const el = document.getElementById(cfg.prefix+'-rows');
    if(!search || !el) return;
    renderFilterPills();
    fillProgramFilter();
    const q = search.value.toLowerCase();
    const progSel = document.getElementById(cfg.prefix+'-progfilter');
    const prog = progSel ? progSel.value : '';
    const filters = JSON.stringify([filter, prog, q]);
    if(filters !== previousFilters){
      page = 1;
      selected.clear();
      previousFilters = filters;
    }
    const visible = sessions.filter(s=>{
      if(filter==='active' && !s.active) return false;
      if(filter==='inactive' && s.active) return false;
      if(prog && s.program !== prog) return false;
      if(q && !(s.name.toLowerCase().includes(q) || (s.ref||'').toLowerCase().includes(q))) return false;
      return true;
    });
    const pageCount = Math.max(1, Math.ceil(visible.length / pageSize));
    page = Math.min(page, pageCount);
    const start = (page - 1) * pageSize;
    const end = Math.min(start + pageSize, visible.length);
    el.innerHTML = visible.slice(start, end).map(s=>`
      <div class="si-row">
        <div>${s.locked ? '🔒' : `<input type="checkbox" ${selected.has(s.id)?'checked':''} onclick="${ns}.toggleSel('${s.id}')">`}</div>
        <div class="si-ref">${esc(s.ref) || '—'}</div>
        <div><div class="si-name" onclick="OrientSessions.openForEdit('${s.id}', '${ns}')">${esc(s.name)}</div><div class="si-meta">ID ${s.id}${s.program?' · '+esc(s.program):''}</div></div>
        <div class="si-chips">${chip(s.video,'Video')}${chip(s.attach,'Attachment')}${chip(s.slides,'Slideshow')}</div>
        <div>${s.views}</div>
        <div>${s.type==='live' ? '—' : `<span class="si-mq-link" onclick="${ns}.manageQuestions('${s.id}')">✎ ${s.questions}</span>`}</div>
        <div>${s.type==='live' ? `<span class="si-mq-link" onclick="${ns}.liveVerification('${s.id}')">🎥 Set up</span>` : '—'}</div>
        <div>${s.time}</div>
        <div><span class="si-status-badge ${s.active?'active':'inactive'}">${s.active?'Active':'Inactive'}</span></div>
      </div>`).join('') || '<div style="padding:30px; text-align:center; color:var(--ink-400); font-size:12.5px;">No sessions match.</div>';
    const selEl = document.getElementById(cfg.prefix+'-sel-count');
    if(selEl) selEl.textContent = selected.size + ' selected';
    const pager = document.getElementById(cfg.prefix+'-pagination');
    if(!pager) return;
    pager.hidden = !visible.length;
    pager.innerHTML = visible.length ? `
      <span>Showing ${start + 1}–${end} of ${visible.length} sessions</span>
      ${pageCount > 1 ? `<div class="si-pagination-controls">
        <button type="button" class="si-bulk-btn" data-page="-1" ${page === 1 ? 'disabled' : ''}>Previous</button>
        <span>Page ${page} of ${pageCount}</span>
        <button type="button" class="si-bulk-btn" data-page="1" ${page === pageCount ? 'disabled' : ''}>Next</button>
      </div>` : ''}` : '';
    pager.querySelectorAll('[data-page]').forEach(button=>{
      button.onclick = ()=>{
        page += Number(button.dataset.page);
        selected.clear();
        render();
        (pager.querySelector(`[data-page="${button.dataset.page}"]:enabled`) ||
          pager.querySelector('[data-page]:enabled'))?.focus();
      };
    });
  }

  function toggleSel(id){
    if(selected.has(id)) selected.delete(id); else selected.add(id);
    render();
  }

  async function manageQuestions(id){
    const s = sessions.find(x=>x.id===id);
    if(!s) return;
    const full = await Store.get(fullKey(id));
    Settings.switchSub('questionbuilder');
    QuestionBuilder.open(s.name, full ? full.desc : '', null, ns, id, full ? full.videoLink : '');
  }

  function liveVerification(id){
    const s = sessions.find(x=>x.id===id);
    if(!s) return;
    App.switchView('verification');
    App.stub('Live Verification — "' + s.name + '" ready for manager sign-off in the Verification queue');
  }

  function deactivateSelected(){
    if(!selected.size){ App.stub('Select at least one session first'); return; }
    sessions.forEach(s=>{ if(selected.has(s.id) && !s.locked) s.active = false; });
    App.stub(selected.size + ' session(s) deactivated');
    selected.clear();
    render();
    persistList();
  }
  function deleteSelected(){
    if(!selected.size){ App.stub('Select at least one session first'); return; }
    const toDelete = sessions.filter(s=>selected.has(s.id) && !s.locked);
    sessions = sessions.filter(s=>!selected.has(s.id) || s.locked);
    toDelete.forEach(s=> DeleteLog.softDelete(cfg.area, s.name, s.questions+' question(s)', ()=>{ sessions.unshift(s); render(); persistList(); }));
    App.stub(toDelete.length + ' session(s) moved to the Log');
    selected.clear();
    render();
    persistList();
  }

  // Called with the FULL session object (title, desc, videoLink, etc.)
  // — stores the complete content under its own key so it's never lost,
  // and a lightweight row for the fast-scrolling list. Returns the new
  // session's id so the caller can hand it straight to Question Builder.
  function addCreatedSession(session){
    const id = String(Math.floor(1000 + Math.random()*9000));
    const row = { id, ref:session.reference||'', name:session.title, program:session.program||'', type:session.type||'quiz', video:!!session.videoLink, attach:false, slides:false, views:0, questions:0, time:'00:0'+(session.duration||'5'), active:true };
    sessions.unshift(row);
    createdIds.add(id);
    render();
    Store.set(fullKey(id), session);
    persistList();
    return id;
  }

  // Full content for an existing session — used when re-opening the
  // edit form, so the description is always the real saved text, never
  // whatever the lightweight row happened to carry.
  async function getFullSession(id){
    return await Store.get(fullKey(id));
  }

  // Called after an edit, to keep the persisted full copy in sync.
  function updateFullSession(id, session){
    Store.set(fullKey(id), session);
  }

  function exportExcel(){
    if(!sessions.length){ App.stub('Nothing to export'); return; }
    const headers = ['Ref','Session ID','Name','Program','Video','Attachment','Slideshow','Views','Type','Questions','Time','Status'];
    const rows = sessions.map(s=>[s.ref||'', s.id, s.name, s.program||'', s.video?'Yes':'No', s.attach?'Yes':'No', s.slides?'Yes':'No', s.views, s.type==='live'?'Live Verification':'Quiz', s.questions, s.time, s.active?'Active':'Inactive']);
    let html = '<table><tr>'+headers.map(h=>'<th>'+h+'</th>').join('')+'</tr>' +
      rows.map(r=>'<tr>'+r.map(c=>'<td>'+esc(c)+'</td>').join('')+'</tr>').join('') + '</table>';
    const blob = new Blob(['\ufeff'+html], { type:'application/vnd.ms-excel' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = cfg.exportName + '.xls';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(()=>URL.revokeObjectURL(url), 2000);
    App.stub('Downloaded ' + cfg.exportName + '.xls');
  }

  loadRealQuestionCounts();
  loadPersistedSessions();

  return { setFilter, toggleSel, manageQuestions, liveVerification, deactivateSelected, deleteSelected, addCreatedSession, getFullSession, updateFullSession, render, loadRealQuestionCounts, exportExcel, allSessions:()=>sessions };
}

