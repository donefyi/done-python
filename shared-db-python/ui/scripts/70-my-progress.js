window.MyProgress = (function(){
  const LEARNER = { name:'Mark Dickinson', context:'Done Team — The Way We Work' };
  const PROGRESS_KEY = 'my_progress_mark';
  let lastNodeAction = null;
  let cameFromCert = false; // true only when MVV/Handbook/JD was opened from a Certification marker click

  // Verification visibility: only the role directly above the person being
  // certified can see it, cascading up the real org's actual roles —
  // User/Online User < Supervisor < Department Head < Manager < HR < Admin
  // — landing on Admin if a given role has no one holding it yet.
  const ESCALATION_CHAIN = ['Supervisor', 'Department Head', 'Manager', 'HR', 'Admin'];
  async function roleExistsInOrg(role){
    if(role === 'Admin') return true; // the account owner always exists
    const users = (await Store.get('users')) || [];
    return users.some(u => u.type === role);
  }
  async function resolveVerifierRole(certifiedRole){
    const idx = ESCALATION_CHAIN.indexOf(certifiedRole);
    const startIdx = idx === -1 ? 0 : idx + 1; // bottom roles (User/Online User) start the search from the top
    for(let i = startIdx; i < ESCALATION_CHAIN.length; i++){
      if(await roleExistsInOrg(ESCALATION_CHAIN[i])) return ESCALATION_CHAIN[i];
    }
    return 'Admin';
  }
  let nodesCache = [];
  let selectedKey = null;
  let nodePositions = [];

  function todayIso(){ return new Date().toISOString().slice(0,10); }
  function addDays(iso, n){ const d = new Date(iso+'T00:00:00'); d.setDate(d.getDate()+n); return d.toISOString().slice(0,10); }
  function fmtDate(iso){ const d = new Date(iso+'T00:00:00'); return d.toLocaleDateString('en-US',{month:'short',day:'numeric'}); }
  function daysUntil(iso){ const d = new Date(iso+'T00:00:00'); const t = new Date(todayIso()+'T00:00:00'); return Math.round((d-t)/86400000); }
  function esc(s){ return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  async function ensureSeeded(){
    const existing = await Store.get(PROGRESS_KEY);
    const all = (window.OrientPrograms && OrientPrograms._all) ? OrientPrograms._all() : [];
    const orientProgram = all.find(p=>p.title==='Welcome to Done! Orientation Program') || all[0] || { title:'Orientation', sessions:3, exam:true };
    const myProgram = (window.Departments && Departments.findUserProgram) ? Departments.findUserProgram(LEARNER.name) : null;

    // Session-done arrays and exam-done flags are sticky progress — real
    // once set, never recomputed. Titles, totals and exam-enabled flags
    // are live reference data — they must always reflect Settings right
    // now (a renamed program, a newly-added JD title), so they're
    // refreshed from the real source on every call, not frozen at
    // whatever they were when this was first seeded.
    const resizeKeep = (arr, len, fillDoneCount) => {
      const base = Array.isArray(arr) ? arr.slice(0, len) : [];
      while(base.length < len) base.push(base.length < fillDoneCount);
      return base;
    };

    const seeded = {
      orientationProgram: orientProgram.title,
      orientationTotal: orientProgram.sessions,
      orientationExam: !!orientProgram.exam,
      orientationSessionsDone: resizeKeep(existing && existing.orientationSessionsDone, orientProgram.sessions, existing ? undefined : 1),
      orientationExamDone: existing ? !!existing.orientationExamDone : false,
      orientationEnrolledAt: existing ? existing.orientationEnrolledAt : addDays(todayIso(), -5),
      orientationDeadlineDays: existing ? existing.orientationDeadlineDays : 14,
      programDeptId: myProgram ? myProgram.deptId : null,
      programProgId: myProgram ? myProgram.progId : null,
      programTitle: myProgram ? (myProgram.jdTitle || myProgram.progTitle) : null,
      programTotal: myProgram ? myProgram.sessions : 0,
      programExam: myProgram ? myProgram.examOn : false,
      programSessionsDone: myProgram ? resizeKeep(existing && existing.programSessionsDone, myProgram.sessions, existing ? undefined : 3) : [],
      programExamDone: existing ? !!existing.programExamDone : false,
      programEnrolledAt: existing ? existing.programEnrolledAt : addDays(todayIso(), -20),
      programDeadlineDays: existing ? existing.programDeadlineDays : (myProgram ? 100 : 0),
    };
    // Only touch Store if something is actually different from what's
    // already saved — this used to write unconditionally on every call,
    // which meant every single page view (Home, Certification, Training)
    // triggered a real write on top of the ~30 other startup reads this
    // app already makes, compounding real, visible slowness.
    if(!existing || JSON.stringify(existing) !== JSON.stringify(seeded)){
      await Store.set(PROGRESS_KEY, seeded);
    }
    return seeded;
  }

  function checklistsDueForMe(){
    const all = (window.Checklists && Checklists.getInstances) ? Checklists.getInstances() : [];
    return all.filter(i => i.assignedTo === LEARNER.name && (i.status === 'pending' || i.status === 'overdue'));
  }
  function followUpsDueForMe(){
    const all = (window.HadAChat && HadAChat.getChats) ? HadAChat.getChats() : [];
    return all.filter(c => c.giver === LEARNER.name).filter(c => { const s = HadAChat.effStatus(c); return s === 'due' || s === 'overdue'; });
  }

  async function compute(){
    const p = await ensureSeeded();
    const today = todayIso();
    const nodes = [];

    // 0. Three simple pre-orientation markers — connected to the real
    // acceptance systems that already exist elsewhere in the platform,
    // not separate flags invented for this page. MVV reads Training's
    // own step-progress tracker (the same one "Mark as Reviewed" on the
    // Vision page writes to). Handbook reads the real Read & Accept
    // record — the one with the legally-binding commitment questions —
    // which is contractually meaningful, not a simple checkbox. JD
    // reads the real Read & Accept data already built into Departments.
    // None of these three ever get marked done from this page itself —
    // clicking only navigates to the real page, where the actual
    // reading and accepting happens.
    const trainingProgress = (await Store.get('training_progress')) || {};
    const mvvSeen = trainingProgress.vision === true;
    const handbookState = await Store.get('handbook_accepted');
    const handbookSeen = !!(handbookState && handbookState.accepted);
    const jdAccepted = !!(await Store.get('my_jd_accepted'));

    nodes.push({ key:'mvv', icon:'💎', label:'MVV', simple:true, total:1, completed:mvvSeen?1:0,
      subtitle:'Mission, Vision &amp; Values', stats:[], doneItems: mvvSeen?['Reviewed']:[], pendingItems: mvvSeen?[]:['Not yet reviewed'],
      due:null, actionLabel: mvvSeen ? 'Review again' : 'Go read this now',
      action: ()=> Training.goHome('vision') });

    nodes.push({ key:'handbook', icon:'📖', label:'Handbook', simple:true, total:1, completed:handbookSeen?1:0,
      subtitle:'Employee Handbook', stats: handbookSeen ? [ {label:'Accepted on', value:handbookState.date} ] : [],
      doneItems: handbookSeen?['Read & Accepted — commitment questions confirmed']:[], pendingItems: handbookSeen?[]:['Requires reading in full, then answering the commitment questions — contractually binding'],
      due:null, actionLabel: handbookSeen ? 'Review again' : 'Go read & accept now',
      action: ()=> Training.goHome('handbook') });

    nodes.push({ key:'jd', icon:'🧭', label:'Job Description', simple:true, total:1, completed:jdAccepted?1:0,
      subtitle:'Read &amp; Accept', stats:[], doneItems: jdAccepted?['Accepted']:[], pendingItems: jdAccepted?[]:['Not yet accepted'],
      due:null, actionLabel:'Go to Job Description', action: ()=> {
        const url = document.getElementById('done-logout')?.dataset.jobUrl;
        if(url) window.location.assign(url);
        else Departments.openDefaultJD();
      } });

    // 1. Orientation — total/completed now include the exam as the final
    // sequence step, matching the real rule: nothing after it unlocks
    // until every session before it, and the exam itself, is done.
    const orientSeqTotal = p.orientationTotal + (p.orientationExam ? 1 : 0);
    const orientSeqDone = p.orientationSessionsDone.filter(Boolean).length + (p.orientationExamDone ? 1 : 0);
    const orientDeadline = addDays(p.orientationEnrolledAt, p.orientationDeadlineDays);
    nodes.push({ key:'orientation', icon:'🎯', label:'Orientation', total:orientSeqTotal, completed:orientSeqDone,
      subtitle:p.orientationProgram,
      stats:[ {label:'Program', value:p.orientationProgram}, {label:'Sessions required', value:p.orientationTotal} ],
      doneItems:[], pendingItems: Array.from({length:orientSeqTotal-orientSeqDone}, (_,i)=>'Step '+(orientSeqDone+i+1)+' of '+orientSeqTotal),
      due: orientSeqTotal>orientSeqDone ? ('Due '+fmtDate(orientDeadline)+' ('+daysUntil(orientDeadline)+' days)') : null,
      overdue: orientSeqTotal>orientSeqDone && daysUntil(orientDeadline) < 0,
      actionLabel:'Go to Orientation', action: ()=> App.switchView('training') });

    // 1b. Assigned Program — the real sessions tied to this learner's real
    // department program (Settings > Departments & Programs > that
    // program's assigned users). Without this, the journey above only
    // ever showed generic Orientation — never the actual role-specific
    // training the person was hired to complete. Sessions here are only
    // ever verified/marked complete by actually opening and finishing
    // each one in sequence — never a self-mark-everything button.
    if(p.programProgId){
      const progSeqTotal = p.programTotal + (p.programExam ? 1 : 0);
      const progSeqDone = p.programSessionsDone.filter(Boolean).length + (p.programExamDone ? 1 : 0);
      const programDeadline = addDays(p.programEnrolledAt, p.programDeadlineDays);
      nodes.push({ key:'program', icon:'🏛', label:'Program', total:progSeqTotal, completed:progSeqDone,
        subtitle:p.programTitle,
        stats:[ {label:'Program', value:p.programTitle}, {label:'Sessions required', value:p.programTotal} ],
        doneItems: Array.from({length:progSeqDone}, (_,i)=>'Step '+(i+1)+' of '+progSeqTotal+' — verified'),
        pendingItems: Array.from({length:progSeqTotal-progSeqDone}, (_,i)=>'Step '+(progSeqDone+i+1)+' of '+progSeqTotal),
        due: progSeqTotal>progSeqDone ? ('Due '+fmtDate(programDeadline)+' ('+daysUntil(programDeadline)+' days)') : null,
        overdue: progSeqTotal>progSeqDone && daysUntil(programDeadline) < 0,
        actionLabel:'Go to Program Sessions', action: ()=>{ App.switchView('training'); setTimeout(()=>{ const el=document.getElementById('my-learning-program'); if(el && el.scrollIntoView){ try{ el.scrollIntoView({behavior:'smooth'}); } catch(e){} } }, 100); } });
    }

    // 2. Onboarding Checklist
    const onboardPrograms = (window.Onboarding && Onboarding.getPrograms) ? Onboarding.getPrograms() : [];
    const onboardItems = [];
    onboardPrograms.forEach(pr => (pr.items||[]).forEach(it => onboardItems.push({ title: it.title + ' — ' + pr.title, done: it.status==='done', duration: it.duration, verifyType: it.verifyType, completed: it.completed })));
    const onboardQuizCount = onboardItems.filter(i=>i.verifyType==='quiz').length;
    nodes.push({ key:'onboarding', icon:'📋', label:'Onboarding', total:onboardItems.length, completed:onboardItems.filter(i=>i.done).length,
      subtitle:'Onboarding Checklist',
      stats:[ {label:'Requires a quiz', value:onboardQuizCount+' of '+onboardItems.length+' items'}, {label:'Most recent completion', value:(onboardItems.filter(i=>i.done)[0]||{}).completed || '—'} ],
      doneItems: onboardItems.filter(i=>i.done).map(i=>i.title+' · '+(i.completed||'')), pendingItems: onboardItems.filter(i=>!i.done).map(i=>i.title+' · '+(i.duration||'')),
      due:null, actionLabel:'Go to Onboarding', action: ()=> App.switchView('training') });

    // 3. Product / Menu Quizzes
    const quizRows = document.querySelectorAll('#train-menu .quiz-row');
    const quizItems = [];
    quizRows.forEach(row => { const b = row.querySelector('.quiz-body b'); const st = row.querySelector('.quiz-status'); quizItems.push({ title: b?b.textContent:'Quiz', done: st ? st.textContent.trim()==='Completed' : false }); });
    nodes.push({ key:'product', icon:'🍽', label:'Product', total:quizItems.length, completed:quizItems.filter(i=>i.done).length,
      subtitle:'Menu &amp; Product Quizzes',
      stats:[ {label:'Menu', value:document.getElementById('mn-cover-title') ? document.getElementById('mn-cover-title').textContent : '—'}, {label:'Pass rate', value: quizItems.length ? Math.round(100*quizItems.filter(i=>i.done).length/quizItems.length)+'%' : '—'} ],
      doneItems: quizItems.filter(i=>i.done).map(i=>i.title), pendingItems: quizItems.filter(i=>!i.done).map(i=>i.title),
      due:null, actionLabel:'Go to Menu / Product', action: ()=> App.switchView('training') });

    // 4. Advanced Programs
    const advSessions = (window.AdvSessions && AdvSessions.allSessions) ? AdvSessions.allSessions() : [];
    nodes.push({ key:'advanced', icon:'📚', label:'Advanced', total:advSessions.length, completed:advSessions.filter(s=>s.views>0).length,
      subtitle:'Advanced Programs',
      stats:[ {label:'Total views logged', value: advSessions.reduce((s,x)=>s+(x.views||0),0)}, {label:'Live sessions in this track', value: advSessions.filter(s=>s.type==='live').length} ],
      doneItems: advSessions.filter(s=>s.views>0).map(s=>s.name+' · '+s.views+' view'+(s.views===1?'':'s')+' · '+s.time), pendingItems: advSessions.filter(s=>!(s.views>0)).map(s=>s.name+' · '+s.time),
      due:null, actionLabel:'Go to Advanced Programs', action: ()=> App.switchView('training') });

    // 5. Live Training
    const liveSessions = (await Store.get('live_sessions')) || [];
    const liveDone = liveSessions.filter(s=>s.date && s.date < today);
    const liveUpcoming = liveSessions.filter(s=>s.date && s.date >= today).sort((a,b)=>a.date.localeCompare(b.date));
    nodes.push({ key:'livetraining', icon:'🎥', label:'Live Training', total:liveSessions.length, completed:liveDone.length,
      subtitle:'Live Training',
      stats: liveUpcoming.length ? [ {label:'Next session', value:liveUpcoming[0].title}, {label:'Location', value:liveUpcoming[0].location||'—'} ] : [],
      doneItems: liveDone.map(s=>s.title+' · '+fmtDate(s.date)+' · '+(s.location||'')), pendingItems: liveUpcoming.map(s=>s.title+' · '+fmtDate(s.date)+' · '+(s.location||'')),
      due: liveUpcoming.length ? ('Next: '+fmtDate(liveUpcoming[0].date)) : null,
      actionLabel:'Go to Live Training', action: ()=> App.switchView('livetraining') });

    // 6. Manager Verification — the real numbers the old Verification card showed, now living here
    const LEARNER_ROLE = 'User'; // the representative role My Certification is built for
    const requiredVerifierRole = await resolveVerifierRole(LEARNER_ROLE);
    const viewingAsRole = (document.getElementById('cg-role-sim') || {}).value || 'Admin';
    const verificationVisible = viewingAsRole === 'Admin' || viewingAsRole === requiredVerifierRole;

    nodes.push({ key:'verification', icon:'👤', label:'Verification', total:12, completed:11, hidden:!verificationVisible,
      subtitle:'Manager Verification',
      stats:[ {label:'Verified', value:'92%'}, {label:'Last verified by', value:'Mark Dickinson'}, {label:'Last verified on', value:'Oct 30, 2025'} ],
      doneItems:['11 of 12 sessions verified'], pendingItems:['1 session pending review'],
      due:null, actionLabel:'Go to Verification', action: ()=> App.switchView('verification') });

    // 7. Certificate — shadowed until actually earned. Gated on the core
    // identity + learning path (MVV, Handbook, JD, Orientation, the
    // learner's real assigned Program, Onboarding, Product) being
    // genuinely complete — Verification stays manager-paced rather than
    // blocking, and Advanced/Live Training remain the "outside
    // certification" bonus tracks they always were.
    const certEarned = mvvSeen && handbookSeen && jdAccepted
      && p.orientationSessionsDone.filter(Boolean).length>=p.orientationTotal && (!p.orientationExam || p.orientationExamDone)
      && (!p.programProgId || (p.programSessionsDone.filter(Boolean).length>=p.programTotal && (!p.programExam || p.programExamDone)))
      && onboardItems.filter(i=>i.done).length>=onboardItems.length && onboardItems.length>0
      && quizItems.filter(i=>i.done).length>=quizItems.length && quizItems.length>0;
    nodes.push({ key:'certificate', icon:'🎖', label:'Certificate', total:1, completed:certEarned?1:0,
      subtitle: certEarned ? 'DONE-8841-MD' : 'Not yet earned',
      stats: certEarned ? [ {label:'Issued', value:'Nov 2, 2025'}, {label:'Expires', value:'Nov 2, 2027'}, {label:'Certificate ID', value:'DONE-8841-MD'} ] : [],
      doneItems: certEarned ? ['Issued Nov 2, 2025'] : [],
      pendingItems: certEarned ? [] : ['Complete MVV, Handbook, Job Description, Orientation, Onboarding and Product first'],
      due:null,
      actionLabel: certEarned ? 'Download Certificate' : 'See what\'s left',
      action: certEarned ? (()=> App.stub('Certificate download — DONE-8841-MD.pdf')) : (()=>{ const first = nodesCache.find(n=>n.state==='current'); if(first) selectNode(first.key); }) });

    // Node state: done / current (first not-fully-done) / upcoming
    let currentAssigned = false;
    nodes.forEach(n=>{
      n.fullyDone = n.total>0 && n.completed>=n.total;
      if(n.fullyDone){ n.state='done'; }
      else if(!currentAssigned){ n.state='current'; currentAssigned = true; }
      else { n.state='upcoming'; }
    });

    const totalUnits = nodes.reduce((s,n)=>s+n.total,0);
    const doneUnits = nodes.reduce((s,n)=>s+n.completed,0);
    const overallPercent = totalUnits ? Math.round((doneUnits/totalUnits)*100) : 0;
    const currentNode = nodes.find(n=>n.state==='current' && !n.hidden) || nodes.find(n=>n.state==='current');

    const checklistsDue = checklistsDueForMe();
    const followUps = followUpsDueForMe();

    return { learner:LEARNER, overallPercent, nodes, currentNode, checklistsDue, followUps, verificationPending: 12-11, requiredVerifierRole, viewingAsRole };
  }

  function detailHtml(n){
    if(!n) return '<div class="cg-detail-empty">Everything\'s complete. 🎉</div>';
    const doneRows = n.doneItems.slice(0,4).map(t=>`<div class="cg-detail-row done"><span class="d">✓</span>${esc(t)}</div>`).join('');
    const pendingRows = n.pendingItems.slice(0,4).map(t=>`<div class="cg-detail-row pending"><span class="d"></span>${esc(t)}</div>`).join('');
    const more = (n.doneItems.length+n.pendingItems.length) > 8 ? `<div class="cg-detail-row pending" style="color:var(--ink-400);">+ more</div>` : '';
    const statsHtml = (n.stats && n.stats.length)
      ? `<div class="cg-stat-row">${n.stats.map(s=>`<div class="cg-stat"><b>${esc(s.value)}</b><span>${esc(s.label)}</span></div>`).join('')}</div>`
      : '';
    lastNodeAction = n.action;
    return `
      <div class="cg-detail-title">${n.icon} ${esc(n.label)} — ${n.completed} of ${n.total}</div>
      <div class="cg-detail-sub">${n.subtitle ? n.subtitle : ''}${n.due ? ' · '+esc(n.due) : ''}</div>
      ${statsHtml}
      <div class="cg-detail-list">${doneRows}${pendingRows}${more}</div>
      <button class="cg-detail-action" onclick="MyProgress.runNodeAction()">${esc(n.actionLabel)} →</button>`;
  }

  function selectNode(key){
    selectedKey = key;
    const idx = nodesCache.findIndex(x=>x.key===key);
    const n = nodesCache[idx];
    document.querySelectorAll('.cg-node').forEach(el=> el.classList.toggle('active', el.dataset.key===key));
    document.getElementById('cg-detail').innerHTML = detailHtml(n);
    const col = document.getElementById('cg-detail-col');
    if(col && nodePositions[idx]){
      // Roughly level with the node, nudged up so the panel's title
      // lands near the node rather than starting exactly at its center.
      col.style.top = Math.max(0, nodePositions[idx].y - 90) + 'px';
    }
  }
  function runNodeAction(){
    if(['mvv','handbook','jd'].includes(selectedKey)) cameFromCert = true;
    if(lastNodeAction) lastNodeAction();
  }
  function setCameFromCert(v){ cameFromCert = !!v; }

  const NODES_PER_ROW = 3, ROW_H = 190, COL_W = 190, TOP_PAD = 170, LEFT_PAD = 90;
  function computeNodePositions(nodesList){
    const pts = [];
    nodesList.forEach((n,i)=>{
      const row = Math.floor(i / NODES_PER_ROW);
      const posInRow = i % NODES_PER_ROW;
      const evenRow = row % 2 === 0;
      const col = evenRow ? posInRow : (NODES_PER_ROW - 1 - posInRow); // serpentine — alternates direction each row, like text wrapping
      pts.push({ x: LEFT_PAD + col*COL_W, y: TOP_PAD + row*ROW_H });
    });
    return pts;
  }
  function buildSmoothPath(pts){
    if(!pts.length) return '';
    if(pts.length === 1) return `M ${pts[0].x} ${pts[0].y}`;
    if(pts.length === 2) return `M ${pts[0].x} ${pts[0].y} L ${pts[1].x} ${pts[1].y}`;

    const CORNER = 42; // how far before/after each turn the rounding begins — small enough to stay well within the node's own circle
    function pointToward(from, to, dist){
      const dx = to.x-from.x, dy = to.y-from.y;
      const len = Math.sqrt(dx*dx+dy*dy) || 1;
      const t = Math.min(dist, len/2) / len; // never eat more than half a segment, so short segments don't overlap
      return { x: from.x+dx*t, y: from.y+dy*t };
    }

    let d = `M ${pts[0].x} ${pts[0].y}`;
    for(let i=1; i<pts.length-1; i++){
      const prev = pts[i-1], curr = pts[i], next = pts[i+1];
      const enter = pointToward(curr, prev, CORNER);
      const exit = pointToward(curr, next, CORNER);
      d += ` L ${enter.x.toFixed(1)} ${enter.y.toFixed(1)}`;
      d += ` Q ${curr.x} ${curr.y}, ${exit.x.toFixed(1)} ${exit.y.toFixed(1)}`;
    }
    d += ` L ${pts[pts.length-1].x} ${pts[pts.length-1].y}`;
    return d;
  }
  function renderPath(points, fraction){
    const d = buildSmoothPath(points);
    const bg = document.getElementById('cg-track-bg');
    const fill = document.getElementById('cg-track-fill');
    if(!bg || !fill) return;
    bg.setAttribute('d', d);
    fill.setAttribute('d', d);
    try{
      const len = bg.getTotalLength();
      fill.style.strokeDasharray = len;
      fill.style.strokeDashoffset = Math.max(0, len - len*fraction);
    } catch(e){ /* environments without real SVG layout (rare outside test sandboxes) — harmless, no visible effect there */ }
  }

  async function render(){
    document.getElementById('cg-header-sub').textContent = 'Loading your progress…';
    document.getElementById('cg-nodes').innerHTML = '';
    document.getElementById('cg-detail').innerHTML = '<div class="cg-detail-empty">Loading…</div>';

    const data = await compute();
    const visibleNodes = data.nodes.filter(n=>!n.hidden);
    nodesCache = visibleNodes;

    const doneCount = visibleNodes.filter(n=>n.state==='done').length;
    document.getElementById('cg-header-sub').textContent = data.overallPercent + '% of the way there — '
      + (data.currentNode ? ('focus next on ' + data.currentNode.label) : 'everything complete 🎉');

    const points = computeNodePositions(visibleNodes);
    nodePositions = points; // so selectNode can float the detail panel to match
    const svgHeight = points[points.length-1].y + 70;
    const svgEl = document.getElementById('cg-track-svg');
    svgEl.setAttribute('height', svgHeight);
    svgEl.setAttribute('viewBox', '0 0 600 ' + svgHeight);
    document.getElementById('cg-track-card').style.minHeight = (svgHeight + 90) + 'px';
    const pathColEl = document.getElementById('cg-path-col');
    if(pathColEl) pathColEl.style.minHeight = (svgHeight + 60) + 'px'; // the SVG and #cg-nodes are both absolute now, so this column no longer gets its height from normal flow content

    const ringC = 2 * Math.PI * 50;
    const ringFill = document.getElementById('cg-ring-fill2');
    ringFill.style.strokeDasharray = ringC.toFixed(1);
    ringFill.style.strokeDashoffset = (ringC - ringC * (data.overallPercent/100)).toFixed(1);
    document.getElementById('cg-ring-pct2').textContent = data.overallPercent + '%';
    document.getElementById('cg-nodes').style.height = svgHeight + 'px';

    document.getElementById('cg-nodes').innerHTML = visibleNodes.map((n,i)=>{
      const circleSize = n.key==='certificate' ? 82 : (n.state==='current' ? 72 : 62); // must match the real CSS exactly, or the circle's true center drifts off the line
      return `<div class="cg-node ${n.state}${n.simple?' simple':''}" data-key="${n.key}" style="top:${points[i].y-circleSize/2}px; left:${points[i].x}px;" onclick="MyProgress.selectNode('${n.key}')">
        <div class="cg-node-circle">${n.state==='done' ? '✓' : n.icon}</div>
        <div class="cg-node-label">${esc(n.label)}</div>
        <div class="cg-node-frac">${n.completed}/${n.total}</div>
      </div>`;
    }).join('');

    renderPath(points, visibleNodes.length ? doneCount / visibleNodes.length : 0);

    const initialKey = selectedKey && visibleNodes.some(n=>n.key===selectedKey) ? selectedKey : (data.currentNode && !data.currentNode.hidden ? data.currentNode.key : visibleNodes[0].key);
    selectNode(initialKey);

    const noteEl = document.getElementById('cg-verif-note');
    if(noteEl){
      const visible = data.nodes.find(n=>n.key==='verification' && !n.hidden);
      noteEl.textContent = visible
        ? `Visible: this role (${data.viewingAsRole}) is the current verifier for this person.`
        : `Hidden from this role — only ${data.requiredVerifierRole} (or Admin) can see it right now.`;
    }

    const alerts = [];
    if(data.checklistsDue.length) alerts.push(`<span onclick="App.switchView('checklists')">📋 ${data.checklistsDue.length} checklist${data.checklistsDue.length===1?'':'s'} due today</span>`);
    if(data.followUps.length) alerts.push(`<span onclick="App.switchView('hadachat')">💬 ${data.followUps.length} Had a Chat follow-up${data.followUps.length===1?'':'s'} due</span>`);
    const stripEl = document.getElementById('cg-alert-strip');
    if(alerts.length){ stripEl.style.display='flex'; stripEl.innerHTML = alerts.join(''); } else { stripEl.style.display='none'; }

    const mgrTab = document.getElementById('cg-mgr-tab');
    const mgrBadge = document.getElementById('cg-mgr-badge');
    if(data.verificationPending > 0){ mgrTab.style.display='block'; mgrBadge.style.display='flex'; mgrBadge.textContent = data.verificationPending; }
    else { mgrTab.style.display='none'; }
  }

  function esc2(s){ return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  // Surfaces learners a manager should look at directly on their own
  // Certification report — real per-employee session data already
  // tracked by Verification, not a separate invented list.
  function renderLearningFlags(){
    const card = document.getElementById('cf-card');
    const rows = document.getElementById('cf-rows');
    const countEl = document.getElementById('cf-count');
    if(!card || !window.Verification || !Verification.getTeam) return;
    const team = Verification.getTeam();
    const flagged = [];
    team.forEach(p=>{
      const c = Verification.personCounts(p);
      if(c.flagged > 0) flagged.push({ name:p.name, dept:p.dept, reason: c.flagged + ' flagged session' + (c.flagged===1?'':'s') + ' — needs a closer look' });
      else if(c.total > 0 && c.notstarted === c.total) flagged.push({ name:p.name, dept:p.dept, reason: "Hasn't started any of " + c.total + ' assigned sessions' });
    });
    countEl.textContent = flagged.length;
    if(!flagged.length){ card.style.display = 'none'; return; }
    card.style.display = '';
    rows.innerHTML = flagged.map(f=>`<div class="cf-row"><span class="ic">🚩</span><div><b>${esc2(f.name)}</b> <span>· ${esc2(f.dept)} — ${esc2(f.reason)}</span></div></div>`).join('');
  }

  // Called by MVV/Handbook/JD's own real completion actions once they're
  // actually done. If the user got here by clicking a Certification
  // marker, send them back there. Otherwise (Training tab, direct link,
  // anywhere else) send them to My Feed instead — per Mark's instruction,
  // completing one of these three always lands somewhere deliberate,
  // never just wherever the completion button happened to be clicked.
  function returnAfterCompletion(){
    if(cameFromCert){
      cameFromCert = false;
      App.switchView('cert');
    } else {
      App.switchView('feed');
    }
  }

  async function getLedger(){ return ensureSeeded(); }

  // Always completes the NEXT unlocked step — there is no way to mark an
  // arbitrary session done, which is what actually enforces "nothing can
  // be taken out of sequence" rather than just labeling it that way.
  async function completeNextStep(track){
    const p = await ensureSeeded();
    if(track === 'orientation'){
      const idx = p.orientationSessionsDone.findIndex(d=>!d);
      if(idx !== -1) p.orientationSessionsDone[idx] = true;
      else if(p.orientationExam && !p.orientationExamDone) p.orientationExamDone = true;
    } else if(track === 'program'){
      const idx = p.programSessionsDone.findIndex(d=>!d);
      if(idx !== -1) p.programSessionsDone[idx] = true;
      else if(p.programExam && !p.programExamDone) p.programExamDone = true;
    }
    await Store.set(PROGRESS_KEY, p);
    return p;
  }

  return { render, selectNode, runNodeAction, compute, renderLearningFlags, returnAfterCompletion, setCameFromCert, getLedger, completeNextStep };
})();

