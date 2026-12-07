window.HiwBuilder = (function(){
  let sectionCount = 0;
  let editingId = null;

  function addSection(prefill){
    const wrap = document.getElementById('hiwb-sections');
    const i = sectionCount++;
    const row = document.createElement('div');
    row.className = 'card';
    row.style.cssText = 'padding:16px 18px; margin-bottom:10px; background:var(--cream-50);';
    row.id = 'hiwb-sect-'+i;
    const p = prefill || {};
    const stepsText = (p.steps || []).join('\n');
    row.innerHTML = `
      <div style="display:flex; gap:12px; flex-wrap:wrap; margin-bottom:10px;">
        <input class="op-input" style="flex:1; min-width:140px;" placeholder="Section name (e.g. Turn On)" id="hiwb-s${i}-name" value="${(p.name||'').replace(/"/g,'&quot;')}">
        <input class="op-input" style="flex:1; min-width:120px;" placeholder="Time label (optional)" id="hiwb-s${i}-time" value="${(p.timeLabel||'').replace(/"/g,'&quot;')}">
        <input class="op-input" style="flex:1; min-width:120px;" placeholder="By (e.g. Baker)" id="hiwb-s${i}-by" value="${(p.by||'').replace(/"/g,'&quot;')}">
      </div>
      <textarea class="op-input" style="width:100%; min-height:64px; margin-bottom:8px;" placeholder="One step per line…" id="hiwb-s${i}-steps">${stepsText}</textarea>
      <input class="op-input" style="width:100%;" placeholder="Notes for this section (optional)" id="hiwb-s${i}-notes" value="${(p.notes||'').replace(/"/g,'&quot;')}">`;
    wrap.appendChild(row);
  }

  function renderTable(){
    const tbody = document.getElementById('hiwb-tbody');
    if(!tbody || !window.HowItWorks) return;
    const list = HowItWorks.getGuideList();
    tbody.innerHTML = list.map(g=>`<tr><td>${g.title}</td><td>${g.dept}</td><td>${g.tag}</td><td>${g.sectionCount}</td><td>${g.lastUpdate}</td>
      <td style="white-space:nowrap;">
        <span style="color:var(--navy-950); font-weight:700; cursor:pointer; font-size:11.5px;" onclick="HiwBuilder.editGuide('${g.id}')">✎ Edit</span>
        &nbsp;·&nbsp;
        <span style="color:var(--gold-600); font-weight:700; cursor:pointer; font-size:11.5px;" onclick="GuideQR.openModal('${g.id}','${g.title.replace(/'/g,"")}')">▦ QR</span>
      </td></tr>`).join('');
    document.getElementById('hiwb-count').textContent = list.length + ' guides published';
  }

  function resetForm(){
    editingId = null;
    document.getElementById('hiwb-title').value = '';
    document.getElementById('hiwb-dept').value = 'Bakery';
    document.getElementById('hiwb-type').value = 'Machine';
    document.getElementById('hiwb-ppe').value = '';
    document.getElementById('hiwb-materials').value = '';
    document.getElementById('hiwb-sections').innerHTML = '';
    sectionCount = 0;
    const btn = document.getElementById('hiwb-publish-btn');
    if(btn) btn.textContent = 'Publish Guide';
    const cancelBtn = document.getElementById('hiwb-cancel-edit-btn');
    if(cancelBtn) cancelBtn.style.display = 'none';
  }

  function editGuide(id){
    const guide = window.HowItWorks && HowItWorks.getGuide(id);
    if(!guide){ App.stub('Could not find that guide'); return; }
    editingId = id;
    document.getElementById('hiwb-title').value = guide.title;
    document.getElementById('hiwb-dept').value = guide.dept;
    document.getElementById('hiwb-type').value = guide.tag;
    document.getElementById('hiwb-ppe').value = guide.ppe === '—' ? '' : guide.ppe;
    document.getElementById('hiwb-materials').value = guide.materials === '—' ? '' : guide.materials;
    document.getElementById('hiwb-sections').innerHTML = '';
    sectionCount = 0;
    guide.sections.forEach(s=>addSection(s));
    const btn = document.getElementById('hiwb-publish-btn');
    if(btn) btn.textContent = 'Update Guide';
    const cancelBtn = document.getElementById('hiwb-cancel-edit-btn');
    if(cancelBtn) cancelBtn.style.display = 'inline-block';
    try { document.getElementById('hiwb-title').scrollIntoView({ behavior:'smooth', block:'center' }); } catch(e){}
    App.stub('Editing "' + guide.title + '" — change what you need, then Update Guide');
  }

  function cancelEdit(){
    resetForm();
    App.stub('Edit cancelled');
  }

  function publish(){
    const title = document.getElementById('hiwb-title').value.trim();
    if(!title){ App.stub('Give the guide a title first'); return; }
    const dept = document.getElementById('hiwb-dept').value;
    const type = document.getElementById('hiwb-type').value;
    const ppe = document.getElementById('hiwb-ppe').value.trim() || '—';
    const materials = document.getElementById('hiwb-materials').value.trim() || '—';

    const sections = [];
    for(let i=0; i<sectionCount; i++){
      const nameEl = document.getElementById('hiwb-s'+i+'-name');
      if(!nameEl) continue;
      const name = nameEl.value.trim();
      if(!name) continue;
      const steps = document.getElementById('hiwb-s'+i+'-steps').value.split('\n').map(s=>s.trim()).filter(Boolean);
      sections.push({
        name, timeLabel: document.getElementById('hiwb-s'+i+'-time').value.trim() || null,
        by: document.getElementById('hiwb-s'+i+'-by').value.trim() || 'Team',
        steps: steps.length ? steps : ['Add steps for this section.'],
        notes: document.getElementById('hiwb-s'+i+'-notes').value.trim() || null,
      });
    }
    if(!sections.length){ App.stub('Add at least one section first'); return; }

    // Editing an existing guide keeps its original id — even if the title
    // changed — so this updates it in place instead of publishing a
    // second, orphaned copy alongside the one being edited.
    const id = editingId || title.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
    const icon = type === 'Machine' ? '⚙️' : '🧽';
    const guide = {
      title, dept, icon, tag: type, lastUpdate: new Date().toLocaleDateString('en-US',{month:'short',year:'numeric'}),
      videoCaption: 'Walkthrough · ' + title, sections, ppe, materials,
    };
    const wasEditing = !!editingId;
    if(window.HowItWorks) HowItWorks.addGuide(id, guide);

    resetForm();
    renderTable();
    App.stub((wasEditing ? 'Updated: ' : 'Published: ') + title + ' — now live in Training → How It Works');
  }

  addSection();
  setTimeout(renderTable, 200); // let HowItWorks finish loading its custom-guides Store read first
  return { addSection, publish, editGuide, cancelEdit };
})();

// Shared helper: safely embed a string as a single-quoted JS argument
// inside a double-quoted HTML attribute (e.g. onclick="fn('...')").
// JSON.stringify alone isn't safe here — it produces double quotes,
// which prematurely close a double-quoted attribute and corrupt the
// handler (exactly what broke opening a program to edit its sessions).
function jsAttrStr(s){
  return "'" + String(s==null?'':s).replace(/\\/g,'\\\\').replace(/'/g,"\\'").replace(/"/g,'&quot;') + "'";
}

