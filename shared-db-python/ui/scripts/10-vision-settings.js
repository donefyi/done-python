/* =====================================================================
   VISION SETTINGS — admin CRUD for the "Who we are" Mission, Vision
   & Values content shown in Training.
   ===================================================================== */
window.VisionSettings = (function(){
  let content = {
    mission: 'To give every hospitality team its own Center of Excellence — training, culture, and standards that scale with them.',
    vision: 'A hospitality industry where every team member is set up to succeed from day one.',
    values: [
      { title:'Hospitality first', desc:'Every decision starts with how it affects the guest and the team serving them.' },
      { title:'Own it', desc:'See something that needs doing — do it, or find who can.' },
      { title:'Grow, always', desc:'Standing still is falling behind. Keep learning, keep improving.' },
    ]
  };
  let seq = content.values.length;

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  function setField(key, val){ content[key] = val; }

  function renderValues(){
    const el = document.getElementById('vs-values-list');
    if(!el) return;
    el.innerHTML = content.values.map((v,i)=>`
      <div class="hb-doc-row" style="align-items:flex-start;">
        <div class="doc-icon">💎</div>
        <div style="flex:1; display:flex; gap:10px; flex-wrap:wrap;">
          <input class="tp-field-input" type="text" style="max-width:220px;" value="${esc(v.title)}" placeholder="Value title" oninput="VisionSettings.setValueField(${i},'title',this.value)">
          <input class="tp-field-input" type="text" style="flex:1; min-width:240px;" value="${esc(v.desc)}" placeholder="One line describing it" oninput="VisionSettings.setValueField(${i},'desc',this.value)">
        </div>
        <div class="row-actions"><div class="ra-mini danger" onclick="VisionSettings.removeValue(${i})">🗑</div></div>
      </div>`).join('') || '<div style="padding:16px; text-align:center; color:var(--ink-400); font-size:12.5px;">No values yet — add your first one.</div>';
  }

  function addValue(){
    content.values.push({ title:'', desc:'' });
    renderValues();
  }
  function setValueField(i, key, val){ if(content.values[i]) content.values[i][key] = val; }
  function removeValue(i){
    const v = content.values[i];
    content.values.splice(i,1);
    renderValues();
    if(v && (v.title||v.desc)) DeleteLog.softDelete('Mission, Vision & Values — value', v.title || '(untitled value)', v.desc||'', ()=>{ content.values.splice(i,0,v); renderValues(); });
  }

  async function save(){
    await Store.set('vision_content', content);
    const note = document.getElementById('vs-saved-note');
    if(note){ note.textContent = '✓ Saved — check Training → Who we are'; setTimeout(()=>{ if(note) note.textContent=''; }, 3500); }
    App.stub('Mission, Vision & Values saved');
  }

  async function load(){
    const saved = await Store.get('vision_content');
    if(saved) content = saved;
    seq = content.values.length;
    const m = document.getElementById('vs-mission');
    const v = document.getElementById('vs-vision');
    if(m) m.value = content.mission;
    if(v) v.value = content.vision;
    renderValues();
  }
  load();

  return { setField, addValue, setValueField, removeValue, save, refreshSettings: load };
})();

