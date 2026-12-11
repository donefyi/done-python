/* =====================================================================
   APP SHELL — view switching + stub nav
   ===================================================================== */
window.App = (function(){
  let toastTimer = null;
  const VALID_VIEWS = [...window.AcademyViews];
  const sessionForm = document.getElementById('done-logout');
  const hasLocation = Boolean(sessionForm?.dataset.locationKey);
  const startView = sessionForm?.dataset.startView;
  const isMenuPage = Boolean(startView && location.pathname === sessionForm.dataset.menuUrl);
  const isFeedPage = Boolean(startView && location.pathname === sessionForm.dataset.feedUrl);
  const isCertPage = Boolean(startView && location.pathname === sessionForm.dataset.certUrl);
  const isChecklistPage = Boolean(startView && location.pathname === sessionForm.dataset.checklistsUrl);
  const isHadachatPage = Boolean(startView && location.pathname === sessionForm.dataset.hadachatUrl);
  const isWikiPage = Boolean(startView && location.pathname === sessionForm.dataset.wikiUrl);
  if(startView && !VALID_VIEWS.includes(startView)) VALID_VIEWS.push(startView);
  let isRoutingFromHash = false; // guards against the hashchange listener re-triggering switchView in a loop

  // Tiny build stamp in the rail footer — Version, then a real HH/MM DD.MM.YY
  // timestamp computed live, not hardcoded, so it always reflects right now.
  (function stampVersion(){
    const el = document.getElementById('rail-version-stamp');
    if(!el) return;
    const d = new Date();
    const pad = n => String(n).padStart(2,'0');
    const stamp = `${pad(d.getHours())}/${pad(d.getMinutes())} ${pad(d.getDate())}.${pad(d.getMonth()+1)}.${String(d.getFullYear()).slice(-2)}`;
    el.textContent = 'Version 1.084 · ' + stamp;
  })();

  function openMgmtReport(){
    // Management Performance now lives inside Reports, not as its own view —
    // this takes any caller straight to that tab.
    switchView('settings');
    Settings.openCategory('reports');
    Reports.open('mgmt');
  }

  function switchView(name){
    if(!hasLocation) name = 'brand';
    if(name === 'wiki' && sessionForm?.dataset.wikiUrl && !isWikiPage){
      window.location.assign(sessionForm.dataset.wikiUrl);
      return;
    }
    if(name === 'flag' && sessionForm?.dataset.flagUrl && location.pathname !== sessionForm.dataset.flagUrl){
      window.location.assign(sessionForm.dataset.flagUrl);
      return;
    }
    if(name === 'hadachat' && sessionForm?.dataset.hadachatUrl && !isHadachatPage){
      window.location.assign(sessionForm.dataset.hadachatUrl);
      return;
    }
    if(name === 'feed' && sessionForm?.dataset.feedUrl && !isFeedPage){
      window.location.assign(sessionForm.dataset.feedUrl);
      return;
    }
    if(name === 'cert' && sessionForm?.dataset.certUrl && !isCertPage){
      window.location.assign(sessionForm.dataset.certUrl);
      return;
    }
    if(name === 'checklists' && sessionForm?.dataset.checklistsUrl && !isChecklistPage){
      window.location.assign(sessionForm.dataset.checklistsUrl);
      return;
    }
    const target = document.getElementById('view-'+name);
    if(!target) return;
    if(name === 'settings' && !target.classList.contains('active') && window.Settings){
      Settings.openCategory('general');
    }
    document.querySelectorAll('.app-view').forEach(view=>{
      view.classList.toggle('active', view === target);
      view.hidden = view !== target;
    });
    document.documentElement.removeAttribute('data-academy-routing');
    document.querySelectorAll('.rail-btn').forEach(b=>b.classList.remove('active'));
    const railView = name === 'orientation' ? 'training' : name;
    const railBtn = document.querySelector('.rail-btn[data-rail="'+railView+'"]');
    if(railBtn) railBtn.classList.add('active');
    const anchor = (isFeedPage && name === 'feed' && location.hash.startsWith('#feed-post-')
      || isWikiPage && name === 'wiki' && location.hash === '#wiki-discussion')
      ? document.getElementById(location.hash.slice(1)) : null;
    if(anchor) anchor.scrollIntoView();
    else document.getElementById('app-main').scrollTo({top:0, behavior:'smooth'});

    // keep the URL in sync so every page is a real, shareable, bookmarkable link —
    // e.g. yourfile.html#training — without needing a server or a page reload.
    // Wrapped in try/catch because sandboxed embeds (like an about:srcdoc iframe,
    // which is how this renders inside the Claude.ai artifact preview) throw a
    // SecurityError on pushState — that's fine, it just means URL-sync is skipped
    // there; the actual view-switching above already happened regardless.
    if(!isRoutingFromHash && target){
      const newHash = anchor ? location.hash : (isMenuPage || isFeedPage || isCertPage || isChecklistPage || isHadachatPage || isWikiPage) && name === startView ? '' : '#' + name;
      if(location.hash !== newHash){
        try { history.pushState(null, '', newHash || location.pathname + location.search); }
        catch(e){ /* sandboxed context — no URL to sync, harmless */ }
      }
    }
    if(window.WikiHelp) WikiHelp.onViewChange(name);
    if(name === 'livetraining' && window.LiveTraining) LiveTraining.renderCalendar();
    if(name === 'training' && window.Training && Training.renderMyLearningLists) Training.renderMyLearningLists();
  }

  function routeFromHash(){
    if(!hasLocation){
      switchView('brand');
      return;
    }
    const raw = location.hash.replace('#', '');
    const [name, ...rest] = (raw || (isMenuPage || isFeedPage || isCertPage || isChecklistPage || isHadachatPage || isWikiPage ? startView : '')).split('/');
    if(name === 'wiki' && sessionForm?.dataset.wikiUrl && !isWikiPage){
      window.location.replace(sessionForm.dataset.wikiUrl);
      return;
    }
    if(name === 'hadachat' && sessionForm?.dataset.hadachatUrl && !isHadachatPage){
      window.location.replace(sessionForm.dataset.hadachatUrl);
      return;
    }
    if(name === 'feed' && sessionForm?.dataset.feedUrl && !isFeedPage){
      window.location.replace(sessionForm.dataset.feedUrl);
      return;
    }
    if(name === 'cert' && sessionForm?.dataset.certUrl && !isCertPage){
      window.location.replace(sessionForm.dataset.certUrl);
      return;
    }
    if(name === 'checklists' && sessionForm?.dataset.checklistsUrl && !isChecklistPage){
      window.location.replace(sessionForm.dataset.checklistsUrl);
      return;
    }
    if(name === 'jobdesc' && sessionForm?.dataset.jobUrl && location.pathname !== sessionForm.dataset.jobUrl){
      window.location.replace(sessionForm.dataset.jobUrl);
      return;
    }
    if(name === 'training' && ['vision', 'mvv', 'who-we-are'].includes(rest[0]) && sessionForm?.dataset.mvvUrl){
      window.location.replace(sessionForm.dataset.mvvUrl);
      return;
    }
    if(VALID_VIEWS.includes(name)){
      isRoutingFromHash = true;
      switchView(name);
      isRoutingFromHash = false;
      // Deep link support — this is what a scanned QR code lands on:
      // #training/howitworks/{guideId} opens straight to that one guide.
      if(name === 'training' && rest[0] === 'howitworks' && rest[1] && window.Training && window.HowItWorks){
        Training.open('howitworks');
        HowItWorks.openGuide(rest[1]);
      }
      // Deep link support for scanned Instant Quiz QR codes:
      // #livetraining/quiz/{quizId} opens straight into that quiz.
      if(name === 'livetraining' && rest[0] === 'quiz' && rest[1] && window.LiveTraining && window.InstantQuiz){
        LiveTraining.open('instantquiz');
        InstantQuiz.openPlayerFromHash(rest[1]);
      }
    }
  }
  window.addEventListener('hashchange', routeFromHash);
  window.addEventListener('popstate', routeFromHash);
  // Deferred to the next tick so every module below this point (Training,
  // HowItWorks, etc.) has finished defining itself first — otherwise a
  // fresh page load straight into a deep link like #training/howitworks/x
  // (exactly what scanning a QR code does) would switch views correctly
  // but silently fail to open the specific guide, since those modules
  // wouldn't exist yet at this point in a synchronous top-to-bottom parse.
  if(!hasLocation) setTimeout(()=> switchView('brand'), 0);
  else if(location.hash && VALID_VIEWS.includes(location.hash.slice(1).split('/')[0])) setTimeout(routeFromHash, 0);
  else setTimeout(()=> switchView(startView || 'home'), 0);

  function stub(label){
    const t = document.getElementById('app-toast');
    t.innerHTML = '<b>'+label+'</b> isn\'t wired up in this prototype yet.';
    t.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(()=>t.classList.remove('show'), 2600);
  }
  function toast(label){
    const t = document.getElementById('app-toast');
    t.innerHTML = label;
    t.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(()=>t.classList.remove('show'), 2600);
  }
  return { switchView, stub, toast, openMgmtReport };
})();

