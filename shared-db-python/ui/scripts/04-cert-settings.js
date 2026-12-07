/* =====================================================================
   CERT SETTINGS — Settings / Customize Certificate. Handles the demo
   certificate's logo/signature preview, up to 3 signatories (each with
   a real uploaded signature image or a "Signed by hand" blank line),
   and inline editing of the certificate template list.
   ===================================================================== */
window.CertSettings = (function(){
  let showSignatures = true;
  let signatories = [
    { id:'s1', name:'Mark Dickinson', title:'Founder & CEO', signature:null, byHand:false },
  ];
  let templates = [
    { id:'t1', name:'Standard Completion', usedBy:'My Learning, Live Training', status:'default' },
    { id:'t2', name:'Advanced Programs', usedBy:'Advanced Programs tracks', status:'active' },
    { id:'t3', name:'Accreditation', usedBy:'Accreditation exam', status:'draft' },
  ];
  let seq = 1, editingId = null;

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  /* ---------- Logo (auto-synced from Template Settings) ---------- */
  function syncLogo(dataUrl){
    const wrap = document.getElementById('cert-demo-logo');
    if(!wrap) return;
    if(dataUrl){
      wrap.innerHTML = `<img src="${dataUrl}" alt="Brand logo" style="width:40px; height:40px; object-fit:contain;">`;
    } else {
      wrap.innerHTML = `<svg width="40" height="46" viewBox="0 0 88 96"><circle cx="44" cy="40" r="34" fill="#15335C" stroke="#E3CFA0" stroke-width="4"/><path d="M30 40l9 9 20-20" stroke="#E3CFA0" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" fill="none"/><path d="M28 66 L20 92 L44 82 L68 92 L60 66 Z" fill="#0A1F3A"/></svg>`;
    }
  }
  async function loadLogo(){
    const theme = await Store.get('theme');
    if(theme && theme.logo) syncLogo(theme.logo);
  }

  /* ---------- Signatories ---------- */
  function renderSignaturePreview(){
    const el = document.getElementById('cert-demo-signatures');
    if(!el) return;
    if(!showSignatures || !signatories.length){ el.innerHTML = ''; return; }
    el.innerHTML = signatories.map(s => `
      <div style="text-align:center; min-width:110px;">
        ${s.byHand
          ? '<div style="width:90px; height:26px; border-bottom:1px solid rgba(255,255,255,0.5); margin:0 auto 6px;"></div>'
          : (s.signature
              ? `<img src="${s.signature}" alt="Signature" style="height:26px; object-fit:contain; margin-bottom:6px;">`
              : '<div style="width:90px; height:26px; border-bottom:1px solid rgba(255,255,255,0.3); margin:0 auto 6px;"></div>')}
        <div style="font-size:10.5px; font-weight:600; color:#fff;">${esc(s.name)||'—'}</div>
        <div style="font-size:8.5px; color:rgba(255,255,255,0.55); text-transform:uppercase; letter-spacing:.04em;">${esc(s.title)||'—'}</div>
      </div>`).join('');
  }

  function renderSignatories(){
    const el = document.getElementById('cf-signatory-list');
    if(!el) return;
    el.innerHTML = signatories.map((s,i) => `
      <div class="hb-doc-row" style="align-items:flex-start; flex-wrap:wrap;">
        <div class="doc-icon">✍️</div>
        <div style="flex:1; min-width:260px;">
          <div style="display:flex; gap:10px; flex-wrap:wrap; margin-bottom:8px;">
            <div class="tp-field-group" style="flex:1; min-width:160px; margin-bottom:0;"><span class="tp-field-label">Name</span><input class="tp-field-input" type="text" value="${esc(s.name)}" oninput="CertSettings.setSigField(${i},'name',this.value)"></div>
            <div class="tp-field-group" style="flex:1; min-width:160px; margin-bottom:0;"><span class="tp-field-label">Title</span><input class="tp-field-input" type="text" value="${esc(s.title)}" oninput="CertSettings.setSigField(${i},'title',this.value)"></div>
          </div>
          <label style="font-size:12.5px; display:flex; align-items:center; gap:8px; margin-bottom:8px;">
            <input type="checkbox" ${s.byHand?'checked':''} onchange="CertSettings.toggleByHand(${i}, this.checked)"> Signed by hand — leaves a blank line instead of a digital signature
          </label>
          <div style="${s.byHand?'opacity:0.4; pointer-events:none;':''}">
            <input type="file" accept="image/*" id="cf-sig-file-${i}" style="display:none;" onchange="CertSettings.handleSigUpload(event, ${i})">
            <button class="tp-mini-btn" onclick="document.getElementById('cf-sig-file-${i}').click()">${s.signature ? 'Replace signature image' : 'Upload signature image'}</button>
            ${s.signature ? `<img src="${s.signature}" alt="Signature preview" style="height:22px; vertical-align:middle; margin-left:8px;">` : ''}
          </div>
        </div>
        <div class="row-actions"><div class="ra-mini danger" onclick="CertSettings.removeSignatory(${i})">🗑</div></div>
      </div>`).join('') || '<div style="padding:14px; text-align:center; color:var(--ink-400); font-size:12.5px;">No signatories yet.</div>';

    const addBtn = document.getElementById('cf-add-signatory-btn');
    if(addBtn) addBtn.style.display = signatories.length >= 3 ? 'none' : 'inline-flex';

    renderSignaturePreview();
  }

  function toggleMaster(val){
    showSignatures = val;
    persist();
    renderSignaturePreview();
  }
  function addSignatory(){
    if(signatories.length >= 3){ App.stub('Maximum of 3 signatories'); return; }
    seq++;
    signatories.push({ id:'s'+seq, name:'', title:'', signature:null, byHand:false });
    renderSignatories();
    persist();
  }
  function setSigField(i, key, val){
    if(signatories[i]){ signatories[i][key] = val; persist(); renderSignaturePreview(); }
  }
  function toggleByHand(i, val){
    if(signatories[i]){ signatories[i].byHand = val; renderSignatories(); persist(); }
  }
  function handleSigUpload(evt, i){
    const file = evt.target.files && evt.target.files[0];
    if(!file || !signatories[i]) return;
    const reader = new FileReader();
    reader.onload = ()=>{ signatories[i].signature = reader.result; renderSignatories(); persist(); };
    reader.readAsDataURL(file);
  }
  function removeSignatory(i){
    const s = signatories[i];
    signatories.splice(i,1);
    renderSignatories();
    persist();
    if(s) DeleteLog.softDelete('Certificate — signatory', s.name || '(unnamed signatory)', s.title||'', ()=>{
      signatories.splice(i,0,s); renderSignatories(); persist();
    });
  }

  function persist(){ Store.set('cert_signatories', { showSignatures, signatories }); }
  async function loadSignatories(){
    const saved = await Store.get('cert_signatories');
    if(saved){
      showSignatures = saved.showSignatures;
      signatories = saved.signatories || signatories;
      seq = signatories.length;
      const master = document.getElementById('cf-sig-master');
      if(master) master.checked = showSignatures;
    }
    renderSignatories();
  }

  /* ---------- Templates ---------- */
  function renderTemplates(){
    const tbody = document.getElementById('cert-templates-tbody');
    if(!tbody) return;
    const pill = s => s==='default' ? '<span class="set-status-pill ok">🟢 Default</span>' : s==='active' ? '<span class="set-status-pill ok">🟢 Active</span>' : '<span class="set-status-pill warn">🟡 Draft</span>';
    tbody.innerHTML = templates.map(t => `<tr>
      <td><b>${esc(t.name)}</b></td><td>${esc(t.usedBy)}</td><td>${pill(t.status)}</td>
      <td><div class="row-actions"><div class="ra-mini" onclick="CertSettings.editTemplate('${t.id}')" title="Edit">✎</div><div class="ra-mini danger" onclick="CertSettings.removeTemplate('${t.id}')" title="Delete">🗑</div></div></td>
    </tr>`).join('');
  }

  function editTemplate(id){
    editingId = id;
    const t = templates.find(x=>x.id===id);
    const el = document.getElementById('cert-template-editor');
    if(!t || !el) return;
    el.classList.add('open');
    el.innerHTML = `
      <div style="display:flex; gap:14px; flex-wrap:wrap; align-items:flex-end;">
        <div class="tp-field-group" style="margin-bottom:0;"><span class="tp-field-label">Template name</span><input class="tp-field-input" type="text" id="cte-name" value="${esc(t.name)}"></div>
        <div class="tp-field-group" style="margin-bottom:0; flex:1; min-width:220px;"><span class="tp-field-label">Used by</span><input class="tp-field-input" type="text" id="cte-usedby" value="${esc(t.usedBy)}"></div>
        <div class="tp-field-group" style="margin-bottom:0;"><span class="tp-field-label">Status</span>
          <select class="op-select" id="cte-status" style="max-width:140px;">
            <option value="default" ${t.status==='default'?'selected':''}>Default</option>
            <option value="active" ${t.status==='active'?'selected':''}>Active</option>
            <option value="draft" ${t.status==='draft'?'selected':''}>Draft</option>
          </select>
        </div>
      </div>
      <p style="font-size:11px; color:var(--ink-400,#a39a89); margin:10px 0;">Logo and colors pull from Template Settings. Fields shown and signatories are set once above and apply to every template.</p>
      <div style="display:flex; gap:10px;">
        <button class="tp-save-btn" style="width:auto; padding:11px 20px;" onclick="CertSettings.saveTemplate()">Save template</button>
        <button class="tp-reset-btn" style="width:auto; padding:11px 20px;" onclick="CertSettings.closeEditor()">Cancel</button>
      </div>`;
    el.scrollIntoView({behavior:'smooth', block:'nearest'});
  }
  function closeEditor(){
    editingId = null;
    const el = document.getElementById('cert-template-editor');
    if(el){ el.classList.remove('open'); el.innerHTML = ''; }
  }
  function saveTemplate(){
    const t = templates.find(x=>x.id===editingId);
    if(!t) return;
    t.name = document.getElementById('cte-name').value.trim() || t.name;
    t.usedBy = document.getElementById('cte-usedby').value.trim();
    t.status = document.getElementById('cte-status').value;
    renderTemplates();
    closeEditor();
    persistTemplates();
    App.stub('"'+t.name+'" template saved');
  }
  function removeTemplate(id){
    const t = templates.find(x=>x.id===id);
    templates = templates.filter(x=>x.id!==id);
    renderTemplates();
    persistTemplates();
    if(t) DeleteLog.softDelete('Certificate Template', t.name, t.usedBy, ()=>{
      templates.push(t); renderTemplates(); persistTemplates();
    });
  }
  function persistTemplates(){ Store.set('cert_templates', templates); }
  async function loadTemplates(){
    const saved = await Store.get('cert_templates');
    if(saved && saved.length) templates = saved;
    renderTemplates();
  }

  loadLogo();
  loadSignatories();
  loadTemplates();

  return { syncLogo, toggleMaster, addSignatory, setSigField, toggleByHand, handleSigUpload, removeSignatory,
    editTemplate, closeEditor, saveTemplate, removeTemplate };
})();

