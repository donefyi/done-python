/* =====================================================================
   WIKI HELP — a persistent, page-aware help button. Knows which Wiki
   article matches whatever page you're currently on (including which
   Settings sub-page, since Settings is nested two levels deep) and
   opens that article directly when clicked. Hides itself on any page
   that has no matching article rather than guessing.
   ===================================================================== */
window.WikiHelp = (function(){
  const PAGE_MAP = {
    home: 'home-overview', feed: 'my-feed', settings: 'settings-overview',
    brand: 'brand-admin', training: 'training-overview', verification: 'live-verification',
    livetraining: 'live-training', briefing: 'daily-briefing', checklists: 'checklists',
    cert: 'certification-journey', hadachat: 'had-a-chat-log', flag: 'flag-session',
  };
  const SETTINGS_SUB_MAP = {
    deptprograms: 'dept-programs', deptprogramslist: 'dept-programs',
    orientprograms: 'orientation-setup', orientsessions: 'orientation-setup',
    certtemplates: 'certificate-templates', adduser: 'adding-users',
  };
  let currentArticleId = null;

  function ensureButton(){
    if(document.getElementById('wiki-help-fab')) return;
    const el = document.createElement('div');
    el.id = 'wiki-help-fab';
    el.innerHTML = `
      <span class="wh-label">Get help with this page</span>
      <button class="wh-btn" onclick="WikiHelp.open()" aria-label="Wiki help for this page" title="Wiki help for this page">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9.25"/><path d="M9.3 9.5a2.7 2.7 0 1 1 3.9 2.42c-.86.44-1.2 1-1.2 1.83v.35"/><circle cx="12" cy="17" r="0.6" fill="currentColor" stroke="none"/></svg>
      </button>`;
    document.body.appendChild(el);
  }

  function setArticle(id){
    ensureButton();
    currentArticleId = id;
    const fab = document.getElementById('wiki-help-fab');
    if(fab) fab.classList.toggle('show', !!id);
  }

  function currentSettingsSub(){
    const active = document.querySelector('#view-settings .set-view.active');
    return active ? active.id.replace('set-view-','') : null;
  }

  // Called from App.switchView(name) every time the top-level page changes.
  function onViewChange(name){
    if(name === 'wiki'){ setArticle(null); return; } // no help bubble while already inside the Wiki itself
    if(name === 'settings'){ setArticle(SETTINGS_SUB_MAP[currentSettingsSub()] || PAGE_MAP.settings); return; }
    setArticle(PAGE_MAP[name] || null);
  }

  // Called from Settings.switchSub(name) every time the settings sub-page changes.
  function onSettingsSubChange(subName){
    const sv = document.getElementById('view-settings');
    if(!sv || !sv.classList.contains('active')) return; // ignore if Settings isn't even the visible page
    setArticle(SETTINGS_SUB_MAP[subName] || PAGE_MAP.settings);
  }

  function open(){
    const id = currentArticleId; // capture first — switching to 'wiki' below clears currentArticleId via onViewChange
    if(!id) return;
    App.switchView('wiki');
    if(window.Wiki) Wiki.openArticle(id);
  }

  // Set the correct initial state for whatever view is already active
  // on page load (covers a plain load, a hash deep-link, and a refresh).
  ensureButton();
  const initialView = document.querySelector('.app-view.active');
  if(initialView) onViewChange(initialView.id.replace('view-',''));

  return { onViewChange, onSettingsSubChange, open };
})();

