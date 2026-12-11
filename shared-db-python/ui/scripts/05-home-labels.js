window.HomeLabels = (function(){
  const DEFAULTS = {
    welcome:   { t:'Welcome to Done',                          s:'3 training sessions' },
    onboarding:{ t:'Onboarding Checklist',                     s:'5 training sessions' },
    orient:    { t:'Your personalized learning program',       s:'8 training sessions · An amazing experience' },
    menu:      { t:'Our Menu — the best stuff on earth',       s:'21 sections' },
    advanced:  { t:'Advanced Programs — keep on learning',     s:'134 training sessions' },
    vision:    { t:'Who we are — our amazing emerging culture' },
    handbook:  { t:'Handbook' },
    franchise: { t:'Franchise Manuals',                        s:'16 files to read and accept' },
    jobdesc:   { t:'Job description' }
  };
  let current = {};
  Object.keys(DEFAULTS).forEach(k=> current[k] = { ...DEFAULTS[k] });

  function setTitle(key, val){
    current[key].t = val;
    const el = document.getElementById('home-t-'+key);
    if(el) el.textContent = val.trim() || DEFAULTS[key].t;
  }
  function setSub(key, val){
    if(!('s' in current[key])) return;
    current[key].s = val;
    const el = document.getElementById('home-s-'+key);
    if(el) el.textContent = val.trim() || DEFAULTS[key].s;
  }

  function fillForm(){
    Object.keys(DEFAULTS).forEach(key=>{
      const tEl = document.getElementById('hl-t-'+key);
      if(tEl) tEl.value = current[key].t;
      if('s' in DEFAULTS[key]){
        const sEl = document.getElementById('hl-s-'+key);
        if(sEl) sEl.value = current[key].s;
      }
    });
  }

  async function save(){
    await Store.set('homeLabels', current);
    const note = document.getElementById('hl-saved-note');
    if(note){
      note.textContent = '✓ Saved — Home updates instantly for every user';
      setTimeout(()=>{ if(note) note.textContent = ''; }, 3500);
    }
    App.stub('Home section titles saved');
  }

  async function reset(){
    Object.keys(DEFAULTS).forEach(k=> current[k] = { ...DEFAULTS[k] });
    Object.keys(DEFAULTS).forEach(key=>{
      setTitle(key, DEFAULTS[key].t);
      if('s' in DEFAULTS[key]) setSub(key, DEFAULTS[key].s);
    });
    fillForm();
    await Store.set('homeLabels', current);
    App.stub('Reset to the default Home section titles');
  }

  async function loadSaved(){
    const saved = await Store.get('homeLabels');
    if(!saved) { fillForm(); return; }
    Object.keys(DEFAULTS).forEach(key=>{
      if(saved[key]){
        current[key] = { ...current[key], ...saved[key] };
        setTitle(key, current[key].t);
        if('s' in DEFAULTS[key] && current[key].s) setSub(key, current[key].s);
      }
    });
    fillForm();
  }
  loadSaved();

  return { setTitle, setSub, save, reset, refreshSettings: fillForm };
})();

/* =====================================================================
   LOG GATE — Settings / Log is restricted to the Admin user type only.
   Any other role attempting to open Activity Log, Login Log, or
   Deleted Items is stopped here and must authenticate as Admin first.
   Unlocks once per session; closing the app or reloading re-locks it.
   ===================================================================== */
/* =====================================================================
   PLATFORM AUTH — one Admin username/password for the whole platform.
   LogGate, FranchiseGate, and the front-end Franchise Manuals viewer
   all check against this single pair, so there's exactly one login
   to remember — not a different password per protected area.
   ===================================================================== */
