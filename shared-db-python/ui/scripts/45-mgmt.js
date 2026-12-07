/* =====================================================================
   MANAGEMENT PERFORMANCE module
   ===================================================================== */
window.Mgmt = (function(){
  const root = () => document.getElementById('rp-view-mgmt');

  // ---- Tabs ----
  root().querySelectorAll('.mp-tab').forEach(t=>{
    t.addEventListener('click', ()=>{
      root().querySelectorAll('.mp-tab').forEach(x=>x.classList.remove('active'));
      root().querySelectorAll('.mp-panel').forEach(x=>x.classList.remove('active'));
      t.classList.add('active');
      root().querySelector('#panel-'+t.dataset.tab).classList.add('active');
    });
  });

  // ---- Weighting settings builder (reused inline + inside modal) ----
  let FIELDS = [
    {key:'commend', label:'Commendations / month', info:'Recognitions logged for this team, per month.', custom:false},
    {key:'ideas', label:'Ideas / month', info:'Improvement ideas submitted, per month.', custom:false},
    {key:'flag', label:'Flag / month', info:'Issues flagged and resolved, per month.', custom:false},
    {key:'chat', label:'Had a chat / month', info:'1:1 check-ins logged, per month.', custom:false},
    {key:'briefing', label:'Daily briefings / month', info:'Team briefings run, per month.', custom:false},
    {key:'live', label:'Live training sessions / month', info:'In-person or live virtual sessions run.', custom:false},
    {key:'newsess', label:'New sessions / month', info:'New training sessions created, per month.', custom:false},
    {key:'iq', label:'Instant Quizzes completed / month', info:'Instant Quiz attempts completed by this team, per month — logged automatically from Live Training.', custom:false},
  ];
  let customSeq = 0;

  function persistCustomFields(){
    Store.set('weighting_custom_fields', FIELDS.filter(f=>f.custom));
  }

  function toggleAddMeasurable(idPrefix){
    const row = document.getElementById(idPrefix+'-new-measurable-row');
    if(!row) return;
    const showing = row.style.display !== 'none';
    row.style.display = showing ? 'none' : '';
    if(!showing){ document.getElementById(idPrefix+'-new-measurable-name').value = ''; document.getElementById(idPrefix+'-new-measurable-name').focus(); }
  }
  function submitCustomField(idPrefix){
    const nameEl = document.getElementById(idPrefix+'-new-measurable-name');
    const label = nameEl.value.trim();
    if(!label){ App.stub('Give this measurable a name first'); return; }
    customSeq++;
    FIELDS.push({ key:'custom'+customSeq, label, info:'Custom measurable — added by Admin/HR.', custom:true });
    persistCustomFields();
    buildSettings(document.getElementById('mgmt-settings-wrapper'), 'mgi');
    const modalMount = document.getElementById('mgmt-modal-mount');
    if(modalMount && modalMount.innerHTML) buildSettings(modalMount, 'mgm');
    App.toast('✓ "'+label+'" added to Weighting Settings');
  }

  function removeCustomField(key){
    const f = FIELDS.find(x=>x.key===key);
    if(!f) return;
    FIELDS = FIELDS.filter(x=>x.key!==key);
    persistCustomFields();
    buildSettings(document.getElementById('mgmt-settings-wrapper'), 'mgi');
    const modalMount = document.getElementById('mgmt-modal-mount');
    if(modalMount && modalMount.innerHTML) buildSettings(modalMount, 'mgm');
    DeleteLog.softDelete('Weighting Settings — measurable', f.label, f.info, ()=>{
      FIELDS.push(f);
      persistCustomFields();
      buildSettings(document.getElementById('mgmt-settings-wrapper'), 'mgi');
      const mm = document.getElementById('mgmt-modal-mount');
      if(mm && mm.innerHTML) buildSettings(mm, 'mgm');
    });
  }

  async function loadCustomFields(){
    const saved = await Store.get('weighting_custom_fields');
    if(saved && saved.length){
      FIELDS = FIELDS.concat(saved);
      customSeq = saved.length;
      buildSettings(document.getElementById('mgmt-settings-wrapper'), 'mgi');
    }
  }

  function buildSettings(mount, idPrefix){
    mount.innerHTML = `
      <div class="settings-grid">
        <div class="card settings-card">
          <div class="head"><h2>Settings for department head</h2><span class="headcount">10 users in this department</span></div>
          <p class="desc">Set the weight Total Certified % carries yourself — it's no longer locked at 50%. Whatever's left splits across the activities below, in proportion to the monthly target you set for each.</p>
          <div class="field-row">
            <div class="field-label">Total Certified % <span class="info" title="Target % of the department that must hold current certification.">i</span></div>
            <div class="field-input"><input type="number" id="${idPrefix}-certified" value="100" min="0" max="100"></div>
            <div class="weight-input"><input type="number" id="${idPrefix}-certified-weight" value="50" min="0" max="100"><span>%</span></div>
          </div>
          ${FIELDS.filter(f=>f.key!=='live').map(f=>`
          <div class="field-row">
            <div class="field-label">${f.label} <span class="info" title="${f.info}">i</span>${f.custom ? ` <span class="ra-mini danger" style="display:inline-flex; vertical-align:middle; margin-left:4px; cursor:pointer;" onclick="Mgmt.removeCustomField('${f.key}')" title="Remove this measurable">🗑</span>` : ''}</div>
            <div class="field-input"><input type="number" id="${idPrefix}-${f.key}" value="1" min="0"></div>
            <div class="weight-pct" id="${idPrefix}-${f.key}-pct">—</div>
          </div>`).join('')}
          <div style="margin:10px 0 4px;"><button class="tp-mini-btn" onclick="Mgmt.toggleAddMeasurable('${idPrefix}')">+ Add measurable</button> <span style="font-size:11px; color:var(--ink-400,#a39a89); margin-left:8px;">Custom measurables — visible to Admin &amp; HR</span></div>
          <div id="${idPrefix}-new-measurable-row" style="display:none; margin:6px 0 10px;">
            <input type="text" class="field-input" id="${idPrefix}-new-measurable-name" placeholder='e.g. "Upsells logged / month"' style="max-width:280px; display:inline-block;" onkeydown="if(event.key==='Enter') Mgmt.submitCustomField('${idPrefix}');">
            <button class="tp-mini-btn" onclick="Mgmt.submitCustomField('${idPrefix}')">Add</button>
            <button class="tp-mini-btn" onclick="Mgmt.toggleAddMeasurable('${idPrefix}')" style="background:var(--cream-100,#f4efe4); color:var(--ink-600,#5a5348);">Cancel</button>
          </div>
          <div class="field-row" style="align-items:flex-start;">
            <div class="field-label">Live training sessions / month <span class="info" title="In-person or live virtual sessions run.">i</span></div>
            <div class="radio-pair">
              <div class="radio-line"><input type="radio" name="${idPrefix}-livemode" id="${idPrefix}-mode-live" checked><label for="${idPrefix}-mode-live">Sessions</label>
                <input type="number" id="${idPrefix}-live" value="1" min="0" style="width:70px; margin-left:auto; padding:6px 8px; border-radius:8px; border:1px solid var(--line); font-family:'IBM Plex Mono',monospace;"></div>
              <div class="or-div">— OR —</div>
              <div class="radio-line"><input type="radio" name="${idPrefix}-livemode" id="${idPrefix}-mode-hours"><label for="${idPrefix}-mode-hours">Live hours / user</label>
                <input type="number" id="${idPrefix}-hours" value="0" min="0" disabled style="width:70px; margin-left:auto; padding:6px 8px; border-radius:8px; border:1px solid var(--line); font-family:'IBM Plex Mono',monospace;"></div>
            </div>
            <div class="weight-pct" id="${idPrefix}-live-pct">—</div>
          </div>
          <div class="settings-actions">
            <button class="btn ghost" onclick="Mgmt.closeModal()">Cancel</button>
            <button class="btn gold" onclick="Mgmt.closeModal()">Save settings</button>
          </div>
        </div>
        <div class="card summary-card">
          <h3>Performance Weightage Summary</h3>
          <div class="always" id="${idPrefix}-summary-sub">Certification weight is set by you — everything else splits the rest</div>
          <div class="bar-row"><div class="top"><span>Total Certified %</span><b id="${idPrefix}-certified-bar-pct">50%</b></div><div class="bar-track"><div class="bar-fill fixed" id="${idPrefix}-certified-bar" style="width:50%"></div></div></div>
          ${FIELDS.map(f=>`
          <div class="bar-row"><div class="top"><span>${f.label}</span><b id="${idPrefix}-${f.key}-bar-pct">—</b></div><div class="bar-track"><div class="bar-fill" id="${idPrefix}-${f.key}-bar" style="width:0%"></div></div></div>`).join('')}
          <div class="sum-total"><span>Total allocated</span><b>100%</b></div>
        </div>
      </div>
    `;

    function recalc(){
      const vals = {};
      FIELDS.filter(f=>f.key!=='live').forEach(f=>{
        vals[f.key] = Math.max(0, parseFloat(document.getElementById(`${idPrefix}-${f.key}`).value) || 0);
      });
      const liveMode = document.getElementById(`${idPrefix}-mode-live`).checked ? 'live' : 'hours';
      vals.live = liveMode === 'live' ? Math.max(0, parseFloat(document.getElementById(`${idPrefix}-live`).value) || 0) : 0;
      vals.hours = liveMode === 'hours' ? Math.max(0, parseFloat(document.getElementById(`${idPrefix}-hours`).value) || 0) : 0;
      document.getElementById(`${idPrefix}-live`).disabled = liveMode !== 'live';
      document.getElementById(`${idPrefix}-hours`).disabled = liveMode !== 'hours';

      const certifiedWeightInput = document.getElementById(`${idPrefix}-certified-weight`);
      let certifiedWeight = Math.max(0, Math.min(100, parseFloat(certifiedWeightInput.value) || 0));
      certifiedWeightInput.value = certifiedWeight;
      const remainingPool = 100 - certifiedWeight;

      document.getElementById(`${idPrefix}-certified-bar-pct`).textContent = certifiedWeight.toFixed(1).replace(/\.0$/,'')+'%';
      document.getElementById(`${idPrefix}-certified-bar`).style.width = certifiedWeight+'%';
      document.getElementById(`${idPrefix}-summary-sub`).textContent =
        `Certification carries ${certifiedWeight.toFixed(0)}% · the remaining ${remainingPool.toFixed(0)}% splits across activity below`;

      const activeLiveVal = liveMode === 'live' ? vals.live : vals.hours;
      const total = FIELDS.reduce((sum,f)=> sum + (f.key==='live' ? activeLiveVal : (vals[f.key]||0)), 0);

      FIELDS.forEach(f=>{
        let raw = (f.key === 'live') ? activeLiveVal : vals[f.key];
        const pct = total > 0 ? (raw/total)*remainingPool : 0;
        const pctLabel = total > 0 ? pct.toFixed(1)+'%' : '0%';
        const pctEl = document.getElementById(`${idPrefix}-${f.key}-pct`);
        if(pctEl) pctEl.textContent = pctLabel;
        const barPctEl = document.getElementById(`${idPrefix}-${f.key}-bar-pct`);
        if(barPctEl) barPctEl.textContent = pctLabel;
        const barEl = document.getElementById(`${idPrefix}-${f.key}-bar`);
        if(barEl) barEl.style.width = (total>0 ? pct : 0)+'%';
      });
    }

    mount.querySelectorAll('input[type=number], input[type=radio]').forEach(inp=>{
      inp.addEventListener('input', recalc);
      inp.addEventListener('change', recalc);
    });
    recalc();
  }

  buildSettings(document.getElementById('mgmt-settings-wrapper'), 'mgi');
  loadCustomFields();

  function openModal(){
    const backdrop = document.getElementById('mgmt-modal-backdrop');
    const mount = document.getElementById('mgmt-modal-mount');
    buildSettings(mount, 'mgm');
    backdrop.classList.add('open');
  }
  function closeModal(){ document.getElementById('mgmt-modal-backdrop').classList.remove('open'); }
  document.getElementById('mgmt-modal-backdrop').addEventListener('click', (e)=>{
    if(e.target.id === 'mgmt-modal-backdrop') closeModal();
  });

  // ---- Contribution Value Index ----
  const CVI_USERS = [
    { name:'Mark Dickinson', role:'Main Admin · whole location',        attainment:68,  rawVolume:90 },
    { name:'John Witlow',    role:'Manager · Front of House & Back of House', attainment:68, rawVolume:59 },
    { name:'Herman Hodge',  role:'Department Head · Administration', attainment:100, rawVolume:24 },
    { name:'Sally Rowe',    role:'Department Head · Front of House', attainment:69,  rawVolume:88 },
    { name:'Peter Cowan',   role:'Supervisor · Front of House',       attainment:82,  rawVolume:54 },
    { name:'Harry Lime',    role:'HR · Front of House',               attainment:69,  rawVolume:61 },
    { name:'Peter Row',     role:'Department Head · Front Desk',      attainment:82,  rawVolume:45 },
    { name:'Gary Howe',     role:'Supervisor · Front Desk',           attainment:82,  rawVolume:40 },
    { name:'Fred Flintstone', role:'HR · Administration',             attainment:100, rawVolume:30 },
    { name:'Nigel Glover',  role:'Supervisor · Back of House',        attainment:54,  rawVolume:22 },
    { name:'Michale Powers',role:'Department Head · Back of House',   attainment:22,  rawVolume:14 },
  ];

  function computeCVI(users){
    const vols = users.map(u=>u.rawVolume);
    const min = Math.min(...vols), max = Math.max(...vols), range = (max-min) || 1;
    return users.map(u=>{
      const volumePercentile = 5 + ((u.rawVolume - min) / range) * 95;
      const cvi = Math.sqrt((u.attainment/100) * (volumePercentile/100)) * 100;
      return { ...u, volumePercentile, cvi };
    });
  }
  function tierOf(cvi){ return cvi>=75 ? 'green' : (cvi>=45 ? 'amber' : 'red'); }
  function tierLabel(cvi){ return cvi>=75 ? 'Elite Contributor' : (cvi>=45 ? 'Solid Contributor' : 'Needs Volume'); }
  function tierColorVar(cvi){ return cvi>=75 ? 'var(--success-600)' : (cvi>=45 ? 'var(--warning-600)' : 'var(--danger-600)'); }

  const cviData = computeCVI(CVI_USERS);

  function renderCviChart(){
    const W = 900, H = 480, pad = 56;
    const x = v => pad + (v/100) * (W - pad*2);
    const y = v => (H - pad) - (v/100) * (H - pad*2);
    let dots = '';
    cviData.forEach(u=>{
      const r = 8 + (u.cvi/100)*14;
      dots += `<g class="cvi-dot"><circle cx="${x(u.attainment)}" cy="${y(u.volumePercentile)}" r="${r}" fill="${tierColorVar(u.cvi)}" fill-opacity="0.85" stroke="#fff" stroke-width="2"></circle><text class="cvi-name-label" x="${x(u.attainment)}" y="${y(u.volumePercentile) - r - 8}" text-anchor="middle">${u.name.split(' ')[0]} ${u.name.split(' ')[1]?.charAt(0)||''}.</text></g>`;
    });
    const svg = `<svg viewBox="0 0 ${W} ${H}" style="width:100%; height:auto; display:block;">
      <rect x="${pad}" y="${pad}" width="${(W-pad*2)/2}" height="${(H-pad*2)/2}" fill="#F4E9D4" opacity="0.35"></rect>
      <rect x="${pad+(W-pad*2)/2}" y="${pad}" width="${(W-pad*2)/2}" height="${(H-pad*2)/2}" fill="#E1F0E7" opacity="0.45"></rect>
      <rect x="${pad}" y="${pad+(H-pad*2)/2}" width="${(W-pad*2)/2}" height="${(H-pad*2)/2}" fill="#F8E4E2" opacity="0.4"></rect>
      <rect x="${pad+(W-pad*2)/2}" y="${pad+(H-pad*2)/2}" width="${(W-pad*2)/2}" height="${(H-pad*2)/2}" fill="#FBF0DA" opacity="0.45"></rect>
      <line x1="${pad}" y1="${H-pad}" x2="${W-pad}" y2="${H-pad}" stroke="#E6DECB" stroke-width="1.5"></line>
      <line x1="${pad}" y1="${pad}" x2="${pad}" y2="${H-pad}" stroke="#E6DECB" stroke-width="1.5"></line>
      <line x1="${pad+(W-pad*2)/2}" y1="${pad}" x2="${pad+(W-pad*2)/2}" y2="${H-pad}" stroke="#E6DECB" stroke-width="1" stroke-dasharray="3 4"></line>
      <line x1="${pad}" y1="${pad+(H-pad*2)/2}" x2="${W-pad}" y2="${pad+(H-pad*2)/2}" stroke="#E6DECB" stroke-width="1" stroke-dasharray="3 4"></line>
      <text class="cvi-quad-label" x="${pad+14}" y="${pad+22}">Heavy lifters, behind target</text>
      <text class="cvi-quad-label" x="${W-pad-14}" y="${pad+22}" text-anchor="end">Elite contributors</text>
      <text class="cvi-quad-label" x="${pad+14}" y="${H-pad-12}">Needs support</text>
      <text class="cvi-quad-label" x="${W-pad-14}" y="${H-pad-12}" text-anchor="end">Efficient, but light</text>
      <text class="cvi-axis-label" x="${W/2}" y="${H-14}" text-anchor="middle">TARGET ATTAINMENT %  →</text>
      <text class="cvi-axis-label" x="18" y="${H/2}" text-anchor="middle" transform="rotate(-90 18 ${H/2})">CONTRIBUTION VOLUME PERCENTILE  →</text>
      ${dots}
    </svg>`;
    document.getElementById('cvi-chart-mount').innerHTML = svg;
  }

  function renderCviTable(){
    const byAttainment = [...cviData].sort((a,b)=> b.attainment - a.attainment || b.rawVolume - a.rawVolume);
    const attainmentRank = {}; byAttainment.forEach((u,i)=> attainmentRank[u.name] = i+1);
    const byCvi = [...cviData].sort((a,b)=> b.cvi - a.cvi);
    let rows = '';
    byCvi.forEach((u,i)=>{
      const oldRank = attainmentRank[u.name];
      const newRank = i+1;
      const delta = oldRank - newRank;
      const pillClass = delta > 0 ? 'up' : (delta < 0 ? 'down' : 'same');
      const pillText = delta > 0 ? `↑ ${delta}` : (delta < 0 ? `↓ ${Math.abs(delta)}` : '—');
      rows += `<tr><td class="num">#${newRank}</td><td class="name">${u.name}<span class="role">${u.role}</span></td><td class="num">${u.attainment}%</td><td class="num">${u.rawVolume} pts</td><td class="num">${u.volumePercentile.toFixed(0)}th pct.</td><td class="num" style="color:${tierColorVar(u.cvi)}; font-weight:700;">${u.cvi.toFixed(1)}</td><td><span class="tier-chip ${tierOf(u.cvi)}">${tierLabel(u.cvi)}</span></td><td><span class="rank-pill ${pillClass}">${pillText} vs. attainment rank</span></td></tr>`;
    });
    document.getElementById('cvi-table-mount').innerHTML = `<table class="cvi-table"><thead><tr><th>CVI rank</th><th>Team member</th><th>Attainment</th><th>Raw volume</th><th>Volume percentile</th><th>CVI</th><th>Tier</th><th>Rank shift</th></tr></thead><tbody>${rows}</tbody></table>`;
  }

  function ringSvg(attainment, volumePercentile){
    const r1 = 58, r2 = 45, c1 = 2*Math.PI*r1, c2 = 2*Math.PI*r2;
    return `<svg viewBox="0 0 140 140" width="140" height="140">
      <circle cx="70" cy="70" r="${r1}" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="8"></circle>
      <circle cx="70" cy="70" r="${r1}" fill="none" stroke="var(--gold-300)" stroke-width="8" stroke-linecap="round" stroke-dasharray="${c1}" stroke-dashoffset="${c1 - (attainment/100)*c1}" transform="rotate(-90 70 70)"></circle>
      <circle cx="70" cy="70" r="${r2}" fill="none" stroke="rgba(255,255,255,0.10)" stroke-width="8"></circle>
      <circle cx="70" cy="70" r="${r2}" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round" stroke-dasharray="${c2}" stroke-dashoffset="${c2 - (volumePercentile/100)*c2}" transform="rotate(-90 70 70)"></circle>
    </svg>`;
  }

  function renderCviBadges(){
    const sally = cviData.find(u=>u.name==='Sally Rowe');
    const herman = cviData.find(u=>u.name==='Herman Hodge');
    const wrap = document.getElementById('cvi-badge-mount');
    [sally, herman].forEach(u=>{
      const el = document.createElement('div');
      el.className = 'cvi-badge';
      el.innerHTML = `
        <div class="cvi-ring-wrap">${ringSvg(u.attainment, u.volumePercentile)}<div class="cvi-center"><b>${u.cvi.toFixed(0)}</b><span>CVI</span></div></div>
        <div class="bname">${u.name}</div>
        <div class="brole">${u.role}</div>
        <div class="btier" style="background:${tierColorVar(u.cvi)}; color:#0A1F3A;">${tierLabel(u.cvi)}</div>
        <div class="breakdown"><div><b>${u.attainment}%</b>&nbsp;Attainment <span style="opacity:.6">(gold ring)</span></div><div style="text-align:right;"><b>${u.volumePercentile.toFixed(0)}th</b>&nbsp;Volume pct. <span style="opacity:.6">(white ring)</span></div></div>`;
      wrap.appendChild(el);
    });
  }

  function miniRingSvg(attainment, volumePercentile, size){
    const r1 = size*0.42, r2 = size*0.30, c1 = 2*Math.PI*r1, c2 = 2*Math.PI*r2, cx = size/2, cy = size/2;
    return `<svg class="mini-ring" viewBox="0 0 ${size} ${size}" width="${size}" height="${size}">
      <circle cx="${cx}" cy="${cy}" r="${r1}" fill="none" stroke="var(--cream-100)" stroke-width="4"></circle>
      <circle cx="${cx}" cy="${cy}" r="${r1}" fill="none" stroke="var(--gold-500)" stroke-width="4" stroke-linecap="round" stroke-dasharray="${c1}" stroke-dashoffset="${c1 - (attainment/100)*c1}" transform="rotate(-90 ${cx} ${cy})"></circle>
      <circle cx="${cx}" cy="${cy}" r="${r2}" fill="none" stroke="var(--cream-100)" stroke-width="4"></circle>
      <circle cx="${cx}" cy="${cy}" r="${r2}" fill="none" stroke="var(--navy-600)" stroke-width="4" stroke-linecap="round" stroke-dasharray="${c2}" stroke-dashoffset="${c2 - (volumePercentile/100)*c2}" transform="rotate(-90 ${cx} ${cy})"></circle>
    </svg>`;
  }

  function renderHierarchyCviBadges(){
    root().querySelectorAll('#panel-hierarchy [data-user]').forEach(card=>{
      const name = card.getAttribute('data-user');
      const u = cviData.find(x=>x.name===name);
      if(!u) return;
      const scoreRow = card.querySelector(':scope > .score-row, :scope > .manager-head > .score-row');
      if(!scoreRow) return;
      const cviRow = document.createElement('div');
      cviRow.className = 'score-row-cvi';
      cviRow.innerHTML = `${miniRingSvg(u.attainment, u.volumePercentile, 34)}<div><div class="mini-cvi-num" style="color:${tierColorVar(u.cvi)}">${u.cvi.toFixed(0)} CVI</div><span class="mini-cvi-tier">${tierLabel(u.cvi)}</span></div>`;
      scoreRow.insertAdjacentElement('afterend', cviRow);
    });
  }

  const cviToggle = document.getElementById('cvi-toggle');
  if(cviToggle){
    cviToggle.addEventListener('change', ()=>{
      document.getElementById('panel-hierarchy').classList.toggle('cvi-mode', cviToggle.checked);
      document.getElementById('vs-label-left').classList.toggle('on', !cviToggle.checked);
      document.getElementById('vs-label-right').classList.toggle('on', cviToggle.checked);
    });
  }

  renderCviChart();
  renderCviTable();
  renderCviBadges();
  renderHierarchyCviBadges();

  return { openModal, closeModal, toggleAddMeasurable, submitCustomField, removeCustomField };
})();

