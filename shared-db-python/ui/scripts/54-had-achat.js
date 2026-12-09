window.HadAChat = (function(){
  const endpoint = document.getElementById('done-logout')?.dataset.hadachatUrl;
  if (endpoint) return {
    openNewModal: () => location.assign(endpoint + '?compose=1'),
    openDetailPopup: () => location.assign(endpoint),
    getChats: () => [],
  };
  const DIRECTORY = [
    { name:'Sally Rowe',      location:'Dubai',  department:'Front of House' },
    { name:'Peter Cowan',     location:'Dubai',  department:'Front of House' },
    { name:'Harry Lime',      location:'Global', department:'Front of House' },
    { name:'Michale Powers',  location:'Global', department:'Back of House' },
    { name:'Nigel Glover',    location:'Global', department:'Back of House' },
    { name:'Herman Hodge',    location:'London', department:'Administration' },
    { name:'Fred Flintstone', location:'Global', department:'Administration' },
    { name:'Peter Row',       location:'Global', department:'Front Desk' },
    { name:'Gary Howe',       location:'Global', department:'Front Desk' },
  ];

  function todayDate(){
    const d = new Date();
    d.setHours(0,0,0,0);
    return d;
  }
  function todayIso(){
    const d = todayDate();
    return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
  }
  function addDaysIso(days, from){
    const d = from ? new Date(from+'T00:00:00') : todayDate();
    d.setDate(d.getDate() + days);
    return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
  }
  function initials(name){ return name.split(' ').map(w=>w[0]).join('').slice(0,2).toUpperCase(); }
  function fmtDate(v){
    const d = new Date(v+'T00:00:00');
    return d.toLocaleDateString('en-US', {month:'short', day:'numeric'});
  }

  const statusMeta = {
    overdue:{ dot:'overdue', banner:'overdue', icon:'⚑', title:'Overdue — flagged automatically', sub:'You missed the check-in date. A daily reminder will keep coming until you respond.' },
    due:{ dot:'due', banner:'due', icon:'⏰', title:'Check-in is due today', sub:'Mark this Verified, or say it needs more time.' },
    open:{ dot:'open', banner:'open', icon:'🗓', title:'On track', sub:"We'll remind you when it's time to check back in." },
    verified:{ dot:'done', banner:'verified', icon:'✓', title:'Verified — closed', sub:'This is done. Nothing more needed.' },
    hr:{ dot:'done', banner:'hr', icon:'🏢', title:'Referred to HR', sub:"A second check-in didn't go well, so this has moved to HR." },
    nofollowup:{ dot:'done', banner:'done', icon:'✓', title:'Complete — no follow-up needed', sub:'Nothing more to do here.' },
  };

  // status is computed live from the due date wherever it isn't a terminal
  // state (verified/hr) — this is what keeps "today" always actually today.
  function effStatus(c){
    if(!c.followUp.enabled) return 'nofollowup';
    if(c.status === 'verified' || c.status === 'hr') return c.status;
    const today = todayIso();
    if(c.followUp.dueDate < today) return 'overdue';
    if(c.followUp.dueDate === today) return 'due';
    return 'open';
  }

  function seedChats(){
    return [
      { id:'sally',   name:'Sally Rowe',      giver:'Mark Dickinson', issueDate:addDaysIso(-10), topic:'Punctuality & morning huddle attendance',
        followUp:{ enabled:true, dueDate:addDaysIso(-3) }, status:'open', extendCount:0, seen:false,
        notes:[
          { type:'system', date:fmtDate(addDaysIso(-2)), text:'This was flagged automatically — the check-in date passed with no response.' },
          { type:'system', date:fmtDate(addDaysIso(-10)), text:'Had a Chat logged. Sally was notified. Check-in set for '+fmtDate(addDaysIso(-3))+'.' },
        ]},
      { id:'peter-c', name:'Peter Cowan',     giver:'Mark Dickinson', issueDate:addDaysIso(-7), topic:'Upsell script — practice & confidence',
        followUp:{ enabled:true, dueDate:todayIso() }, status:'open', extendCount:0, seen:true,
        notes:[
          { type:'system', date:fmtDate(addDaysIso(-7)), text:'Had a Chat logged. Peter was notified. Check-in set for '+fmtDate(todayIso())+'.' },
        ]},
      { id:'harry',   name:'Harry Lime',      giver:'Mark Dickinson', issueDate:addDaysIso(-2), topic:'Product knowledge refresh',
        followUp:{ enabled:true, dueDate:addDaysIso(5) }, status:'open', extendCount:0, seen:true,
        notes:[
          { type:'system', date:fmtDate(addDaysIso(-2)), text:'Had a Chat logged. Harry was notified. Check-in set for '+fmtDate(addDaysIso(5))+'.' },
        ]},
      { id:'michale', name:'Michale Powers',  giver:'Mark Dickinson', issueDate:addDaysIso(-20), topic:'Register accuracy — cash handling',
        followUp:{ enabled:true, dueDate:addDaysIso(9) }, status:'open', extendCount:1, seen:true,
        notes:[
          { type:'system', date:fmtDate(addDaysIso(-8)), text:'Marked Not Yet Effective — check-in moved to '+fmtDate(addDaysIso(9))+'.' },
          { type:'note',   date:fmtDate(addDaysIso(-8)), text:'Michale is trying, still making small errors on refunds. Giving it more time.' },
          { type:'system', date:fmtDate(addDaysIso(-20)), text:'Had a Chat logged. Michale was notified. Check-in set for '+fmtDate(addDaysIso(-13))+'.' },
        ]},
      { id:'fred',    name:'Fred Flintstone', giver:'Mark Dickinson', issueDate:addDaysIso(-35), topic:'Guest greeting standard',
        followUp:{ enabled:true, dueDate:addDaysIso(-28) }, status:'verified', extendCount:0, seen:true,
        notes:[
          { type:'system', date:fmtDate(addDaysIso(-28)), text:'Marked Verified — this Had a Chat is closed.' },
          { type:'system', date:fmtDate(addDaysIso(-35)), text:'Had a Chat logged. Fred was notified. Check-in set for '+fmtDate(addDaysIso(-28))+'.' },
        ]},
      { id:'gary',    name:'Gary Howe',       giver:'Mark Dickinson', issueDate:addDaysIso(-45), topic:'Repeated tardiness — final coaching step',
        followUp:{ enabled:true, dueDate:addDaysIso(-38) }, status:'hr', extendCount:1, seen:true,
        notes:[
          { type:'system', date:fmtDate(addDaysIso(-38)), text:'Marked Not Yet Effective a second time — referred to HR.' },
          { type:'note',   date:fmtDate(addDaysIso(-42)), text:'Gary was late twice more this week despite the extended deadline.' },
          { type:'system', date:fmtDate(addDaysIso(-45)), text:'Had a Chat logged. Gary was notified. Check-in set for '+fmtDate(addDaysIso(-42))+'.' },
        ]},
    ];
  }

  let chats = [];
  let activeId = null;
  let filter = 'all';
  let ready = false;

  async function persist(){ await Store.set('hadachat_records', chats); }

  async function init(){
    const saved = await Store.get('hadachat_records');
    chats = (saved && saved.length) ? saved : seedChats();
    if(!saved) await persist();
    ready = true;
    renderAll();
  }

  function renderNeedYouCount(){
    const n = chats.filter(c => { const s = effStatus(c); return s==='due' || s==='overdue'; }).length;
    const label = document.getElementById('hcv-need-you-count');
    if(label) label.textContent = n + (n===1 ? ' needs you today' : ' need you today');
    const badge = document.getElementById('hadachat-badge');
    if(badge){
      if(n>0){ badge.textContent = n>9?'9+':n; badge.classList.add('show'); }
      else{ badge.classList.remove('show'); }
    }
  }

  function renderList(){
    const el = document.getElementById('hcv-chat-list');
    if(!el) return;
    const visible = chats.filter(c => filter==='all' || (()=>{ const s=effStatus(c); return s==='due'||s==='overdue'; })());
    el.innerHTML = visible.map(c=>{
      const es = effStatus(c);
      return `<div class="hcv-chat-item ${c.id===activeId?'active':''}" onclick="HadAChat.selectChat('${c.id}')">
        <div class="hcv-ci-dot ${statusMeta[es].dot}"></div>
        <div class="hcv-ci-body"><div class="hcv-ci-name">${c.name}</div><div class="hcv-ci-meta">${statusMeta[es].title}</div></div>
      </div>`;
    }).join('') || '<div class="hcv-note-empty" style="padding:14px;">Nothing here.</div>';
  }

  // The main panel is a chronological activity feed across every chat's
  // notes — clicking any entry opens that chat's full detail popup. This
  // is the "click a message, get the full picture" flow.
  function renderActivityFeed(){
    const box = document.getElementById('hcv-main-detail');
    if(!box) return;
    const entries = [];
    chats.forEach(c=>{
      (c.notes||[]).forEach(n=> entries.push({ chatId:c.id, name:c.name, status:effStatus(c), note:n }));
    });
    if(!entries.length){
      box.innerHTML = `<div class="hcv-empty-state">
        <div class="hcv-empty-icon">👍</div>
        <h2>Nothing logged yet</h2>
        <p>Log a Had a Chat and everything that happens with it — notes, check-ins, updates — will show up here.</p>
      </div>`;
      return;
    }
    const chipClass = { overdue:'overdue', due:'due', open:'open', verified:'done', hr:'done', nofollowup:'done' };
    const rows = entries.map(e=>{
      const sm = statusMeta[e.status];
      return `<div class="hcv-activity-row" onclick="HadAChat.selectChat('${e.chatId}')">
        <div class="hcv-activity-avatar">${initials(e.name)}</div>
        <div class="hcv-activity-body">
          <div class="hcv-activity-top"><b>${e.name}</b><span>${e.note.date}</span></div>
          <p class="hcv-activity-text">${e.note.text}</p>
          <div class="hcv-activity-tags">
            <span class="hcv-activity-status-chip ${chipClass[e.status]}">${sm.title}</span>
            <span class="hcv-activity-note-type">${e.note.type}</span>
          </div>
        </div>
      </div>`;
    }).join('');
    box.innerHTML = `<div class="hcv-main-head"><h1>Activity</h1><p>Every note and update across all your Had a Chats, most recent first. Click any of them to open the full record.</p></div>${rows}`;
  }

  function renderDetail(){
    const box = document.getElementById('hcv-detail-content');
    if(!box || !activeId) return;
    const c = chats.find(x=>x.id===activeId);
    if(!c){ closeDetailPopup(); return; }
    const es = effStatus(c);
    const sm = statusMeta[es];
    // Action is available any time the chat is still open in some form —
    // not gated to only when it's due/overdue — so the whole thing stays
    // one contiguous flow: open a record, review it, act on it, right there.
    const canAct = es === 'open' || es === 'due' || es === 'overdue';

    let actionBlock = '';
    if(canAct){
      const earlyNote = es === 'open' ? `<p class="hcv-early-note">Not due yet — but you can check in early any time.</p>` : '';
      actionBlock = `<div class="card">
        <div class="hcv-sect-title" style="margin-bottom:12px;">Is it working?</div>
        ${earlyNote}
        <div class="hcv-action-stack">
          <button class="hcv-btn-verify" onclick="HadAChat.verify()">✓ Yes — Verified</button>
          <button class="hcv-btn-noteffective" onclick="HadAChat.notEffective()">Not yet — needs more time</button>
        </div>
        <div id="hcv-extend-area"></div>
      </div>`;
    } else if(es === 'hr'){
      actionBlock = `<div class="hcv-hr-note">HR has this from here — no further action needed from you.</div>`;
    }

    box.innerHTML = `
      <div class="hcv-dh-row">
        <div class="hcv-dh-avatar">${initials(c.name)}</div>
        <div class="hcv-dh-text">
          <h2 class="hcv-dh-name">${c.name}</h2>
          <div class="hcv-dh-meta">${c.topic} · logged ${fmtDate(c.issueDate)} by <b>${c.giver}</b></div>
          <div class="hcv-seen-line"><span class="hcv-seen-dot ${c.seen?'yes':'no'}"></span>${c.seen ? c.name+' has seen this' : 'Not seen yet'}</div>
        </div>
      </div>

      <div class="hcv-status-banner ${sm.banner}">
        <span class="si">${sm.icon}</span>
        <div class="txt"><b>${sm.title}</b><span>${sm.sub}</span></div>
      </div>

      <div class="card">
        <div class="hcv-fu-row">
          <div class="hcv-fu-info"><b>Needs a follow-up?</b><span>Turn off if this didn't need one</span></div>
          <button class="hcv-toggle ${c.followUp.enabled?'':'off'}" onclick="HadAChat.toggleFollowUp()"></button>
        </div>
        ${c.followUp.enabled ? `<div class="hcv-fu-note">Check in by <b>${fmtDate(c.followUp.dueDate)}</b>. We'll remind you that day, then every day until you respond.</div>` : ''}
      </div>

      ${actionBlock}

      <div class="card">
        <div class="hcv-sect-title" style="margin-bottom:12px;">Notes</div>
        <div class="hcv-note-input-row">
          <input type="text" id="hcv-note-input" placeholder="Add a quick note or another conversation...">
          <button onclick="HadAChat.addNote()">Add</button>
        </div>
        <div class="hcv-note-list" id="hcv-note-list"></div>
      </div>`;

    renderNotes(c);
    const noteInput = document.getElementById('hcv-note-input');
    if(noteInput) noteInput.addEventListener('keydown', e=>{ if(e.key==='Enter') addNote(); });
  }

  function renderNotes(c){
    const el = document.getElementById('hcv-note-list');
    if(!el) return;
    if(!c.notes || !c.notes.length){ el.innerHTML = '<div class="hcv-note-empty">Nothing logged yet.</div>'; return; }
    el.innerHTML = c.notes.map(n=>`<div class="hcv-note-row"><div class="hcv-note-dot ${n.type}"></div><div class="hcv-note-body"><p>${n.text}</p><span>${n.date}</span></div></div>`).join('');
  }

  function renderAll(){
    if(!ready) return;
    renderNeedYouCount();
    renderList();
    renderActivityFeed();
    if(document.getElementById('hcv-detail-scrim').classList.contains('show')) renderDetail();
  }

  function openDetailPopup(id){
    activeId = id;
    document.getElementById('hcv-detail-scrim').classList.add('show');
    renderDetail();
    renderList(); // keep the left list's active-highlight in sync
  }
  function closeDetailPopup(){
    document.getElementById('hcv-detail-scrim').classList.remove('show');
    activeId = null;
    renderList();
  }
  document.getElementById('hcv-detail-scrim').addEventListener('click', e=>{
    if(e.target.id === 'hcv-detail-scrim') closeDetailPopup();
  });

  function selectChat(id){ openDetailPopup(id); }
  function setFilter(el, name){
    document.querySelectorAll('#view-hadachat .hcv-lf-pill').forEach(p=>p.classList.remove('active'));
    el.classList.add('active');
    filter = name;
    renderList();
  }

  function toggleFollowUp(){
    const c = chats.find(x=>x.id===activeId);
    if(!c) return;
    c.followUp.enabled = !c.followUp.enabled;
    c.notes.unshift({ type:'system', date:'Just now', text: c.followUp.enabled ? 'Follow-up turned back on.' : 'Follow-up turned off — marked complete, no more reminders.' });
    renderAll();
    persist();
  }

  function verify(){
    const c = chats.find(x=>x.id===activeId);
    if(!c) return;
    c.status = 'verified';
    c.notes.unshift({ type:'system', date:'Just now', text:'Marked Verified — this Had a Chat is closed.' });
    renderAll();
    persist();
  }

  function notEffective(){
    const c = chats.find(x=>x.id===activeId);
    if(!c) return;
    if(c.extendCount >= 1){
      c.status = 'hr';
      c.notes.unshift({ type:'system', date:'Just now', text:'Marked Not Yet Effective a second time — referred to HR.' });
      renderAll();
      persist();
      return;
    }
    const area = document.getElementById('hcv-extend-area');
    const min = addDaysIso(15), max = addDaysIso(30), def = addDaysIso(15);
    area.innerHTML = `<div class="hcv-extend-box">
      <b>No problem — pick a new check-in date</b>
      <div class="hcv-extend-row">
        <input type="date" id="hcv-extend-date" min="${min}" max="${max}" value="${def}">
        <button onclick="HadAChat.confirmExtend()">Confirm</button>
      </div>
      <div class="hcv-extend-note">We've picked 15 days out — adjust if you want, up to 30. Only dates in that window are available, exactly like the platform's other follow-up scheduling.</div>
    </div>`;
  }

  function confirmExtend(){
    const c = chats.find(x=>x.id===activeId);
    const val = document.getElementById('hcv-extend-date').value;
    if(!c || !val) return;
    c.followUp.dueDate = val;
    c.extendCount += 1;
    c.status = 'open';
    c.seen = false;
    c.notes.unshift({ type:'system', date:'Just now', text:`Marked Not Yet Effective — new check-in set for ${fmtDate(val)}.` });
    renderAll();
    persist();
  }

  function addNote(){
    const c = chats.find(x=>x.id===activeId);
    const input = document.getElementById('hcv-note-input');
    if(!c || !input) return;
    const val = input.value.trim();
    if(!val) return;
    c.notes.unshift({ type:'note', date:'Just now', text: val });
    input.value = '';
    renderNotes(c);
    renderList();
    persist();
  }

  // ---- Log a new chat modal ----
  let nfFollowUpEnabled = true;

  function resetNewModal(){
    const locSel = document.getElementById('hcv-nf-loc');
    const deptSel = document.getElementById('hcv-nf-dept');
    const userSel = document.getElementById('hcv-nf-user');
    locSel.innerHTML = '<option value="">Select location</option>' + [...new Set(DIRECTORY.map(d=>d.location))].map(l=>`<option value="${l}">${l}</option>`).join('');
    deptSel.innerHTML = '<option value="">Select location first</option>'; deptSel.disabled = true;
    userSel.innerHTML = '<option value="">Select department first</option>'; userSel.disabled = true;
    document.getElementById('hcv-nf-topic').value = '';
    nfFollowUpEnabled = true;
    document.getElementById('hcv-nf-switch').classList.remove('off');
    document.getElementById('hcv-nf-error').classList.remove('show');
    const dateWrap = document.getElementById('hcv-nf-date-wrap');
    const dateInput = document.getElementById('hcv-nf-date');
    dateWrap.classList.add('open');
    dateInput.min = addDaysIso(1);
    dateInput.max = addDaysIso(30);
    dateInput.value = addDaysIso(7);
  }

  function openNewModal(){
    resetNewModal();
    document.getElementById('hcv-new-scrim').classList.add('show');
  }
  function closeNewModal(){
    document.getElementById('hcv-new-scrim').classList.remove('show');
  }

  function onNewLocationChange(){
    const locSel = document.getElementById('hcv-nf-loc');
    const deptSel = document.getElementById('hcv-nf-dept');
    const userSel = document.getElementById('hcv-nf-user');
    if(!locSel.value){
      deptSel.disabled = true; deptSel.innerHTML = '<option value="">Select location first</option>';
      userSel.disabled = true; userSel.innerHTML = '<option value="">Select department first</option>';
      return;
    }
    const depts = [...new Set(DIRECTORY.filter(d=>d.location===locSel.value).map(d=>d.department))];
    deptSel.disabled = false;
    deptSel.innerHTML = '<option value="">Select department</option>' + depts.map(d=>`<option value="${d}">${d}</option>`).join('');
    userSel.disabled = true; userSel.innerHTML = '<option value="">Select department first</option>';
  }
  function onNewDeptChange(){
    const locSel = document.getElementById('hcv-nf-loc');
    const deptSel = document.getElementById('hcv-nf-dept');
    const userSel = document.getElementById('hcv-nf-user');
    if(!deptSel.value) return;
    const users = DIRECTORY.filter(d=>d.location===locSel.value && d.department===deptSel.value);
    userSel.disabled = false;
    userSel.innerHTML = '<option value="">Select person</option>' + users.map(u=>`<option value="${u.name}">${u.name}</option>`).join('');
  }
  function toggleNewFollowUp(){
    nfFollowUpEnabled = !nfFollowUpEnabled;
    document.getElementById('hcv-nf-switch').classList.toggle('off');
    document.getElementById('hcv-nf-date-wrap').classList.toggle('open', nfFollowUpEnabled);
  }

  function createChat(){
    const userName = document.getElementById('hcv-nf-user').value;
    if(!userName){ document.getElementById('hcv-nf-error').classList.add('show'); return; }
    const topic = document.getElementById('hcv-nf-topic').value.trim() || 'General coaching conversation';
    const issueDateStr = todayIso();

    const existingActive = chats.find(x => x.name===userName && x.status!=='verified' && x.status!=='hr');
    if(existingActive){
      existingActive.notes.unshift({ type:'linked', date:'Just now', text:`Another Had a Chat happened today: "${topic}". Added here instead of starting a new one.` });
      activeId = existingActive.id;
      closeNewModal();
      renderAll();
      persist();
      return;
    }

    const pickedDate = document.getElementById('hcv-nf-date').value;
    const due = nfFollowUpEnabled ? (pickedDate || addDaysIso(7)) : addDaysIso(7);
    const id = userName.toLowerCase().replace(/[^a-z]/g,'') + '-' + Date.now().toString().slice(-4);
    chats.unshift({
      id, name:userName, giver:'Mark Dickinson', issueDate:issueDateStr, topic,
      followUp:{ enabled:nfFollowUpEnabled, dueDate: due },
      status:'open', extendCount:0, seen:false,
      notes:[{ type:'system', date:'Just now', text:`Had a Chat logged. ${userName} was notified.${nfFollowUpEnabled ? ` Check-in set for ${fmtDate(due)}.` : ''}` }]
    });
    activeId = id;
    closeNewModal();
    renderAll();
    persist();
    App.stub('Had a Chat logged with ' + userName + (nfFollowUpEnabled ? ' — check-in set for ' + fmtDate(due) : ''));
  }

  document.getElementById('hcv-nf-loc').addEventListener('change', onNewLocationChange);
  document.getElementById('hcv-nf-dept').addEventListener('change', onNewDeptChange);
  document.getElementById('hcv-new-scrim').addEventListener('click', e=>{
    if(e.target.id === 'hcv-new-scrim') closeNewModal();
  });

  init();

  return {
    selectChat, setFilter, toggleFollowUp, verify, notEffective, confirmExtend, addNote,
    openNewModal, closeNewModal, toggleNewFollowUp, createChat,
    openDetailPopup, closeDetailPopup,
    getChats: ()=>chats, effStatus,
  };
})();

