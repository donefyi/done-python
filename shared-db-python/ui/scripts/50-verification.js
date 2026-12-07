/* =====================================================================
   VERIFICATION CENTER — where a manager verifies completed sessions,
   individually or in bulk. Senior roles only, per Certification's gate.
   ===================================================================== */
window.Verification = (function(){
  const TEAM = [
    { id:'sally', name:'Sally Rowe', dept:'Front of House', sessions:[
      { id:'s1', title:'Guest Greeting Standard', completedDate:null, score:null, status:'notstarted', flagged:false },
      { id:'s2', title:'POS System Basics', completedDate:'2026-07-14', score:88, status:'unverified', flagged:false },
      { id:'s3', title:'Allergy Protocol', completedDate:'2026-06-30', score:100, status:'verified', flagged:false, verifier:'Mark Dickinson', verifiedDate:'2026-07-01' },
    ]},
    { id:'peter-c', name:'Peter Cowan', dept:'Front of House', sessions:[
      { id:'p1', title:'Wine List Overview', completedDate:'2026-07-10', score:92, status:'unverified', flagged:false },
      { id:'p2', title:'Table Service Sequence', completedDate:'2026-07-12', score:85, status:'unverified', flagged:false },
      { id:'p3', title:'Complaint Handling', completedDate:'2026-06-20', score:100, status:'verified', flagged:true, verifier:'Mark Dickinson', verifiedDate:'2026-06-21', flaggedBy:'Mark Dickinson', flaggedDate:'2026-07-15' },
    ]},
    { id:'michale', name:'Michale Powers', dept:'Back of House', sessions:[
      { id:'m1', title:'Knife Safety', completedDate:'2026-06-18', score:100, status:'verified', flagged:false, verifier:'Mark Dickinson', verifiedDate:'2026-06-19' },
      { id:'m2', title:'Food Storage Standards', completedDate:'2026-07-11', score:79, status:'unverified', flagged:false },
      { id:'m3', title:'Allergen Cross-Contact', completedDate:null, score:null, status:'notstarted', flagged:false },
    ]},
    { id:'herman', name:'Herman Hodge', dept:'Administration', sessions:[
      { id:'h1', title:'HR Policy Overview', completedDate:'2026-07-13', score:95, status:'unverified', flagged:false },
      { id:'h2', title:'Payroll Basics', completedDate:'2026-06-25', score:100, status:'verified', flagged:false, verifier:'Mark Dickinson', verifiedDate:'2026-06-26' },
    ]},
  ];

  let activeId = null, filter = 'all', selectedSessions = new Set();

  function initials(name){ return name.split(' ').map(w=>w[0]).join('').slice(0,2).toUpperCase(); }
  function fmt(d){ if(!d) return '—'; const dt = new Date(d+'T00:00:00'); return dt.toLocaleDateString('en-GB'); }

  function personCounts(p){
    const notstarted = p.sessions.filter(s=>s.status==='notstarted').length;
    const unverified = p.sessions.filter(s=>s.status==='unverified').length;
    const flagged = p.sessions.filter(s=>s.flagged).length;
    const done = p.sessions.filter(s=>s.status!=='notstarted').length;
    return { notstarted, unverified, flagged, done, total:p.sessions.length };
  }
  function personType(p){
    const c = personCounts(p);
    if(c.flagged) return 'flagged';
    if(c.notstarted) return 'notstarted';
    if(c.unverified) return 'ready';
    return 'done';
  }

  function renderPills(){
    const el = document.getElementById('v-pill-row');
    if(!el) return;
    const counts = { all:TEAM.length, flagged:0, notstarted:0, ready:0 };
    TEAM.forEach(p=>{ const t = personType(p); if(counts[t]!==undefined) counts[t]++; });
    const pills = [
      { key:'all', label:'All' }, { key:'flagged', label:'🚩 Flagged' },
      { key:'notstarted', label:'⏳ Not Started' }, { key:'ready', label:'✓ Ready to Verify' },
    ];
    el.innerHTML = pills.map(p=>`<div class="v-fpill ${p.key===filter?'active':''}" onclick="Verification.setFilter('${p.key}')">${p.label} <span class="n">${counts[p.key]||0}</span></div>`).join('');
  }

  function renderQueue(){
    renderPills();
    const el = document.getElementById('v-queue-list');
    if(!el) return;
    const q = (document.getElementById('v-search').value || '').toLowerCase();
    const visible = TEAM.filter(p=>{
      if(filter !== 'all' && personType(p) !== filter) return false;
      if(q && !p.name.toLowerCase().includes(q)) return false;
      return true;
    });
    let pendingTotal = 0;
    TEAM.forEach(p=> pendingTotal += personCounts(p).unverified);
    document.getElementById('v-badge').textContent = pendingTotal + ' pending';

    el.innerHTML = visible.map(p=>{
      const c = personCounts(p);
      const t = personType(p);
      let progText = '';
      if(c.flagged) progText = `<b>${c.flagged} flagged</b>, ${c.unverified} ready to verify`;
      else if(c.notstarted) progText = `<b>${c.notstarted} not started</b>`;
      else if(c.unverified) progText = `<b>${c.unverified} ready to verify</b>`;
      else progText = 'All verified';
      const pct = Math.round((c.done/c.total)*100);
      return `<div class="queue-row ${p.id===activeId?'selected':''}" onclick="Verification.selectUser('${p.id}')">
        <div class="q-avatar">${initials(p.name)}${c.flagged?'<span class="flag-dot"></span>':''}</div>
        <div class="q-main"><div class="q-name">${p.name}</div><div class="q-prog">${p.dept} · ${progText}</div><div class="q-mini-track"><div class="q-mini-fill" style="width:${pct}%"></div></div></div>
      </div>`;
    }).join('') || '<div class="v-empty">Nobody matches this filter.</div>';
  }

  function setFilter(f){ filter = f; renderQueue(); }

  function selectUser(id){
    activeId = id; selectedSessions.clear();
    renderQueue();
    renderDetail();
  }

  function statusBadge(s){
    if(s.flagged) return '<div class="status-badge flagged">🚩 Flagged</div>';
    if(s.status === 'notstarted') return '<div class="status-badge notstarted">⏳ Not Started</div>';
    if(s.status === 'verified') return '<div class="status-badge verified">✓ Verified</div>';
    return `<div class="status-badge unverified" onclick="Verification.verify('${s.id}')">Verify →</div>`;
  }

  function renderDetail(){
    const el = document.getElementById('v-detail-pane');
    if(!el) return;
    const p = TEAM.find(x=>x.id===activeId);
    if(!p){
      el.innerHTML = `<div class="v-empty-state"><div class="v-back-link" style="margin-bottom:4px;" onclick="App.switchView('cert')">‹ Back to Certification</div><div style="font-size:32px; opacity:0.3;">✓</div><p>Pick someone from the queue to review their sessions.</p></div>`;
      return;
    }
    const c = personCounts(p);
    const avgScore = Math.round(p.sessions.filter(s=>s.score!==null).reduce((a,s)=>a+s.score,0) / (p.sessions.filter(s=>s.score!==null).length || 1));
    const donePct = Math.round((c.done/c.total)*100);

    el.innerHTML = `<div class="detail-wrap">
      <div class="v-back-link" onclick="App.switchView('cert')">‹ Back to Certification</div>
      <div class="profile-head"><div class="p-avatar">${initials(p.name)}</div><div class="p-info"><h1>${p.name}</h1><span>${p.dept}</span></div></div>

      <div class="stat-strip">
        ${statTile(donePct, c.done+'/'+c.total, 'Sessions Done', 'var(--success-600)')}
        ${statTile(Math.round((c.unverified/c.total)*100), c.unverified, 'Awaiting Verify', 'var(--gold-500)')}
        ${statTile(c.flagged?100:0, c.flagged, 'Flagged', 'var(--danger-600)')}
        ${statTile(avgScore, avgScore+'%', 'Avg. Score', 'var(--navy-800)')}
      </div>

      <div class="bulk-bar">
        <div class="bulk-left"><span id="v-sel-count">${selectedSessions.size} selected</span> · <b>${p.dept}</b> program sessions</div>
        <div class="bulk-actions">
          <button class="bulk-btn retake" onclick="Verification.bulkRetake()">↻ Retake Selected</button>
          <button class="bulk-btn verify" onclick="Verification.bulkVerify()">✓ Verify Selected</button>
        </div>
      </div>

      <div class="select-all-row"><input type="checkbox" onclick="Verification.toggleAll(this)"> Select all sessions</div>

      ${p.sessions.map(s=>sessionRow(s)).join('')}
    </div>`;
  }

  function statTile(pct, num, lbl, color){
    const c = 2*Math.PI*18, offset = c - (c*Math.min(pct,100)/100);
    return `<div class="stat-tile"><div class="stat-ring"><svg viewBox="0 0 44 44" width="44" height="44"><circle cx="22" cy="22" r="18" fill="none" stroke="var(--cream-100)" stroke-width="5"></circle><circle cx="22" cy="22" r="18" fill="none" stroke="${color}" stroke-width="5" stroke-linecap="round" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${offset.toFixed(1)}" transform="rotate(-90 22 22)"></circle></svg><div class="t">${pct}%</div></div><div><div class="num">${num}</div><div class="lbl">${lbl}</div></div></div>`;
  }

  function sessionRow(s){
    const flagRowClass = s.flagged ? ' flagged' : '';
    const scoreHtml = s.score===null
      ? `<div class="pct red">0%</div><div class="track"><div class="fill red" style="width:0%"></div></div>`
      : `<div class="pct green">${s.score}%</div><div class="track"><div class="fill green" style="width:${s.score}%"></div></div>`;
    const metaHtml = s.completedDate
      ? `Completed ${fmt(s.completedDate)} · <a href="#" onclick="event.preventDefault(); Verification.retakeOne('${s.id}')">Retake quiz</a>`
      : 'Not yet attempted';
    const flagInline = s.flagged
      ? `<div class="flag-inline">🚩 Flagged by ${s.flaggedBy||'Mark Dickinson'} · ${s.flaggedDate?fmt(s.flaggedDate):'today'}<span class="undo" onclick="Verification.toggleFlag('${s.id}')">Undo</span></div>` : '';
    const verifierHtml = s.status==='verified' || s.flagged
      ? `<div class="verifier-chip"><div class="a">${s.verifier?initials(s.verifier):'—'}</div><div class="v-text"><b>${s.verifier||'—'}</b><span>${s.verifiedDate?fmt(s.verifiedDate):''}</span></div></div>`
      : '<div></div>';
    return `<div class="sess-row${flagRowClass}" id="row-${s.id}">
      <input type="checkbox" class="sess-check" ${selectedSessions.has(s.id)?'checked':''} ${s.status==='notstarted'?'disabled':''} onclick="Verification.toggleSel('${s.id}')">
      <div class="sess-main"><div class="sess-title">${s.title}</div><div class="sess-meta">${metaHtml}</div>${flagInline}</div>
      <div class="sess-score">${scoreHtml}</div>
      ${statusBadge(s)}
      ${verifierHtml}
      <div class="row-actions"><div class="flag-btn ${s.flagged?'active':''}" onclick="Verification.toggleFlag('${s.id}')">🚩</div></div>
    </div>`;
  }

  function findSession(id){
    const p = TEAM.find(x=>x.id===activeId);
    return p ? p.sessions.find(s=>s.id===id) : null;
  }

  function verify(id){
    const s = findSession(id);
    if(!s || s.status==='notstarted') return;
    s.status = 'verified';
    s.verifier = 'Mark Dickinson';
    s.verifiedDate = new Date().toISOString().slice(0,10);
    persistAndRerender();
  }

  function toggleFlag(id){
    const s = findSession(id);
    if(!s) return;
    s.flagged = !s.flagged;
    if(s.flagged){ s.flaggedBy = 'Mark Dickinson'; s.flaggedDate = new Date().toISOString().slice(0,10); }
    persistAndRerender();
  }

  function retakeOne(id){
    const s = findSession(id);
    if(!s) return;
    s.status = 'notstarted'; s.score = null; s.completedDate = null; s.flagged = false;
    selectedSessions.delete(id);
    App.stub(s.title + ' reset for retake');
    persistAndRerender();
  }

  function toggleSel(id){
    if(selectedSessions.has(id)) selectedSessions.delete(id); else selectedSessions.add(id);
    const count = document.getElementById('v-sel-count');
    if(count) count.textContent = selectedSessions.size + ' selected';
  }
  function toggleAll(el){
    const p = TEAM.find(x=>x.id===activeId);
    if(!p) return;
    selectedSessions.clear();
    if(el.checked) p.sessions.forEach(s=>{ if(s.status!=='notstarted') selectedSessions.add(s.id); });
    renderDetail();
  }

  function bulkVerify(){
    if(!selectedSessions.size){ App.stub('Select at least one session first'); return; }
    selectedSessions.forEach(id=>{
      const s = findSession(id);
      if(s && s.status!=='notstarted'){ s.status='verified'; s.verifier='Mark Dickinson'; s.verifiedDate=new Date().toISOString().slice(0,10); }
    });
    App.stub(selectedSessions.size + ' session(s) verified');
    selectedSessions.clear();
    persistAndRerender();
  }
  function bulkRetake(){
    if(!selectedSessions.size){ App.stub('Select at least one session first'); return; }
    selectedSessions.forEach(id=>{
      const s = findSession(id);
      if(s){ s.status='notstarted'; s.score=null; s.completedDate=null; s.flagged=false; }
    });
    App.stub(selectedSessions.size + ' session(s) reset for retake');
    selectedSessions.clear();
    persistAndRerender();
  }

  async function persistAndRerender(){
    Store.set('verification_team', TEAM);
    renderQueue();
    renderDetail();
  }

  async function loadPersisted(){
    const saved = await Store.get('verification_team');
    if(saved){
      saved.forEach(sp=>{
        const p = TEAM.find(x=>x.id===sp.id);
        if(p) p.sessions = sp.sessions;
      });
    }
    renderQueue();
    renderDetail();
  }
  loadPersisted();

  return { setFilter, selectUser, verify, toggleFlag, retakeOne, toggleSel, toggleAll, bulkVerify, bulkRetake, renderQueue, getTeam: ()=>TEAM, personCounts, personType };
})();

