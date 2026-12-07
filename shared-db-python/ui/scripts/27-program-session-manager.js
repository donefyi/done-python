/* =====================================================================
   PROGRAM SESSION MANAGER — the Drive-like "assign sessions to a
   program" screen. Sessions are stored as {type:'session', id}, so the
   name/content is always looked up live from the pool (SessionsInventory,
   AdvSessions, etc) — edit a session once, every program using it shows
   the update. Section headers are unlimited, freely reorderable, and
   everything (headers + sessions) can be dragged to reorder or removed.
   ===================================================================== */
window.ProgramSessionManager = (function(){
  let poolNs = '', programLabel = '', storeKey = '', entries = [], selected = new Set(), seq = 0;
  let originCat = 'upload', originSub = 'orientprograms', onBackFn = null, onSaveFn = null;

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
  function pool(){ return (window[poolNs] && window[poolNs].allSessions) ? window[poolNs].allSessions() : []; }
  function persist(){ Store.set(storeKey, entries); }
  function sessionNameById(id){ const s = pool().find(x=>x.id===id); return s ? s.name : '(session removed from library)'; }

  async function open(label, ns, catKey, subKey, opts){
    opts = opts || {};
    programLabel = label;
    poolNs = ns;
    originCat = catKey; originSub = subKey;
    onBackFn = opts.onBack || null;
    onSaveFn = opts.onSave || null;
    storeKey = 'program_sessions::' + ns + '::' + (opts.storageKey || label);
    selected.clear();
    const saved = await Store.get(storeKey);
    entries = saved || [];
    seq = entries.length;
    document.getElementById('psm-program-label').textContent = label;
    document.getElementById('psm-title').textContent = 'Sessions in this program';
    Settings.switchSub('programsessionmanager');
    render();
  }

  function back(){
    if(onBackFn){ onBackFn(); return; }
    const catEl = document.querySelector('#view-settings .cat-item[data-cat="'+originCat+'"]');
    if(catEl) Settings.selectCategory(catEl, originCat);
    if(originSub) Settings.switchSub(originSub);
  }

  function render(){
    renderMaster();
    renderEntries();
  }

  function renderMaster(){
    const el = document.getElementById('psm-master-rows');
    if(!el) return;
    const q = (document.getElementById('psm-master-search').value || '').toLowerCase();
    const list = pool().filter(s=> !q || s.name.toLowerCase().includes(q) || String(s.id).includes(q));
    el.innerHTML = list.map(s=>`
      <div class="psm-master-row" draggable="true" ondragstart="ProgramSessionManager.dragStart(event,'${s.id}')">
        <span class="psm-drag">⠿</span>
        <span class="psm-master-name" onclick="OrientSessions.openForEdit('${s.id}', '${poolNs}')" style="cursor:pointer;" title="Edit this session">ID - ${esc(s.id)} | ${esc(s.name)}</span>
        <button class="psm-add-btn" onclick="ProgramSessionManager.addSession('${s.id}')" title="Add to program">+</button>
      </div>`).join('') || '<div class="psm-empty">No sessions match.</div>';
  }

  function renderEntries(){
    const el = document.getElementById('psm-entries');
    if(!el) return;
    el.innerHTML = entries.map((e,i)=>{
      if(e.type === 'header'){
        return `<div class="psm-header-row" draggable="true" ondragstart="ProgramSessionManager.dragStartEntry(event,${i})" ondragover="event.preventDefault(); event.stopPropagation();" ondrop="ProgramSessionManager.dropOnEntry(event,${i})">
          <span class="psm-drag">⠿</span><b onclick="ProgramSessionManager.editHeader(${i})" style="cursor:text;" title="Click to rename">${esc(e.title)}</b>
          <span class="psm-remove" onclick="ProgramSessionManager.removeEntry(${i})" title="Remove section">✕</span>
        </div>`;
      }
      return `<div class="psm-session-row" draggable="true" ondragstart="ProgramSessionManager.dragStartEntry(event,${i})" ondragover="event.preventDefault(); event.stopPropagation();" ondrop="ProgramSessionManager.dropOnEntry(event,${i})">
        <span class="psm-drag">⠿</span>
        <input type="checkbox" ${selected.has(e._id)?'checked':''} onclick="ProgramSessionManager.toggleSel('${e._id}')">
        <span class="psm-session-name" onclick="OrientSessions.openForEdit('${e.id}', '${poolNs}')" style="cursor:pointer;" title="Edit this session">ID - ${esc(e.id)} | ${esc(sessionNameById(e.id))}</span>
        <span class="psm-remove" onclick="ProgramSessionManager.removeEntry(${i})" title="Remove from program">✕</span>
      </div>`;
    }).join('') || '<div class="psm-empty">Drag sessions here, or click + on the left.</div>';

    document.getElementById('psm-count').textContent = entries.filter(e=>e.type==='session').length;
    document.getElementById('psm-sel-count').textContent = selected.size + ' selected';
    renderAssignedUsers();
  }

  // ---------- drag and drop ----------
  function dragStart(e, sessionId){ e.dataTransfer.setData('text/psm-session-id', sessionId); }
  function dragStartEntry(e, index){ e.dataTransfer.setData('text/psm-entry-index', String(index)); }

  function dropOnEntry(e, targetIndex){
    e.preventDefault(); e.stopPropagation();
    const sid = e.dataTransfer.getData('text/psm-session-id');
    const eidx = e.dataTransfer.getData('text/psm-entry-index');
    if(sid){ insertSession(sid, targetIndex); return; }
    if(eidx !== ''){
      const from = parseInt(eidx, 10);
      if(from === targetIndex) return;
      const [item] = entries.splice(from, 1);
      const to = from < targetIndex ? targetIndex - 1 : targetIndex;
      entries.splice(to, 0, item);
      renderEntries();
    }
  }
  function dropOnContainer(e){
    e.preventDefault();
    const sid = e.dataTransfer.getData('text/psm-session-id');
    if(sid) insertSession(sid, entries.length);
  }
  function insertSession(sessionId, index){
    seq++;
    entries.splice(index, 0, { type:'session', id:sessionId, _id:'e'+seq });
    renderEntries();
  }
  function addSession(sessionId){ insertSession(sessionId, entries.length); }

  // ---------- section headers (Drive-style inline create, not a browser prompt) ----------
  function startNewHeader(){
    if(document.getElementById('psm-new-header-input')) return;
    const wrap = document.createElement('div');
    wrap.className = 'psm-header-row';
    wrap.innerHTML = `<span class="psm-drag">⠿</span><input type="text" id="psm-new-header-input" placeholder="Section title">`;
    document.getElementById('psm-entries').prepend(wrap);
    const input = wrap.querySelector('input');
    input.focus();
    let settled = false;
    input.addEventListener('keydown', ev=>{
      if(ev.key === 'Enter'){ settled = true; confirmHeader(input.value); }
      if(ev.key === 'Escape'){ settled = true; renderEntries(); }
    });
    input.addEventListener('blur', ()=>{ if(!settled){ settled = true; confirmHeader(input.value); } });
  }
  function confirmHeader(title){
    title = (title||'').trim();
    if(title){ seq++; entries.unshift({ type:'header', title, _id:'h'+seq }); }
    renderEntries();
  }

  function editHeader(i){
    const e = entries[i];
    if(!e || e.type !== 'header') return;
    let target = null;
    document.querySelectorAll('#psm-entries > div').forEach((row, idx)=>{ if(idx === i) target = row; });
    if(!target) return;
    target.innerHTML = `<span class="psm-drag">⠿</span><input type="text" id="psm-edit-header-input" value="${esc(e.title)}">`;
    const input = target.querySelector('input');
    input.focus();
    input.select();
    let settled = false;
    const commit = ()=>{
      if(settled) return;
      settled = true;
      const val = input.value.trim();
      if(val) e.title = val;
      persist();
      renderEntries();
    };
    input.addEventListener('keydown', ev=>{
      if(ev.key === 'Enter') commit();
      if(ev.key === 'Escape'){ settled = true; renderEntries(); }
    });
    input.addEventListener('blur', commit);
  }

  // ---------- remove / bulk remove ----------
  function removeEntry(i){
    const e = entries[i];
    entries.splice(i, 1);
    renderEntries();
    persist();
    const label = e.type === 'header' ? e.title : sessionNameById(e.id);
    const area = e.type === 'header' ? 'Program section header' : 'Program session assignment';
    DeleteLog.softDelete(area, label, programLabel, ()=>{ entries.splice(i, 0, e); renderEntries(); persist(); });
  }
  function toggleSel(id){ if(selected.has(id)) selected.delete(id); else selected.add(id); renderEntries(); }
  function selectAll(){
    const ids = entries.filter(e=>e.type==='session').map(e=>e._id);
    const allOn = ids.length && ids.every(id=>selected.has(id));
    if(allOn) ids.forEach(id=>selected.delete(id));
    else ids.forEach(id=>selected.add(id));
    renderEntries();
  }
  function removeSelected(){
    if(!selected.size){ App.stub('Select at least one session first'); return; }
    const removed = entries.filter(e=>e.type==='session' && selected.has(e._id));
    entries = entries.filter(e=>!(e.type==='session' && selected.has(e._id)));
    removed.forEach(e=> DeleteLog.softDelete('Program session assignment', sessionNameById(e.id), programLabel, ()=>{ entries.push(e); renderEntries(); persist(); }));
    selected.clear();
    persist();
    renderEntries();
    App.stub(removed.length + ' session(s) removed from ' + programLabel);
  }

  // ---------- save / sync counts back to the program list ----------
  function save(){
    persist();
    const count = entries.filter(e=>e.type==='session').length;
    if(poolNs === 'SessionsInventory' && window.OrientPrograms) OrientPrograms.setSessionCount(programLabel, count);
    if(poolNs === 'AdvSessions' && window.AdvPrograms) AdvPrograms.setSessionCount(programLabel, count);
    if(onSaveFn) onSaveFn(count);
    const note = document.getElementById('psm-save-note');
    if(note){ note.textContent = '  ✓ Saved'; setTimeout(()=>{ if(note) note.textContent = ''; }, 3000); }
  }

  // ---------- assigned users (live off the real Users table) ----------
  function renderAssignedUsers(){
    const el = document.getElementById('psm-users-count');
    if(!el) return;
    const rows = document.querySelectorAll('#usertab-admin tbody tr, #usertab-active-body tr');
    let count = 0;
    rows.forEach(r=>{
      const link = r.querySelector('.hist-link');
      if(link && link.textContent.trim() === programLabel) count++;
    });
    el.textContent = count;
  }
  function viewAssignedUsers(){
    const catEl = document.querySelector('#view-settings .cat-item[data-cat="general"]');
    if(catEl) Settings.selectCategory(catEl, 'general');
    Settings.switchSub('userslist');
  }

  return { open, back, render, dragStart, dragStartEntry, dropOnEntry, dropOnContainer, addSession, startNewHeader, editHeader, removeEntry, toggleSel, selectAll, removeSelected, save, viewAssignedUsers };
})();

/* =====================================================================
   ALL PROGRAMS — Settings / Upload Central / Departments & Programs.
   Pulls every program from every program type (Orientation, Advanced,
   Accreditation, Onboarding, and the per-department session pool) into
   one list. Clicking one opens the same Program Session Manager used
   from Orientation/Advanced Programs — one editor, every program type.
   ===================================================================== */
