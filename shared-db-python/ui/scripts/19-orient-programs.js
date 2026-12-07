window.OrientPrograms = (function(){
  let programs = [
    { title:'1 Session Orientation', account:'Hospitality Academy by Done!', active:true, sessions:2, exam:false },
    { title:'Corporate Welcome To Done Brands', account:'Hospitality Academy by Done!', active:true, sessions:1, exam:false },
    { title:'Global Orientation Program for all companies', account:'Hospitality Academy by Done!', active:true, sessions:2, exam:false },
    { title:'Welcome to Done! Orientation Program', account:'Hospitality Academy by Done!', active:true, sessions:3, exam:true },
  ];
  let query = '';

  async function load(){
    const saved = await Store.get('orient_programs');
    if(saved && saved.length) programs = saved;
    render();
  }
  function persist(){ Store.set('orient_programs', programs); }

  function render(){
    const tbody = document.getElementById('op-prog-tbody');
    if(!tbody) return;
    const q = query.toLowerCase();
    const visible = programs.filter(p=>!q || p.title.toLowerCase().includes(q));
    tbody.innerHTML = visible.map((p,i)=>{
      const realIdx = programs.indexOf(p);
      return `<tr>
        <td><a class="op-title-link" onclick="ProgramSessionManager.open(${jsAttrStr(p.title)}, 'SessionsInventory', 'upload', 'orientprograms')">${p.title}</a></td>
        <td>${p.account}</td>
        <td><span class="op-dot ${p.active?'on':'off'}" onclick="OrientPrograms.toggleActive(${realIdx})" style="cursor:pointer;" title="Click to toggle"></span></td>
        <td>⚙ ${p.sessions}</td>
        <td><span class="op-dot ${p.exam?'on':'off'}"></span></td>
        <td><span class="op-mini danger" onclick="OrientPrograms.remove(${realIdx})" title="Delete">🗑</span></td>
      </tr>`;
    }).join('');
    const countEl = document.getElementById('op-prog-count');
    if(countEl) countEl.textContent = programs.length + (programs.length===1?' program':' programs');
  }

  function setSessionCount(title, count){
    const p = programs.find(x=>x.title===title);
    if(p){ p.sessions = count; render(); persist(); }
  }

  function filterList(){
    query = document.getElementById('op-prog-search').value;
    render();
  }

  function toggleActive(idx){
    programs[idx].active = !programs[idx].active;
    render();
    persist();
  }

  function remove(idx){
    const p = programs[idx];
    programs.splice(idx,1);
    render();
    persist();
    DeleteLog.softDelete('Orientation Programs', p.title, p.account || '', ()=>{ programs.splice(idx,0,p); render(); persist(); });
    App.stub('Moved to the Log — Settings → Log → Deleted Items');
  }

  function create(){
    const title = document.getElementById('op-prog-title').value.trim();
    const desc = document.getElementById('op-prog-desc').value.trim();
    if(!title || !desc){
      App.stub('Add a title and description first');
      return;
    }
    const exam = document.getElementById('op-prog-exam').value === 'Yes';
    programs.unshift({ title, account:'Hospitality Academy by Done!', active:true, sessions:0, exam });
    render();
    persist();
    document.getElementById('op-prog-title').value = '';
    document.getElementById('op-prog-desc').value = '';
    App.stub('Orientation program created: "' + title + '"');
  }

  load();
  function _programs(){ return programs.map(p=>p.title); }
  function _all(){ return programs; }
  return { filterList, toggleActive, remove, create, _programs, _all, setSessionCount };
})();

/* =====================================================================
   ORIENTATION SESSIONS — Settings > Upload Central (Create Session)
   ===================================================================== */
/* =====================================================================
   QUESTION BUILDER — Settings > Upload Central. Reached from a session's
   "Save and Add Questions Now" button; also directly editable afterward.
   ===================================================================== */
/* =====================================================================
   SESSIONS INVENTORY — Orientation Sessions list. Redesigned from the
   reference (which had two overlapping tables, drag-reorder, and a wall
   of colored status dots) into one clear, searchable list: status is a
   couple of simple on/off chips, questions link straight into the real
   Question Builder, and deactivate/delete work in bulk without a second
   table to keep track of.
   ===================================================================== */
