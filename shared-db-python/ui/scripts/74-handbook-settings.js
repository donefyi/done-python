/* =====================================================================
   HANDBOOK SETTINGS — Settings / General / Employee Handbook. This is
   the real link between the admin config page and the front-end
   viewer: file facts, welcome description, sidebar visibility, and
   the Important Documents list all live here and get pushed to
   #train-handbook (and the Home page card) by applyToFrontend().
   ===================================================================== */
window.HandbookSettings = (function(){
  let data = {
    fileName: 'Employee_Handbook_2026.pdf',
    fileSize: '4.2 MB',
    pages: 42,
    version: 'v3',
    updated: 'Jan 2026',
    uploadedBy: 'Mihaela Straton',
    sidebarVisible: true,
    welcomeDesc: 'Our Handbook description'
  };
  let docs = [
    { id:'hd1', name:'Uniform & Grooming Standards', type:'Images', assign:'4 departments · 5 programs · 13 users' },
    { id:'hd2', name:'Walk-down Checklist', type:'PDF', assign:'1 department · 1 program · 2 users' }
  ];
  let docSeq = 2;
  let stagedDocFileName = '';

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
  function persist(){ Store.set('handbook_settings', data); Store.set('handbook_docs', docs); }

  // ---------- push admin data onto the real front-end elements ----------
  function applyToFrontend(){
    const set = (id, val)=>{ const el = document.getElementById(id); if(el) el.textContent = val; };
    set('hb-doc-filename', data.fileName);
    set('hb-doc-meta', 'Uploaded by ' + data.uploadedBy);
    set('hb-fact-size', data.fileSize);
    set('hb-fact-pages', data.pages);
    set('hb-fact-version', data.version);
    set('hb-fact-updated', data.updated);

    const welcomeEl = document.getElementById('hb-welcome-desc');
    if(welcomeEl){
      if(data.welcomeDesc.trim()){ welcomeEl.textContent = data.welcomeDesc; welcomeEl.style.display = ''; }
      else welcomeEl.style.display = 'none';
    }

    const homeCard = document.getElementById('home-card-handbook');
    if(homeCard) homeCard.style.display = data.sidebarVisible ? '' : 'none';

    renderFrontendDocs();
  }

  function renderFrontendDocs(){
    const card = document.getElementById('hb-fe-doc-card');
    const list = document.getElementById('hb-doc-list');
    if(!list) return;
    if(card) card.style.display = docs.length ? '' : 'none';
    list.innerHTML = docs.map(d=>`<div class="hb-fe-doc-row"><span class="hb-fe-doc-ic">${d.type==='PDF'?'📄':'🖼'}</span><div><b>${esc(d.name)}</b><span>${esc(d.assign)}</span></div></div>`).join('')
      || '<div class="hb-fe-doc-empty">No additional documents yet.</div>';
  }

  // ---------- admin-side render (same data, so add/delete here IS the front end) ----------
  function renderAdminDocs(){
    const el = document.getElementById('hbset-doc-list');
    if(!el) return;
    el.innerHTML = docs.map(d=>`
      <div class="hb-doc-row">
        <div class="doc-icon">${d.type==='PDF'?'PDF':'IMG'}</div>
        <div style="flex:1;"><div class="hb-doc-title">${esc(d.name)}</div><div class="hb-doc-meta">${esc(d.assign)}</div></div>
        <span class="hb-doc-tag">${esc(d.type)}</span>
        <div class="row-actions"><div class="ra-mini">✎</div>${deleteIconHtml(d.id)}</div>
      </div>`).join('') || '<div style="padding:14px; text-align:center; color:var(--ink-400); font-size:12.5px;">No documents added yet.</div>';
  }

  function deleteIconHtml(id){
    if(CurrentUser.isAdmin()){
      return `<div class="ra-mini danger" onclick="HandbookSettings.removeDoc('${id}')" title="Delete">🗑</div>`;
    }
    return `<div class="ra-mini" style="opacity:0.35; cursor:not-allowed;" onclick="App.stub('Contact admin to delete')" title="Contact admin to delete">🗑</div>`;
  }

  function renderDocs(){ renderAdminDocs(); renderFrontendDocs(); }

  // ---------- file replace ----------
  function setFile(file){
    if(!file) return;
    data.fileName = file.name;
    data.fileSize = (file.size/1024/1024).toFixed(1) + ' MB';
    data.updated = new Date().toLocaleDateString('en-US', { month:'short', year:'numeric' });
    const el = document.getElementById('hbset-filename');
    if(el) el.textContent = file.name;
  }
  function saveFile(notify){
    persist();
    applyToFrontend();
    const note = document.getElementById('hbset-file-note');
    if(note){ note.textContent = notify ? '✓ Saved — all users notified' : '✓ Saved — live on the front end'; setTimeout(()=>{ if(note) note.textContent=''; }, 3500); }
  }

  // ---------- access & introduction ----------
  function saveAccessCard(){
    const toggle = document.getElementById('hbset-sidebar-toggle');
    const welcome = document.getElementById('hbset-welcome');
    data.sidebarVisible = toggle ? toggle.checked : true;
    data.welcomeDesc = welcome ? welcome.value : '';
    persist();
    applyToFrontend();
    const note = document.getElementById('hbset-access-note');
    if(note){ note.textContent = '✓ Saved — live on the front end'; setTimeout(()=>{ if(note) note.textContent=''; }, 3500); }
  }

  // ---------- important documents ----------
  function stageDocFile(file){
    if(!file) return;
    stagedDocFileName = file.name;
    const note = document.getElementById('hbset-doc-file-note');
    if(note) note.textContent = file.name;
  }
  function addDoc(notify){
    const nameInput = document.getElementById('hbset-doc-name');
    const name = (nameInput ? nameInput.value.trim() : '') || stagedDocFileName;
    if(!name){ App.stub('Give the document a name or choose a file first'); return; }
    const type = document.getElementById('hbset-doctype-pdf').checked ? 'PDF' : 'Images';
    const mode = document.getElementById('hbset-assign-dept').checked ? 'dept' : document.getElementById('hbset-assign-prog').checked ? 'prog' : 'user';
    const target = document.getElementById('hbset-assign-'+mode+'-sel').value;
    const assign = (mode==='dept' ? '1 department — ' : mode==='prog' ? '1 program — ' : '1 user — ') + target;

    docSeq++;
    docs.unshift({ id:'hd'+docSeq, name, type, assign });
    persist();
    renderDocs();

    if(nameInput) nameInput.value = '';
    stagedDocFileName = '';
    const fileNote = document.getElementById('hbset-doc-file-note');
    if(fileNote) fileNote.textContent = '';
    document.getElementById('hbset-add-form').classList.remove('open');
    App.stub(notify ? '"'+name+'" added — all users notified' : '"'+name+'" added to Important documents');
  }
  function removeDoc(id){
    const d = docs.find(x=>x.id===id);
    docs = docs.filter(x=>x.id!==id);
    persist();
    renderDocs();
    if(d) DeleteLog.softDelete('Important Documents', d.name, 'Handbook', ()=>{ docs.unshift(d); persist(); renderDocs(); });
  }

  async function load(){
    const d = await Store.get('handbook_settings');
    if(d) data = { ...data, ...d };
    const dd = await Store.get('handbook_docs');
    if(dd){ docs = dd; docSeq = docs.length; }

    const filenameEl = document.getElementById('hbset-filename');
    if(filenameEl) filenameEl.textContent = data.fileName;
    const metaEl = document.getElementById('hbset-meta');
    if(metaEl) metaEl.textContent = 'Uploaded by ' + data.uploadedBy + ' · Global location';
    const sizeEl = document.getElementById('hbset-fact-size'); if(sizeEl) sizeEl.textContent = data.fileSize;
    const pagesEl = document.getElementById('hbset-fact-pages'); if(pagesEl) pagesEl.textContent = data.pages;
    const versionEl = document.getElementById('hbset-fact-version'); if(versionEl) versionEl.textContent = data.version;
    const updatedEl = document.getElementById('hbset-fact-updated'); if(updatedEl) updatedEl.textContent = data.updated;
    const toggleEl = document.getElementById('hbset-sidebar-toggle'); if(toggleEl) toggleEl.checked = data.sidebarVisible;
    const welcomeEl = document.getElementById('hbset-welcome'); if(welcomeEl) welcomeEl.value = data.welcomeDesc;

    renderDocs();
    applyToFrontend();
  }
  load();

  return { setFile, saveFile, saveAccessCard, stageDocFile, addDoc, removeDoc, applyToFrontend, refreshSettings: load };
})();

