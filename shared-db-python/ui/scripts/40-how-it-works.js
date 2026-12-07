window.HowItWorks = (function(){
  const GUIDES = {
    'dough-sheeter': {
      title:'Dough Sheeter', dept:'Bakery', icon:'🥖', tag:'Machine', lastUpdate:'Jun 2026', videoCaption:'2 min walkthrough · Dough Sheeter',
      sections:[
        { name:'Turn On', timeLabel:'When Use', by:'Baker', steps:[
          'Set dough sheeter thickness to number 4.',
          'Make sure the machine is dry inside and out.',
          'Turn on machine at 10:30am (make sure it is plugged in).',
        ]},
        { name:'Operate', timeLabel:null, by:'Baker', steps:[
          'Follow the prep guide for items using the dough sheeter: Naan, Bolanee, and Ice Cream Waffle.',
        ], notes:'Follow food safety procedures when using the machine.' },
        { name:'Turn Off', timeLabel:'After Use', by:'Baker', steps:[
          'Turn off after each use.',
        ]},
        { name:'Cleaning', timeLabel:'At Closing', by:'Baker', steps:[
          'Turn off the dough sheeter (red button for OFF, green for ON).',
          'Loosen the roller thickness adjuster when needed for cleaning.',
          'Brush off remaining flour from the machine surfaces. Open the upper roller cover to clean inside when necessary.',
          'Use a scraper or metal spatula to remove flour and debris.',
          'Clean the outer parts, including the bottom and legs, with a semi-dry cleaning cloth.',
          'Sanitize the outer parts, including the bottom and legs, with a semi-dry sanitizing cloth.',
        ], notes:'Make sure the machine is unplugged first. Know how to secure the roller cover back to its original setup afterward. Never scratch the rollers, and never let water reach the rollers or the inside of the machine.' },
      ],
      ppe:'Gloves', materials:'Wet and dry cloth / Scraper',
    },
    'clean-toilet': {
      title:'Cleaning a Toilet', dept:'Housekeeping', icon:'🚻', tag:'Task', lastUpdate:'Jun 2026', videoCaption:'90 sec walkthrough · Toilet Cleaning',
      sections:[
        { name:'Prepare', timeLabel:'Before You Start', by:'Housekeeper', steps:[
          'Put on gloves, and eye protection if using strong chemicals.',
          'Place a wet-floor sign at the entrance.',
          'Knock and announce before entering an occupied-looking restroom.',
          'Gather supplies: bowl cleaner, disinfectant, toilet brush, microfiber cloths, and a separate cloth for the floor.',
        ]},
        { name:'Flush &amp; Apply', timeLabel:null, by:'Housekeeper', steps:[
          'Flush the toilet with the lid up to clear the bowl.',
          'Apply bowl cleaner under the rim so it coats the inside as it runs down.',
          'Let the cleaner sit for the time stated on the product label — usually 3–5 minutes — before scrubbing.',
        ]},
        { name:'Scrub &amp; Disinfect', timeLabel:null, by:'Housekeeper', steps:[
          'Scrub the inside of the bowl with the toilet brush, working from under the rim down to the water line.',
          'Wipe the seat, lid, and hinges with disinfectant, working top to bottom.',
          'Wipe the tank, flush handle, and outside of the bowl, including the base.',
          'Finish with the door handle and light switch — among the most-touched points in the room.',
        ], notes:'Always work top to bottom and clean to dirty — seat before base, bowl before floor — so you never spread residue onto a surface you already cleaned.' },
        { name:'Floor &amp; Restock', timeLabel:'To Finish', by:'Housekeeper', steps:[
          'Mop the floor around the toilet, including behind the base, with a fresh solution — never the water used on the bowl.',
          'Check and refill toilet paper, soap, and paper towels.',
          'Remove the wet-floor sign only once the floor is fully dry.',
          'Remove gloves and wash your hands before moving to the next room.',
        ]},
      ],
      ppe:'Gloves, eye protection', materials:'Bowl cleaner, disinfectant, toilet brush, microfiber cloths',
    },
  };
  const DEPTS = ['All','Bakery','Kitchen','Front of House','Housekeeping'];

  let currentGuide = null;
  let activeDept = 'All';

  function renderDeptRow(){
    const el = document.getElementById('hiw-dept-row');
    if(!el) return;
    el.innerHTML = DEPTS.map(d=>`<div class="hiw-dept-pill ${d===activeDept?'active':''}" onclick="HowItWorks.setDept('${d}')">${d}</div>`).join('');
  }
  function setDept(d){ activeDept = d; renderDeptRow(); renderGrid(); }

  function renderGrid(){
    const el = document.getElementById('hiw-grid');
    if(!el) return;
    const q = (document.getElementById('hiw-search').value || '').toLowerCase().trim();
    const entries = Object.entries(GUIDES).filter(([id,g])=>{
      if(activeDept !== 'All' && g.dept !== activeDept) return false;
      if(q && !g.title.toLowerCase().includes(q)) return false;
      return true;
    });
    if(!entries.length){ el.innerHTML = '<div class="hiw-empty">No guides match yet — check back soon.</div>'; return; }
    el.innerHTML = entries.map(([id,g])=>`
      <div class="hiw-card" onclick="HowItWorks.openGuide('${id}')">
        <div class="hiw-card-img"><span class="hiw-card-tag">${g.tag}</span>${g.icon}</div>
        <div class="hiw-card-body"><b>${g.title}</b><span>${g.dept} · Updated ${g.lastUpdate}</span></div>
      </div>`).join('');
  }

  function filter(){ renderGrid(); }

  function guideUrl(id){
    try { return location.origin + location.pathname + '#training/howitworks/' + id; }
    catch(e){ return '#training/howitworks/' + id; }
  }

  function openGuide(id){
    currentGuide = id;
    const g = GUIDES[id];
    document.getElementById('hiw-state-landing').classList.remove('active');
    document.getElementById('hiw-state-detail').classList.add('active');
    document.getElementById('hiw-detail-mount').innerHTML = `
      <div class="hiw-hero">
        <div class="hiw-hero-top">
          <div class="hiw-hero-ic">${g.icon}</div>
          <div><div class="hiw-hero-tag">${g.tag} · ${g.dept}</div><h2>${g.title}</h2></div>
        </div>
        <div class="hiw-hero-meta">Last updated ${g.lastUpdate}</div>
      </div>

      <div class="hiw-video" onclick="App.stub('Playing: ${g.videoCaption}')">
        <div class="hiw-video-stage"><div class="hiw-video-play">▶</div></div>
        <div class="hiw-video-cap">${g.videoCaption}</div>
      </div>

      <div id="hiw-sections">${g.sections.map((s,i)=>renderSection(s,i)).join('')}</div>

      <div class="hiw-foot-strip">
        <div class="hiw-foot-chip"><span class="ic">🧤</span><div><b>PPE</b><span>${g.ppe}</span></div></div>
        <div class="hiw-foot-chip"><span class="ic">🧽</span><div><b>Materials</b><span>${g.materials}</span></div></div>
      </div>

      <div class="hiw-qr-card">
        <div class="hiw-qr-box" id="hiw-qr-box"></div>
        <div class="hiw-qr-txt">
          <b>Scan for instant access</b>
          <span>Print this and post it by the machine — scanning it opens straight to this guide, no searching required.</span>
          <div class="hiw-qr-actions">
            <button class="hiw-qr-btn" onclick="GuideQR.download('${id}','${g.title.replace(/'/g,"")}')">⬇ Download</button>
            <button class="hiw-qr-btn ghost" onclick="GuideQR.print('${id}','${g.title.replace(/'/g,"")}')">🖨 Print</button>
          </div>
        </div>
      </div>`;
    GuideQR.render('hiw-qr-box', guideUrl(id), 108);
    try { history.replaceState(null, '', '#training/howitworks/' + id); } catch(e){}
    document.getElementById('app-main').scrollTo({top:0, behavior:'smooth'});
  }

  function renderSection(s, i){
    return `<div class="hiw-sect ${i===0?'open':''}" id="hiw-sect-${i}">
      <div class="hiw-sect-head" onclick="HowItWorks.toggleSection(${i})">
        <div class="hiw-sect-num">${i+1}</div>
        <div class="hiw-sect-head-txt"><b>${s.name}</b>${s.timeLabel?`<span>${s.timeLabel}</span>`:''}</div>
        <div class="hiw-sect-by">${s.by}</div>
        <div class="hiw-sect-chev">▾</div>
      </div>
      <div class="hiw-sect-body">
        ${s.steps.map((st,j)=>`<div class="hiw-step"><div class="hiw-step-n">${j+1}</div><div class="hiw-step-txt">${st}</div></div>`).join('')}
        ${s.notes?`<div class="hiw-notes"><b>Notes</b>${s.notes}</div>`:''}
      </div>
    </div>`;
  }

  function toggleSection(i){
    document.getElementById('hiw-sect-'+i).classList.toggle('open');
  }

  function backToLanding(){
    document.getElementById('hiw-state-detail').classList.remove('active');
    document.getElementById('hiw-state-landing').classList.add('active');
    currentGuide = null;
  }

  // "+ Add New" on the front-end landing page — jumps straight to the real
  // admin builder (Settings > Upload Central > How It Works Builder),
  // same pattern used elsewhere in the app for cross-linking into Settings.
  function openBuilder(){
    App.switchView('settings');
    const catEl = document.querySelector('#view-settings .cat-item[data-cat="upload"]');
    if(catEl) Settings.selectCategory(catEl, 'upload');
    Settings.switchSub('hiwbuilder');
  }

  // Guides published from Settings → Upload Central → How It Works Builder
  // land here — same list, same landing page, same detail template.
  function addGuide(id, guide){
    GUIDES[id] = guide;
    Store.set('howitworks_custom_guides', Object.fromEntries(
      Object.entries(GUIDES).filter(([k])=>customIds.has(k) || k===id)
    ));
    customIds.add(id);
    renderGrid();
  }
  function getGuideList(){
    return Object.entries(GUIDES).map(([id,g])=>({ id, title:g.title, dept:g.dept, tag:g.tag, sectionCount:g.sections.length, lastUpdate:g.lastUpdate }));
  }
  function getGuide(id){
    return GUIDES[id] ? { ...GUIDES[id] } : null;
  }
  const customIds = new Set();
  async function loadCustomGuides(){
    const saved = await Store.get('howitworks_custom_guides');
    if(saved){ Object.entries(saved).forEach(([id,g])=>{ GUIDES[id]=g; customIds.add(id); }); renderGrid(); }
  }
  loadCustomGuides();

  renderDeptRow();
  renderGrid();

  return { setDept, filter, openGuide, toggleSection, backToLanding, addGuide, getGuideList, getGuide, guideUrl, openBuilder };
})();

