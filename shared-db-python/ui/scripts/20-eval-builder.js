/* =====================================================================
   EVALUATION BUILDER — Settings > Evaluation & HR. Admin composes up to
   10 questions (Text or Slider), each either User-only or shared with
   the Manager, sliders either graduated (0–10) or a free unlabeled bar.
   All question content is admin-authored — nothing here is fixed copy.
   ===================================================================== */
window.EvalBuilder = (function(){
  const SEED = {
    default: { title:'Default Evaluation', commentEnabled:true, questions:[
      { type:'text', text:'My Great Idea', mode:'user' },
      { type:'text', text:'In the future I can be', mode:'user' },
      { type:'text', text:'Special things I did recently', mode:'user' },
      { type:'text', text:'Things we can do to make work better:', mode:'user' },
      { type:'slider', text:'I know what to do in my job', mode:'both', scaleStyle:'graduated' },
      { type:'slider', text:'How much do you love what you do?', mode:'both', scaleStyle:'graduated' },
      { type:'slider', text:'I am able to do my job, and get it right', mode:'both', scaleStyle:'graduated' },
      { type:'slider', text:'I do my job', mode:'both', scaleStyle:'graduated' },
      { type:'slider', text:'You can trust me', mode:'user', scaleStyle:'graduated' },
      { type:'slider', text:'How much fun is your work?', mode:'user', scaleStyle:'graduated' },
    ]},
    gm: { title:'General Manager Evaluation', commentEnabled:true, questions:[
      { type:'text', text:'What went well this period?', mode:'user' },
      { type:'text', text:'Where do you need more support?', mode:'both' },
      { type:'slider', text:'I feel confident leading my team', mode:'user', scaleStyle:'graduated' },
      { type:'slider', text:'I have the resources I need', mode:'both', scaleStyle:'free' },
    ]},
    mgmt: { title:'Management Evaluation', commentEnabled:true, questions:[
      { type:'text', text:'Biggest win this quarter', mode:'user' },
      { type:'slider', text:'I am meeting my targets', mode:'both', scaleStyle:'graduated' },
      { type:'slider', text:'My team is engaged', mode:'both', scaleStyle:'graduated' },
    ]},
  };

  let currentKey = 'default';
  let questions = [];
  let qCounter = 0;

  async function loadEval(key){
    const saved = await Store.get('evaluation_' + key);
    return saved || JSON.parse(JSON.stringify(SEED[key] || { title:'', commentEnabled:true, questions:[] }));
  }

  async function open(key){
    currentKey = key === 'new' ? 'custom-' + Date.now() : key;
    const data = key === 'new' ? { title:'', commentEnabled:true, questions:[] } : await loadEval(currentKey);
    document.getElementById('evb-name').value = data.title;
    document.getElementById('evb-comment-toggle').checked = data.commentEnabled;
    document.getElementById('evb-title').textContent = data.title || 'New Evaluation';
    document.getElementById('evb-warning').style.display = currentKey === 'default' ? 'block' : 'none';
    document.getElementById('evb-crumb').textContent = 'Settings / Evaluation & HR / ' + (data.title || 'New Evaluation');
    qCounter = 0;
    questions = (data.questions || []).map(q => ({ ...q, id: 'q'+(qCounter++) }));
    Settings.switchSub('evalbuilder');
    render();
  }

  function render(){
    const wrap = document.getElementById('evb-questions');
    wrap.innerHTML = questions.map((q,i)=>renderQuestionCard(q,i)).join('');
    const badge = document.getElementById('evb-count-badge');
    badge.textContent = questions.length + ' / 10 questions';
    badge.classList.toggle('full', questions.length >= 10);
    document.getElementById('evb-add-btn').style.display = questions.length >= 10 ? 'none' : 'inline-block';
  }

  function renderQuestionCard(q, i){
    return `<div class="evb-q-card">
      <div class="evb-q-top">
        <div class="evb-q-num">${i+1}</div>
        <input class="evb-q-text" value="${(q.text||'').replace(/"/g,'&quot;')}" placeholder="Question text…" oninput="EvalBuilder.setText('${q.id}', this.value)">
        <div class="evb-q-del" onclick="EvalBuilder.removeQuestion('${q.id}')">🗑</div>
      </div>
      <div class="evb-q-row2">
        <div><span class="evb-label">Type</span><div class="evb-toggle-grp">
          <div class="evb-toggle-opt ${q.type==='text'?'active':''}" onclick="EvalBuilder.setType('${q.id}','text')">Text</div>
          <div class="evb-toggle-opt ${q.type==='slider'?'active':''}" onclick="EvalBuilder.setType('${q.id}','slider')">Slider</div>
        </div></div>
        <div><span class="evb-label">Who answers</span><div class="evb-toggle-grp">
          <div class="evb-toggle-opt ${q.mode==='user'?'active':''}" onclick="EvalBuilder.setMode('${q.id}','user')">User only</div>
          <div class="evb-toggle-opt ${q.mode==='both'?'active':''}" onclick="EvalBuilder.setMode('${q.id}','both')">User &amp; Manager</div>
        </div></div>
        ${q.type==='slider' ? `<div><span class="evb-label">Scale</span><div class="evb-toggle-grp">
          <div class="evb-toggle-opt ${q.scaleStyle!=='free'?'active':''}" onclick="EvalBuilder.setScale('${q.id}','graduated')">Graduated 0–10</div>
          <div class="evb-toggle-opt ${q.scaleStyle==='free'?'active':''}" onclick="EvalBuilder.setScale('${q.id}','free')">Free slider</div>
        </div></div>` : ''}
      </div>
    </div>`;
  }

  function findQ(id){ return questions.find(q=>q.id===id); }
  function setText(id,val){ findQ(id).text = val; }
  function setType(id,val){ const q=findQ(id); q.type=val; if(val==='slider' && !q.scaleStyle) q.scaleStyle='graduated'; render(); }
  function setMode(id,val){ findQ(id).mode = val; render(); }
  function setScale(id,val){ findQ(id).scaleStyle = val; render(); }

  function addQuestion(){
    if(questions.length >= 10){ App.stub('Maximum of 10 questions per evaluation'); return; }
    questions.push({ id:'q'+(qCounter++), type:'text', text:'', mode:'user' });
    render();
  }
  function removeQuestion(id){
    const q = questions.find(x=>x.id===id);
    questions = questions.filter(q=>q.id!==id);
    render();
    if(q) DeleteLog.softDelete('Evaluation Builder — question', q.text || '(untitled question)', 'Type: '+q.type, ()=>{ questions.push(q); render(); });
  }

  function buildDataFromForm(){
    const title = document.getElementById('evb-name').value.trim();
    if(!title){ App.stub('Give this evaluation a name first'); return null; }
    if(!questions.length){ App.stub('Add at least one question'); return null; }
    if(questions.some(q=>!q.text.trim())){ App.stub('Every question needs text before saving'); return null; }
    return { title, commentEnabled: document.getElementById('evb-comment-toggle').checked, questions: questions.map(({id,...rest})=>rest) };
  }

  function save(){
    const data = buildDataFromForm();
    if(!data) return;
    Store.set('evaluation_' + currentKey, data);
    document.getElementById('evb-title').textContent = data.title;
    App.toast('✓ Saved — "' + data.title + '" is now live for anyone taking it');
  }

  async function saveAsNew(){
    const data = buildDataFromForm();
    if(!data) return;
    const newKey = 'custom-' + Date.now();
    await Store.set('evaluation_' + newKey, data);
    const index = (await Store.get('evaluation_custom_index')) || [];
    index.push({ key: newKey, title: data.title });
    await Store.set('evaluation_custom_index', index);
    currentKey = newKey; // subsequent Save calls now update THIS new evaluation, not the one it was saved from
    document.getElementById('evb-warning').style.display = 'none';
    document.getElementById('evb-crumb').textContent = 'Settings / Evaluation & HR / ' + data.title;
    App.toast('✓ Saved as a new evaluation — "' + data.title + '"');
    renderCustomList();
  }

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  async function renderCustomList(){
    const tbody = document.getElementById('hrx-custom-eval-tbody');
    if(!tbody) return;
    tbody.querySelectorAll('tr[data-custom-row]').forEach(r=>r.remove()); // clear any previously rendered dynamic rows before re-adding, so this is safe to call repeatedly
    const index = (await Store.get('evaluation_custom_index')) || [];
    index.forEach(({key, title}) => {
      const tr = document.createElement('tr');
      tr.setAttribute('data-custom-row', '1');
      tr.innerHTML = `<td class="op-title-link" style="color:var(--gold-600); font-weight:700; cursor:pointer;" onclick="EvalBuilder.open('${key}')">${esc(title)}</td><td>—</td><td>—</td><td>You</td><td><span class="op-mini danger" onclick="EvalBuilder.deleteCustom('${key}','${esc(title).replace(/'/g,"")}'); this.closest('tr').remove()">🗑</span></td>`;
      tbody.appendChild(tr);
    });
  }

  async function deleteCustom(key, title){
    await Store.set('evaluation_custom_index', ((await Store.get('evaluation_custom_index')) || []).filter(e=>e.key!==key));
    DeleteLog.softDelete('Evaluation & HR — custom evaluation', title || key, 'Removed via Save As list');
  }

  function previewLive(){
    // "Preview as Employee" reads straight from the in-progress form —
    // so admin sees exactly what they've built so far, even before saving.
    if(window.Evaluations) Evaluations.renderFromData(currentKey, {
      title: document.getElementById('evb-name').value.trim() || 'Untitled Evaluation',
      commentEnabled: document.getElementById('evb-comment-toggle').checked,
      questions: questions.map(({id,...rest})=>rest),
    });
  }

  return { open, addQuestion, removeQuestion, setText, setType, setMode, setScale, save, saveAsNew, renderCustomList, deleteCustom, previewLive, SEED };
})();

