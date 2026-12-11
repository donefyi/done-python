/* =====================================================================
   FRANCHISE SETTINGS — the admin CRUD behind the password-gated
   Franchise Manuals front end. Manages folders, files, and the actual
   password Franchise.unlock() checks against.
   ===================================================================== */
window.FranchiseSettings = (function(){
  let folders = [
    { id:'f1', name:'Master Franchise Manual', parent:null },
    { id:'f2', name:'Finance Policy', parent:null },
    { id:'f3', name:'Policies & Procedures', parent:null },
    { id:'f4', name:'Accounting', parent:'f2' },
  ];
  let files = [
    { id:'d1', name:'Franchise_Agreement.pdf', folder:'f1', status:'approved' },
    { id:'d2', name:'Brand_Standards.docx', folder:'f1', status:'approved' },
    { id:'d3', name:'auto_created_001.jpg', folder:'f4', status:'pending' },
  ];
  let seq = 4;
  let currentFolderId = null; // null = root

  const ACCESS_OPTIONS = {
    person: ['Mark Dickinson','Raj Chouhan','Pragati Jogani','Hiren Kevadiya','Sally Rowe','Peter Cowan','Mihaela Straton'],
    role: ['Admin','Corporate','HR','Manager','Department Head','Supervisor','User','Online User'],
    department: ['Front of House','Kitchen & BOH','Administration','Human Resources','Business Development']
  };
  let accessMode = 'person';
  let grantedAccess = [ { mode:'role', value:'Admin' } ];
  let selectedPerson = '';
  let guardTimer = null;

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  // ---------- delete gating: Admin only, everyone else sees why not ----------
  function deleteIconHtml(kind, id){
    if(CurrentUser.isAdmin()){
      return `<div class="ra-mini danger" onclick="FranchiseSettings.guardedRemove('${kind}','${id}')" title="Delete">🗑</div>`;
    }
    return `<div class="ra-mini" style="opacity:0.35; cursor:not-allowed;" onclick="FranchiseSettings.guardedRemove('${kind}','${id}')" title="Contact admin to delete">🗑</div>`;
  }
  function guardedRemove(kind, id){
    if(!CurrentUser.isAdmin()){
      const note = document.getElementById('fs-guard-note');
      if(note){
        note.style.display = 'block';
        clearTimeout(guardTimer);
        guardTimer = setTimeout(()=>{ note.style.display = 'none'; }, 3000);
      }
      return;
    }
    if(kind === 'folder') removeFolder(id); else removeFile(id);
  }

  // ---------- navigation ----------
  function breadcrumbTrail(){
    const trail = [];
    let id = currentFolderId;
    while(id){
      const f = folders.find(x=>x.id===id);
      if(!f) break;
      trail.unshift(f);
      id = f.parent;
    }
    return trail;
  }
  function openFolder(id){
    currentFolderId = id;
    render();
  }

  function renderBreadcrumb(){
    const el = document.getElementById('fs-breadcrumb');
    if(!el) return;
    const trail = breadcrumbTrail();
    let html = `<span class="fs-crumb${currentFolderId===null?' current':''}" onclick="FranchiseSettings.openFolder(null)">🏠 Franchise Manuals</span>`;
    trail.forEach((f,i)=>{
      const isLast = i === trail.length - 1;
      html += ` <span class="fs-crumb-sep">/</span> <span class="fs-crumb${isLast?' current':''}" onclick="FranchiseSettings.openFolder('${f.id}')">${esc(f.name)}</span>`;
    });
    el.innerHTML = html;
  }

  function folderName(id){ const f = folders.find(x=>x.id===id); return f ? f.name : '—'; }

  function render(){
    const grid = document.getElementById('fs-folder-grid');
    if(grid){
      const subs = folders.filter(f=>f.parent === currentFolderId);
      grid.innerHTML = subs.map(f=>{
        const itemCount = folders.filter(x=>x.parent===f.id).length + files.filter(x=>x.folder===f.id).length;
        return `<div class="fs-folder-tile">
          <div class="fs-folder-tile-main" onclick="FranchiseSettings.openFolder('${f.id}')" title="${esc(f.name)}">
            <div class="fic">📁</div><span>${esc(f.name)}<span class="fs-folder-count">${itemCount} item(s)</span></span>
          </div>
          <div class="fs-folder-tile-actions">${deleteIconHtml('folder', f.id)}</div>
        </div>`;
      }).join('') || '<div class="fs-empty">No sub-folders here yet — use + New folder.</div>';
    }

    const tbody = document.getElementById('fs-file-tbody');
    if(tbody){
      const filesHere = files.filter(f=>f.folder === currentFolderId);
      tbody.innerHTML = filesHere.map(f=>`
        <tr>
          <td>📄 ${esc(f.name)}</td>
          <td><span class="set-status-pill ${f.status==='approved'?'ok':'warn'}" style="cursor:pointer;" onclick="FranchiseSettings.toggleStatus('${f.id}')">${f.status==='approved' ? '🟢 Approved' : '🟡 Pending — click to approve'}</span></td>
          <td><div class="row-actions">${deleteIconHtml('file', f.id)}</div></td>
        </tr>`).join('') || '<tr><td colspan="3" style="text-align:center; color:var(--ink-400); padding:16px;">No files in this folder yet.</td></tr>';
    }

    renderBreadcrumb();
  }

  // ---------- folders (Drive-style: live inline create, not a browser prompt) ----------
  function startNewFolder(){
    if(document.getElementById('fs-new-folder-input')) return;
    const grid = document.getElementById('fs-folder-grid');
    const wrap = document.createElement('div');
    wrap.className = 'fs-folder-tile fs-folder-tile-new';
    wrap.innerHTML = `<div class="fic">📁</div><input type="text" id="fs-new-folder-input" placeholder="Folder name">`;
    grid.prepend(wrap);
    const input = wrap.querySelector('input');
    input.focus();
    let settled = false;
    input.addEventListener('keydown', e=>{
      if(e.key === 'Enter'){ settled = true; confirmNewFolder(input.value); }
      if(e.key === 'Escape'){ settled = true; render(); }
    });
    input.addEventListener('blur', ()=>{ if(!settled){ settled = true; confirmNewFolder(input.value); } });
  }
  function confirmNewFolder(name){
    name = (name||'').trim();
    if(name){
      seq++;
      folders.push({ id:'f'+seq, name, parent: currentFolderId });
      Store.set('franchise_folders', folders);
    }
    render();
  }
  function removeFolder(id){
    const f = folders.find(x=>x.id===id);
    const childFolders = folders.filter(x=>x.parent===id).length;
    const childFiles = files.filter(x=>x.folder===id).length;
    folders = folders.filter(x=>x.id!==id);
    render();
    Store.set('franchise_folders', folders);
    if(f) DeleteLog.softDelete('Franchise Manuals — folder', f.name, childFolders+' sub-folder(s), '+childFiles+' file(s) inside', ()=>{ folders.push(f); render(); Store.set('franchise_folders', folders); });
  }

  // ---------- files (added into whichever folder is currently open) ----------
  function addFile(evt){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    seq++;
    files.unshift({ id:'d'+seq, name:file.name, folder:currentFolderId, status:'pending' });
    render();
    Store.set('franchise_files', files);
    App.stub('"'+file.name+'" uploaded to '+(currentFolderId?folderName(currentFolderId):'Franchise Manuals')+' — pending approval');
  }
  function toggleStatus(id){
    const f = files.find(x=>x.id===id);
    if(f) f.status = f.status==='approved' ? 'pending' : 'approved';
    render();
    Store.set('franchise_files', files);
  }
  function removeFile(id){
    const f = files.find(x=>x.id===id);
    files = files.filter(x=>x.id!==id);
    render();
    Store.set('franchise_files', files);
    if(f) DeleteLog.softDelete('Franchise Manuals — file', f.name, folderName(f.folder), ()=>{ files.unshift(f); render(); Store.set('franchise_files', files); });
  }

  // ---------- access & permissions ----------
  function setAccessMode(mode){
    accessMode = mode;
    const label = document.getElementById('fs-access-target-label');
    if(label) label.textContent = mode.charAt(0).toUpperCase()+mode.slice(1);
    const sel = document.getElementById('fs-access-target');
    const search = document.getElementById('fs-access-search');
    const suggest = document.getElementById('fs-access-suggest');
    if(mode === 'person'){
      selectedPerson = '';
      if(search){ search.style.display = ''; search.value = ''; search.placeholder = 'Search people…'; }
      if(sel) sel.style.display = 'none';
      if(suggest) suggest.style.display = 'none';
    } else {
      if(search) search.style.display = 'none';
      if(suggest) suggest.style.display = 'none';
      if(sel){ sel.style.display = ''; sel.innerHTML = ACCESS_OPTIONS[mode].map(o=>`<option>${esc(o)}</option>`).join(''); }
    }
  }
  function filterAccessTarget(query){
    const suggest = document.getElementById('fs-access-suggest');
    if(!suggest) return;
    const q = (query||'').trim().toLowerCase();
    const matches = ACCESS_OPTIONS.person.filter(p=>p.toLowerCase().includes(q));
    suggest.innerHTML = matches.length
      ? matches.map(p=>`<div class="fs-access-suggest-row" onmousedown="FranchiseSettings.pickPerson('${esc(p).replace(/'/g,"\\'")}')">${esc(p)}</div>`).join('')
      : '<div class="fs-access-suggest-empty">No matches</div>';
    suggest.style.display = 'block';
  }
  function pickPerson(name){
    selectedPerson = name;
    const search = document.getElementById('fs-access-search');
    if(search) search.value = name;
    const suggest = document.getElementById('fs-access-suggest');
    if(suggest) suggest.style.display = 'none';
  }
  function grantAccess(){
    let value;
    if(accessMode === 'person'){
      value = selectedPerson || document.getElementById('fs-access-search').value.trim();
      if(!ACCESS_OPTIONS.person.includes(value)){
        App.stub('Pick a person from the search results');
        return;
      }
    } else {
      const sel = document.getElementById('fs-access-target');
      value = sel ? sel.value : '';
    }
    if(!value) return;
    if(grantedAccess.some(g=>g.mode===accessMode && g.value===value)) return;
    grantedAccess.push({ mode:accessMode, value });
    Store.set('franchise_access', grantedAccess);
    renderAccessChips();
    if(accessMode === 'person'){
      selectedPerson = '';
      const search = document.getElementById('fs-access-search');
      if(search) search.value = '';
    }
    if(window.Franchise) Franchise.renderGateState();
  }
  function revokeAccess(idx){
    grantedAccess.splice(idx,1);
    Store.set('franchise_access', grantedAccess);
    renderAccessChips();
    if(window.Franchise) Franchise.renderGateState();
  }
  function renderAccessChips(){
    const el = document.getElementById('fs-access-chips');
    if(!el) return;
    const icon = { person:'👤', role:'🏷', department:'🏢' };
    el.innerHTML = grantedAccess.map((g,i)=>`<span class="fs-access-chip">${icon[g.mode]} ${esc(g.value)} <span onclick="FranchiseSettings.revokeAccess(${i})" style="cursor:pointer; opacity:.6;">✕</span></span>`).join('')
      || '<span style="font-size:11.5px; color:var(--ink-400,#a39a89);">No one granted yet — the front-end viewer stays locked for everyone.</span>';
  }
  // The demo's one simulated identity is Mark Dickinson / Admin / Business Development.
  function hasAccess(){
    return grantedAccess.some(g =>
      (g.mode==='person' && g.value==='Mark Dickinson') ||
      (g.mode==='role' && g.value===CurrentUser.getRole()) ||
      (g.mode==='department' && g.value==='Business Development')
    );
  }

  async function load(){
    const fo = await Store.get('franchise_folders');
    if(fo) folders = fo;
    const fi = await Store.get('franchise_files');
    if(fi) files = fi;
    const ga = await Store.get('franchise_access');
    if(ga) grantedAccess = ga;
    setAccessMode('person');
    renderAccessChips();
    render();
    if(window.Franchise) Franchise.renderGateState();
  }
  load();

  return { openFolder, startNewFolder, addFile, toggleStatus, guardedRemove, removeFolder, removeFile, setAccessMode, filterAccessTarget, pickPerson, grantAccess, revokeAccess, hasAccess, render, refreshSettings: load };
})();

