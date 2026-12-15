window.Training = (function(){
  function switchTop(el, name){
    const session = document.getElementById('done-logout')?.dataset;
    if(name === 'handbook' && session?.locationKey && session.handbookUrl){
      window.location.assign(session.handbookUrl);
      return;
    }
    if(name === 'vision' && session?.locationKey && session.mvvUrl){
      window.location.assign(session.mvvUrl);
      return;
    }
    if(name === 'franchise' && session?.locationKey && session.manualsUrl){
      window.location.assign(session.manualsUrl);
      return;
    }
    if(name === 'accreditation' && session?.locationKey && session.accreditationUrl){
      window.location.assign(session.accreditationUrl);
      return;
    }
    if(name === 'advanced' && session?.locationKey && session.advancedUrl){
      window.location.assign(session.advancedUrl);
      return;
    }
    if(name === 'menu' && session?.locationKey && session.menuUrl){
      window.location.assign(session.menuUrl);
      return;
    }
    document.querySelectorAll('#view-training > .train-tabs .ttab').forEach(t=>t.classList.remove('active'));
    el.classList.add('active');
    document.querySelectorAll('#view-training > .train-view').forEach(v=>v.classList.remove('active'));
    document.getElementById('train-'+name).classList.add('active');
    if(name === 'menu' && window.MenuProduct) MenuProduct.render();
    if(name === 'advanced' && window.AdvancedProgramsView) AdvancedProgramsView.renderProgramList();
    if(name === 'howitworks') window.HowItWorks?.refresh();
  }
  function open(name){
    const btn = document.querySelector('#view-training > .train-tabs .ttab[data-tab="'+name+'"]');
    if(btn) switchTop(btn, name);
  }
  function goHome(name){
    const session = document.getElementById('done-logout')?.dataset;
    if(name === 'vision' && session?.locationKey && session.mvvUrl){
      window.location.assign(session.mvvUrl);
      return;
    }
    if((name === 'orient' || name === 'onboarding') && session?.locationKey && session.orientationUrl){
      window.location.assign(session.orientationUrl + (name === 'onboarding' ? '?track=onboarding' : ''));
      return;
    }
    App.switchView('training');
    open(name);
  }
  function switchOrient(el, name){
    document.querySelectorAll('#train-orient .view-tabs .ttab').forEach(t=>t.classList.remove('active'));
    el.classList.add('active');
    document.querySelectorAll('#train-orient .train-view').forEach(v=>v.classList.remove('active'));
    document.getElementById('orient-'+name).classList.add('active');
    document.getElementById('app-main').scrollTo({top:0, behavior:'smooth'});
  }

  let sessionTrack = 'orientation'; // which real sequence the session player is currently showing
  function esc(s){ return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  function sessionRowHtml(cfg){
    let statusHtml, pct, rowClass = '', clickAttr = '';
    if(cfg.done){ statusHtml = '<div class="lr-status done">Completed</div>'; pct = '100%'; }
    else if(cfg.isCurrent){
      statusHtml = '<div class="lr-status start">Start course</div>'; pct = '0%'; rowClass = 'current';
      clickAttr = `onclick="Training.openSession('${cfg.track}')" style="cursor:pointer;"`;
    } else { statusHtml = '<div class="lr-status locked">🔒 Locked</div>'; pct = '—'; }
    const icon = cfg.done
      ? '<svg viewBox="0 0 24 24" fill="none"><path d="M5 13l4 4L19 7" stroke="#E3CFA0" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>'
      : (cfg.isExam ? '📝' : '▶');
    return `<div class="list-row ${rowClass}" ${clickAttr}>
      <div class="lr-title"><div class="lr-icon">${icon}</div><div class="lr-text"><b>${esc(cfg.title)}</b></div></div>
      <div class="lr-pct">${pct}</div><div class="lr-date">—</div>${statusHtml}
    </div>`;
  }

  function renderSequenceCard(cfg){
    const total = cfg.sessionsDone.length + (cfg.examEnabled?1:0);
    const doneCount = cfg.sessionsDone.filter(Boolean).length + (cfg.examDone?1:0);
    const firstNotDoneIdx = cfg.sessionsDone.findIndex(d=>!d);
    const allSessionsDone = firstNotDoneIdx === -1;
    const pct = total ? Math.round(100*doneCount/total) : 0;
    const prefix = cfg.track === 'program' ? 'Program' : 'Orientation';

    const titleEl = document.getElementById(cfg.titleId);
    if(titleEl) titleEl.textContent = cfg.programName ? (prefix + ': ' + cfg.programName) : prefix;
    document.getElementById(cfg.bannerSubId).textContent = total + ' step' + (total===1?'':'s');
    document.getElementById(cfg.pctId).textContent = pct + '%';
    document.getElementById(cfg.barId).style.width = pct + '%';

    let rows = '';
    cfg.sessionsDone.forEach((done, i)=>{
      const isCurrent = i === firstNotDoneIdx;
      rows += sessionRowHtml({ title:(i+1)+'. Session '+(i+1), done, isCurrent, track:cfg.track });
    });
    if(cfg.examEnabled){
      const examIsCurrent = allSessionsDone && !cfg.examDone;
      rows += sessionRowHtml({ title:'Final Exam', done:cfg.examDone, isCurrent:examIsCurrent, track:cfg.track, isExam:true });
    }
    document.getElementById(cfg.containerId).innerHTML = rows;

    const btn = document.getElementById(cfg.resumeBtnId);
    if(doneCount >= total){
      document.getElementById(cfg.resumeSubId).textContent = 'All steps complete';
      btn.textContent = 'COMPLETE ✓'; btn.disabled = true;
    } else {
      document.getElementById(cfg.resumeSubId).textContent = allSessionsDone ? 'Final Exam' : ('Session '+(firstNotDoneIdx+1));
      btn.textContent = 'NEXT SESSION'; btn.disabled = false;
    }
  }

  function buildProgramSectionShell(title){
    return `
      <div class="banner-row">
        <div class="cover-banner"><div class="cb-mark">🏛</div><h3 id="ml-program-banner-title">Program</h3><span id="ml-program-banner-sub">···</span></div>
        <div class="card resume-card">
          <div>
            <div class="rc-top"><div><div class="resume-eyebrow">Resume class</div><h4>Program:</h4></div>
              <button class="next-btn" id="ml-program-resume-btn" onclick="Training.openSession('program')">NEXT SESSION</button></div>
            <div class="resume-sub" id="ml-program-resume-sub">···</div>
          </div>
          <div><div class="resume-status"><span class="status-dot"></span><span>In progress</span><b id="ml-program-pct">···</b></div>
            <div class="resume-bar"><i id="ml-program-bar" style="width:0%"></i></div></div>
        </div>
      </div>
      <div class="card list-card">
        <h3>${esc(title)} sessions</h3>
        <div class="list-headers"><span>Session</span><span>Progress</span><span>Date</span><span>Status</span></div>
        <div id="ml-program-list"></div>
      </div>`;
  }

  async function renderMyLearningLists(){
    if(!window.MyProgress) return;
    const p = await MyProgress.getLedger();

    renderSequenceCard({
      containerId:'ml-orient-list', bannerSubId:'ml-orient-banner-sub', resumeSubId:'ml-orient-resume-sub', titleId:'ml-orient-banner-title',
      resumeBtnId:'ml-orient-resume-btn', pctId:'ml-orient-pct', barId:'ml-orient-bar',
      programName:p.orientationProgram, sessionsDone:p.orientationSessionsDone,
      examEnabled:p.orientationExam, examDone:p.orientationExamDone, track:'orientation',
    });

    const progContainer = document.getElementById('my-learning-program');
    if(progContainer){
      if(p.programProgId){
        progContainer.innerHTML = buildProgramSectionShell(p.programTitle);
        progContainer.id = 'my-learning-program'; // preserved for the Certification scroll target
        renderSequenceCard({
          containerId:'ml-program-list', bannerSubId:'ml-program-banner-sub', resumeSubId:'ml-program-resume-sub', titleId:'ml-program-banner-title',
          resumeBtnId:'ml-program-resume-btn', pctId:'ml-program-pct', barId:'ml-program-bar',
          programName:p.programTitle, sessionsDone:p.programSessionsDone,
          examEnabled:p.programExam, examDone:p.programExamDone, track:'program',
        });
      } else {
        progContainer.innerHTML = '';
      }
    }
  }

  function openSession(track){
    sessionTrack = track;
    document.getElementById('sess-player-title').textContent = track === 'program' ? 'Program session' : 'Orientation session';
    const btn = document.getElementById('sess-player-complete-btn');
    const note = document.getElementById('sess-player-note');
    if(track === 'program'){
      btn.style.display = 'none';
      note.textContent = 'Program sessions are verified by your manager or through Live Training — this one will be marked complete once that happens, not by a button here.';
    } else {
      btn.style.display = '';
      note.textContent = 'This step unlocks the next one in sequence — nothing later in the list can be started until this is marked complete.';
    }
    switchOrient(document.getElementById('orient-tab-session'), 'session');
  }

  async function completeCurrentSession(){
    if(sessionTrack === 'program'){
      App.stub('Program sessions are verified by your manager or Live Training, not marked complete here');
      return;
    }
    await MyProgress.completeNextStep(sessionTrack);
    await renderMyLearningLists();
    switchOrient(document.getElementById('orient-tab-landing'), 'landing');
    App.stub('Marked complete — next step unlocked');
  }

  const SLIDES = [
    [['M','Management'],['D','Development'],['P','Program']],
    [['O','Our'],['V','Values'],['I','In Action']],
    [['B','Building'],['T','The'],['T','Team']]
  ];
  let slideIdx = 0;
  function navSlide(dir){
    slideIdx = (slideIdx + dir + SLIDES.length) % SLIDES.length;
    const wrap = document.getElementById('orient-slide-letters');
    const parts = SLIDES[slideIdx].map(([l,w])=>`<span class="L">${l}</span><span class="Lword">${w}</span>`).join('');
    wrap.innerHTML = parts + '<div class="author">Mark Dickinson</div>';
  }

  // ===== Dynamic tab ordering =====
  // Priority order for INCOMPLETE items — this is the sequence they appear
  // in until each is marked done, at which point it drops to the end.
  // Franchise Manuals sits outside this priority list entirely: it's
  // permission-gated (Corporate/HR/Manager/Dept. Head/Online-User in the
  // matrix), always trailing last when the current session has access.
  const PRIORITY = ['vision', 'handbook', 'onboarding', 'orient', 'menu'];
  const LABELS = {
    vision: 'Mission, Vision &amp; Values',
    handbook: 'Employee Handbook',
    onboarding: 'Onboarding Checklist',
    orient: 'My Learning',
    advanced: 'Advanced Programs',
    accreditation: 'Accreditation',
    howitworks: 'How It Works',
    menu: 'Menu / Product',
    franchise: 'Franchise Manuals'
  };

  let progress = { vision:false, handbook:false, onboarding:false, orient:false, menu:false };
  let franchiseAccess = true; // simulated permission for this demo session — see the toggle in Settings > User Types & Permissions
  let currentTab = 'orient';

  async function loadProgress(){
    const saved = await Store.get('training_progress');
    if(saved) progress = { ...progress, ...saved };
    const handbookState = await Store.get('handbook_accepted');
    if(handbookState && handbookState.accepted) progress.handbook = true;
    renderTabsBar();
  }

  function computeOrder(){
    const incomplete = PRIORITY.filter(k => !progress[k]);
    const complete = PRIORITY.filter(k => progress[k]);
    const order = [...incomplete, ...complete];
    // How It Works has no completion state — it's a reference library, not a
    // course — so it isn't part of the priority reorder. It just always sits
    // directly beside My Learning, wherever that currently is.
    const orientIdx = order.indexOf('orient');
    order.splice(orientIdx + 1, 0, 'advanced', 'accreditation', 'howitworks');
    if(franchiseAccess) order.push('franchise');
    return order;
  }

  function renderTabsBar(){
    const bar = document.getElementById('train-tabs-bar');
    if(!bar) return;
    const order = computeOrder();
    // if the currently-open tab lost access (franchise toggled off), fall back to the new first tab
    if(!order.includes(currentTab)) currentTab = order[0];
    const academySession = document.getElementById('done-logout')?.dataset;
    bar.innerHTML = order.map(key=>{
      const done = progress[key] ? ' <span class="ttab-done">✓</span>' : '';
      if(key === 'vision' && academySession?.locationKey && academySession.mvvUrl){
        const link = document.createElement('a');
        link.className = 'ttab';
        link.dataset.tab = key;
        link.href = academySession.mvvUrl;
        link.textContent = 'Who We Are';
        if(academySession.mvvAccepted === '1'){
          const check = document.createElement('span');
          check.className = 'ttab-done';
          check.textContent = ' ✓';
          check.setAttribute('aria-label', 'Accepted');
          link.append(check);
        }
        return link.outerHTML;
      }
      return `<button class="ttab ${key===currentTab?'active':''}" data-tab="${key}" onclick="Training.switchTop(this,'${key}')">${LABELS[key]}${done}</button>`;
    }).join('');
    // keep the visible train-view content in sync with whichever tab is actually marked active
    document.querySelectorAll('#view-training > .train-view').forEach(v=>v.classList.remove('active'));
    const activeView = document.getElementById('train-'+currentTab);
    if(activeView) activeView.classList.add('active');
  }

  // override switchTop to also track currentTab for re-renders triggered elsewhere (e.g. completing a step)
  const _switchTop = switchTop;
  function switchTopTracked(el, name){
    if((name === 'orient' || name === 'onboarding') && document.getElementById('done-logout')?.dataset.orientationUrl){
      goHome(name);
      return;
    }
    currentTab = name;
    _switchTop(el, name);
  }

  function markStepComplete(key){
    progress[key] = true;
    const btn = document.getElementById(key+'-complete-btn');
    if(btn){
      btn.textContent = '✓ Completed';
      btn.disabled = true;
      const row = btn.closest('.onb-complete-row');
      if(row) row.classList.add('done');
    }
    App.stub(LABELS[key].replace('&amp;','&') + ' marked complete — moved to the end of your list');
    renderTabsBar();
    Store.set('training_progress', progress);
  }

  function setFranchiseAccess(hasAccess){
    franchiseAccess = hasAccess;
    renderTabsBar();
    App.stub(hasAccess ? 'Franchise Manuals is now visible in Training' : 'Franchise Manuals hidden — this session has no access');
    Store.set('training_franchise_access', hasAccess);
  }

  async function loadFranchiseAccess(){
    const saved = await Store.get('training_franchise_access');
    if(saved !== null && saved !== undefined) franchiseAccess = saved;
    const toggle = document.getElementById('franchise-access-toggle');
    if(toggle) toggle.checked = franchiseAccess;
  }

  async function init(){
    await loadFranchiseAccess();
    await loadProgress();
    // reflect any already-completed steps in their own page's button state
    Object.keys(progress).forEach(key=>{
      if(!progress[key]) return;
      const btn = document.getElementById(key+'-complete-btn');
      if(btn){
        btn.textContent = '✓ Completed';
        btn.disabled = true;
        const row = btn.closest('.onb-complete-row');
        if(row) row.classList.add('done');
      }
    });
  }
  init();

  function viewCompletedSession(key){
    if(key === 'welcome'){
      document.getElementById('app-main').scrollTo({top:0, behavior:'smooth'});
      App.stub("You've already passed this — you're viewing it now");
    } else if(key === 'exam'){
      if(window.Quiz) Quiz.reviewPassed('First Exam', 'founders-welcome');
      else App.stub('Opening First Exam in review mode — you already passed this');
    }
  }

  function saveNotes(){
    const text = document.getElementById('orient-notes-text').value;
    Store.set('orient_notes', text);
    App.stub('Notes saved');
  }

  function shareSession(){ App.stub('Share link copied'); }

  function vote(el, dir){
    const row = el.parentElement;
    const up = row.querySelector('.vote-up');
    const down = row.querySelector('.vote-down');
    const target = dir === 'up' ? up : down;
    const already = target.dataset.voted === 'true';
    up.dataset.voted = down.dataset.voted = 'false';
    up.textContent = '👍 ' + (already && dir==='up' ? 8 : (dir==='up' ? 9 : 8));
    down.textContent = '👎 ' + (already && dir==='down' ? 0 : (dir==='down' ? 1 : 0));
    target.dataset.voted = already ? 'false' : 'true';
  }

  function viewResource(name){ App.stub('Opening ' + name); }

  function toggleAudio(el){
    const muted = el.textContent.includes('🔇');
    el.textContent = muted ? '🔊' : '🔇';
    App.stub(muted ? 'Audio unmuted' : 'Audio muted');
  }

  return { switchTop: switchTopTracked, open, goHome, switchOrient, navSlide, markStepComplete, setFranchiseAccess,
    renderMyLearningLists, openSession, completeCurrentSession,
    viewCompletedSession, saveNotes, shareSession, vote, viewResource, toggleAudio };
})();

