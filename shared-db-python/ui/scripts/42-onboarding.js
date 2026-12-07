/* =====================================================================
   ONBOARDING CHECKLIST module
   ===================================================================== */
window.Onboarding = (function(){
  let programs = [
    { id:'p1', title:'Onboarding program update', items:[
      { id:'i1', title:'Collecting your materials', duration:'6 minutes', verifyType:'none', qrNote:'', dueDays:14, status:'pending', completed:'May-17-26' },
      { id:'i2', title:'Onboarding session', duration:'20 minutes', verifyType:'quiz', qrNote:'', dueDays:7, status:'pending', completed:'Jun-09-25' },
    ]},
    { id:'p2', title:'New onboarding program', items:[
      { id:'i3', title:'Onboarding session', duration:'Not started', verifyType:'quiz', qrNote:'', dueDays:7, status:'todo', completed:'—' },
      { id:'i4', title:'Onboarding with progress', duration:'15 minutes', verifyType:'none', qrNote:'', dueDays:10, status:'pending', completed:'May-17-26' },
    ]},
    { id:'p3', title:'Welcome to Done', items:[
      { id:'i5', title:'Collecting your materials', duration:'6 minutes', verifyType:'none', qrNote:'', dueDays:14, status:'done', completed:'Aug-11-25' },
    ]},
  ];
  let seq = 5;

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  // Items store a day-count, not a fixed date — "Complete within N days" —
  // so the actual due date is always computed relative to today and never
  // goes stale the way a hardcoded date would.
  function computeDueDate(dueDays){
    if(dueDays == null || isNaN(dueDays)) return '—';
    const d = new Date();
    d.setDate(d.getDate() + Number(dueDays));
    const months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    return months[d.getMonth()] + '-' + String(d.getDate()).padStart(2,'0') + '-' + String(d.getFullYear()).slice(2);
  }

  function itemHtml(item, idx){
    const marker = item.status==='done' ? '<div class="cl-marker done">✓</div>' : item.status==='pending' ? '<div class="cl-marker pending">⏱</div>' : '<div class="cl-marker todo">!</div>';
    const statusRow = item.status==='done' ? '<div class="cl-status done">✓ Verified &amp; completed</div>' : item.status==='pending' ? '<div class="cl-status pending">Pending verification</div>' : '<div class="cl-status todo">Start the session</div>';
    const qr = item.status==='done' ? '<div class="cl-qr-empty"></div>' : item.status==='pending' ? `<div class="cl-qr" title="Show QR to verifier" onclick="Onboarding.switchView(document.getElementById('onb-tab-item'),'item'); Onboarding.markSelfChecked();"></div>` : '<div class="cl-qr-empty"></div>';
    const verifyBadge = item.verifyType==='quiz' ? '<span class="quiz-badge">📝 Quiz</span>'
      : item.verifyType==='qr' ? `<span class="quiz-badge" title="${esc(item.qrNote||'Scan to verify')}">▦ QR verification${item.qrNote ? ' — '+esc(item.qrNote) : ''}</span>` : '';
    const dueDate = computeDueDate(item.dueDays);
    return `<div class="cl-item">
      ${marker}
      <div class="cl-body">
        <div class="cl-name"><b onclick="Onboarding.switchView(document.getElementById('onb-tab-item'),'item')" style="cursor:pointer;">${idx+1}. ${esc(item.title)}</b><div class="meta-row"><span>${esc(item.duration)}</span>${verifyBadge}</div></div>
        <div class="cl-dates"><div><b>${dueDate}</b><span>Due${item.dueDays!=null ? ' ('+item.dueDays+'d)' : ''}</span></div><div><b>${esc(item.completed)}</b><span>Completed</span></div></div>
        ${statusRow}
        ${qr}
      </div>
    </div>`;
  }

  function programHtml(p){
    const done = p.items.filter(i=>i.status==='done').length;
    const pct = p.items.length ? Math.round(done / p.items.length * 100) : 0;
    return `<div class="card program-card">
      <div class="program-head"><h3>${esc(p.title)}</h3><div class="program-progress-mini"><div class="track"><i style="width:${pct}%"></i></div><span>${done}/${p.items.length}</span></div></div>
      <div class="checklist" style="margin-top:14px;">${p.items.map((it,i)=>itemHtml(it,i)).join('')}</div>
    </div>`;
  }

  function renderOverview(){
    const mount = document.getElementById('onb-programs-mount');
    if(!mount) return;
    mount.innerHTML = programs.map(programHtml).join('') || '<div class="card" style="padding:24px; text-align:center; color:var(--ink-400); font-size:12.5px;">No onboarding programs yet — build one in Settings → Upload Central → Onboarding Checklist.</div>';
  }

  function addProgram(title){
    seq++;
    const p = { id:'p'+seq, title, items:[] };
    programs.push(p);
    persist();
    renderOverview();
    return p;
  }
  function removeProgram(id){
    const p = programs.find(x=>x.id===id);
    programs = programs.filter(x=>x.id!==id);
    persist();
    renderOverview();
    return p;
  }
  function addItem(programId, item){
    const p = programs.find(x=>x.id===programId);
    if(!p) return;
    seq++;
    p.items.push({ id:'i'+seq, title:item.title, duration:item.duration||'Not started', verifyType:item.verifyType||'none', qrNote:item.qrNote||'', dueDays: item.dueDays!=null ? item.dueDays : null, status:'todo', completed:'—' });
    persist();
    renderOverview();
  }
  function removeItem(programId, itemId){
    const p = programs.find(x=>x.id===programId);
    if(!p) return null;
    const item = p.items.find(x=>x.id===itemId);
    p.items = p.items.filter(x=>x.id!==itemId);
    persist();
    renderOverview();
    return item;
  }
  function getPrograms(){ return programs; }

  function persist(){ Store.set('onboarding_programs', programs); }

  async function load(){
    const saved = await Store.get('onboarding_programs');
    if(saved && saved.length) programs = saved;
    renderOverview();
    if(window.OnboardingBuilder) OnboardingBuilder.render();
  }

  function switchView(el, name){
    document.querySelectorAll('#train-onboarding .view-tabs .ttab').forEach(t=>t.classList.remove('active'));
    el.classList.add('active');
    document.querySelectorAll('#train-onboarding .onb-view').forEach(v=>v.classList.remove('active'));
    document.getElementById('onb-view-'+name).classList.add('active');
    document.getElementById('app-main').scrollTo({top:0, behavior:'smooth'});
  }
  function setVcState(state){
    ['todo','pending','done'].forEach(s=>{
      document.getElementById('onb-vc-'+s).classList.toggle('active', s===state);
    });
  }
  function markSelfChecked(){ setVcState('pending'); }
  function undoSelfCheck(){ setVcState('todo'); }
  setVcState('pending');
  load();
  return { switchView, markSelfChecked, undoSelfCheck, renderOverview, addProgram, removeProgram, addItem, removeItem, getPrograms, persist, computeDueDate };
})();

