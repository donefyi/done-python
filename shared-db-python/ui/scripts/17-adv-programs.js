/* =====================================================================
   ORIENTATION PROGRAMS — Settings > Upload Central
   ===================================================================== */
window.AdvPrograms = (function(){
  let programs = [
    { title:'Advanced Guest Recovery', prereq:'My Learning', grade:'100 (default)', cert:true, active:true, sessions:0 },
    { title:'Wine &amp; Pairing Mastery', prereq:'My Learning', grade:'100 (default)', cert:true, active:true, sessions:0 },
    { title:'Leading a Shift', prereq:'My Learning', grade:'100 (default)', cert:true, active:true, sessions:0 },
  ];

  function render(){
    const tbody = document.getElementById('adv-tbody');
    if(!tbody) return;
    const q = (document.getElementById('adv-search').value || '').toLowerCase();
    const visible = programs.filter(p=>p.title.toLowerCase().includes(q));
    tbody.innerHTML = visible.map(p=>`<tr>
      <td><a class="op-title-link" onclick="ProgramSessionManager.open(${jsAttrStr(p.title)}, 'AdvSessions', 'upload', 'advprograms')">${p.title}</a></td><td>${p.prereq}</td><td>${p.grade}</td>
      <td>${p.cert ? '✓' : '—'}</td>
      <td>⚙ ${p.sessions||0}</td>
      <td><input type="checkbox" ${p.active?'checked':''} disabled></td>
      <td><span style="color:var(--danger-600); cursor:pointer;" onclick="AdvPrograms.remove('${p.title.replace(/'/g,"")}')">🗑</span></td>
    </tr>`).join('');
    document.getElementById('adv-count').textContent = programs.length + ' program' + (programs.length===1?'':'s');
  }
  function filterList(){ render(); }

  function setSessionCount(title, count){
    const p = programs.find(x=>x.title===title);
    if(p){ p.sessions = count; render(); }
  }

  function create(){
    const title = document.getElementById('adv-title').value.trim();
    if(!title){ App.stub('Give the program a title first'); return; }
    const prereq = document.getElementById('adv-prereq').value;
    const grade = document.getElementById('adv-grade').value;
    const cert = document.getElementById('adv-cert').checked;
    programs.unshift({ title, prereq, grade: grade==='Use Master Dashboard default' ? '100 (default)' : grade, cert, active:true });
    document.getElementById('adv-title').value = '';
    document.getElementById('adv-desc').value = '';
    render();
    App.stub('Advanced Program created: ' + title);
  }
  function remove(title){
    const p = programs.find(x=>x.title===title);
    programs = programs.filter(p=>p.title !== title);
    render();
    if(p) DeleteLog.softDelete('Advanced Programs', p.title, p.prereq, ()=>{ programs.unshift(p); render(); });
  }

  render();
  function _programs(){ return programs.map(p=>p.title); }
  function _all(){ return programs; }
  return { create, remove, filterList, _programs, _all, setSessionCount };
})();

