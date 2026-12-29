/* =====================================================================
   LIVE QUIZ AI — generates a real, NAMED quiz for one of Live Training's
   three assessment slots (pre-course, live-session, post-course). Unlike
   Question Builder's quiz, these are pooled and reusable across many
   sessions, so generation also asks for a name and drops the result
   straight into that slot's dropdown, selected.
   ===================================================================== */
window.LiveQuizAI = (function(){
  const POOL_KEY = 'lt_quiz_pool';
  const SLOTS = {
    pre:  { selectId:'pre-quiz-select',  label:'Pre-course assessment' },
    live: { selectId:'live-quiz-select', label:'Live session quiz' },
    post: { selectId:'post-quiz-select', label:'Post-course assessment' },
  };
  const LEVELS = {
    basic:        { label:'Basic',        desc:'Simple recall' },
    intermediate: { label:'Intermediate', desc:'Applies the material' },
    advanced:     { label:'Advanced',     desc:'Scenario-based' },
  };
  const TYPE_OPTIONS = [
    { key:'mc-single', label:'Multiple choice - 1 answer correct' },
    { key:'mc-multi', label:'Multiple choice - select all correct answers' },
    { key:'tf', label:'True/False' },
    { key:'yn', label:'Yes/No' },
    { key:'text', label:'Text' },
  ];
  let activeSlot = null;
  let activeLevel = 'intermediate';

  function ensureModal(){
    if(document.getElementById('ltqai-scrim')) return;
    const el = document.createElement('div');
    el.id = 'ltqai-scrim';
    el.innerHTML = `
      <div class="ltqai-panel" onclick="event.stopPropagation()">
        <div class="qbai-head">
          <div><b id="ltqai-title">✨ AI Assist — Generate Quiz</b><span>Creates a named quiz you can reuse on future sessions</span></div>
          <button class="aia-close" onclick="LiveQuizAI.close()" aria-label="Close">✕</button>
        </div>
        <div class="ltqai-body">
          <span class="qbai-section-label">Quiz name</span>
          <input type="text" id="ltqai-name" placeholder="e.g. Allergen Awareness">

          <div class="qbai-source-note" id="ltqai-source-note"></div>
          <textarea id="ltqai-prompt" style="display:none;" placeholder="Describe what this quiz should cover…"></textarea>

          <span class="qbai-section-label">Select learning content level</span>
          <div class="aia-level-row" id="ltqai-level-row" style="margin-bottom:20px;">
            <button type="button" class="aia-level-opt" data-level="basic" onclick="LiveQuizAI.setLevel('basic')"><b>Basic</b><span>Simple recall</span></button>
            <button type="button" class="aia-level-opt active" data-level="intermediate" onclick="LiveQuizAI.setLevel('intermediate')"><b>Intermediate</b><span>Applies the material</span></button>
            <button type="button" class="aia-level-opt" data-level="advanced" onclick="LiveQuizAI.setLevel('advanced')"><b>Advanced</b><span>Scenario-based</span></button>
          </div>

          <span class="qbai-section-label">Select quiz question types that you would like to include in the quiz</span>
          <div class="qbai-type-list" id="ltqai-type-list">
            ${TYPE_OPTIONS.filter(t => !window.LiveTraining?.academyApi || !['mc-multi', 'text'].includes(t.key)).map(t=>`<label class="qbai-type-opt"><input type="checkbox" value="${t.key}" checked onchange="LiveQuizAI.syncSelectAll()">${t.label}</label>`).join('')}
          </div>
          <label class="qbai-select-all"><input type="checkbox" id="ltqai-select-all" checked onchange="LiveQuizAI.toggleSelectAll(this.checked)">Select All</label>

          <div class="qbai-count-row">
            <span class="qbai-section-label" style="margin:0;">Number of questions</span>
            <input type="number" id="ltqai-count" value="5" min="1" max="30">
          </div>

          <div class="qbai-error" id="ltqai-error"></div>
        </div>
        <div class="qbai-foot">
          <button class="qbai-cancel" onclick="LiveQuizAI.close()">Cancel</button>
          <button class="qbai-generate" id="ltqai-generate-btn" onclick="LiveQuizAI.generate()">
            <span class="qbai-spinner"></span><span class="qbai-label">✨ Generate Quiz</span>
          </button>
        </div>
      </div>`;
    document.body.appendChild(el);
    el.addEventListener('click', close);
  }

  function setLevel(key){
    activeLevel = key;
    document.querySelectorAll('#ltqai-level-row .aia-level-opt').forEach(b=>b.classList.toggle('active', b.dataset.level===key));
  }
  function selectedTypes(){
    return Array.from(document.querySelectorAll('#ltqai-type-list input:checked')).map(i=>i.value);
  }
  function syncSelectAll(){
    const all = document.querySelectorAll('#ltqai-type-list input').length;
    const checked = document.querySelectorAll('#ltqai-type-list input:checked').length;
    document.getElementById('ltqai-select-all').checked = (all === checked);
  }
  function toggleSelectAll(on){
    document.querySelectorAll('#ltqai-type-list input').forEach(i=> i.checked = on);
    document.getElementById('ltqai-select-all').checked = on;
  }

  function open(slotKey){
    const slot = SLOTS[slotKey];
    if(!slot) return;
    activeSlot = slotKey;
    ensureModal();
    document.getElementById('ltqai-title').textContent = '✨ AI Assist — ' + slot.label;
    document.getElementById('ltqai-name').value = '';
    document.getElementById('ltqai-count').value = 5;
    document.getElementById('ltqai-error').classList.remove('show');
    setLevel('intermediate');
    toggleSelectAll(true);

    const desc = (document.getElementById('in-desc').value || '').trim();
    const note = document.getElementById('ltqai-source-note');
    const promptBox = document.getElementById('ltqai-prompt');
    if(desc){
      note.style.display = 'flex';
      note.innerHTML = `📄 <span>Generating from this session's <b>description</b>. Add anything extra below if you want to steer it.</span>`;
      promptBox.style.display = 'block';
      promptBox.placeholder = 'Optional — anything extra to focus on beyond the description';
      promptBox.value = '';
    } else {
      note.style.display = 'flex';
      note.innerHTML = `⚠️ <span>No session description yet — <b>type what this quiz should cover</b> below.</span>`;
      promptBox.style.display = 'block';
      promptBox.placeholder = 'Describe what this quiz should cover…';
      promptBox.value = '';
    }

    document.getElementById('ltqai-scrim').classList.add('open');
    setTimeout(()=>document.getElementById('ltqai-name').focus(), 100);
  }
  function close(){
    const el = document.getElementById('ltqai-scrim');
    if(el) el.classList.remove('open');
  }

  function showError(msg){
    const el = document.getElementById('ltqai-error');
    el.textContent = msg;
    el.classList.add('show');
  }
  function setLoading(on){
    const btn = document.getElementById('ltqai-generate-btn');
    btn.disabled = on;
    btn.classList.toggle('loading', on);
  }
  function parseJsonReply(text){
    const cleaned = text.replace(/^```json\s*|^```\s*|```\s*$/gim, '').trim();
    return JSON.parse(cleaned);
  }

  const TYPE_RULES = `Question type rules:
- "mc-single": one question, 3-4 answer options, exactly one marked correct.
- "mc-multi": one question, 4-5 answer options, two or more marked correct.
- "tf": a statement the learner marks True or False — no options array, just which is correct.
- "yn": a question the learner answers Yes or No — no options array, just which is correct.
- "text": a short-answer question with one clear expected answer (a few words, not a full sentence).`;

  const RESPONSE_SHAPE = `Respond ONLY with valid JSON, no markdown code fences, no other text, in exactly this shape:
{"questions":[
  {"type":"mc-single","text":"...","options":[{"text":"...","correct":true},{"text":"...","correct":false}]},
  {"type":"tf","text":"...","correct":true},
  {"type":"yn","text":"...","correct":false},
  {"type":"text","text":"...","expectedAnswer":"..."},
  {"type":"mc-multi","text":"...","options":[{"text":"...","correct":true},{"text":"...","correct":true},{"text":"...","correct":false}]}
]}`;

  function buildPrompt(source, level, types, count, retryNote){
    return `You are writing a real quiz for a hospitality staff live-training session on the platform DONE. Base every question directly on the content below — nothing invented, nothing generic. A question should only be answerable by someone who actually engaged with this material.

CONTENT:
${source}

DIFFICULTY LEVEL: ${LEVELS[level].label} — ${LEVELS[level].desc}

Write exactly ${count} questions, using only these question types, mixed reasonably across the set: ${types.join(', ')}.

${TYPE_RULES}
${retryNote || ''}
${RESPONSE_SHAPE}`;
  }

  async function callTextAPI(promptText){
    const response = await fetch('https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model:'claude-sonnet-4-6', max_tokens:3000, messages:[{ role:'user', content: promptText }] }),
    });
    if(!response.ok) throw new Error('API request failed (' + response.status + ')');
    const data = await response.json();
    const textBlock = (data.content||[]).find(b=>b.type==='text');
    if(!textBlock) throw new Error('No text in the response');
    return parseJsonReply(textBlock.text);
  }

  function mapToInternal(raw){
    if(!raw || !Array.isArray(raw.questions)) return [];
    return raw.questions.map(q=>{
      let answerSummary, options;
      if(q.type === 'text'){ answerSummary = q.expectedAnswer || ''; }
      else if(q.type === 'tf'){ answerSummary = q.correct ? 'True' : 'False'; options=[{text:'True',correct:q.correct===true},{text:'False',correct:q.correct===false}]; }
      else if(q.type === 'yn'){ answerSummary = q.correct ? 'Yes' : 'No'; options=[{text:'Yes',correct:q.correct===true},{text:'No',correct:q.correct===false}]; }
      else { options = q.options || []; answerSummary = options.filter(o=>o.correct).map(o=>o.text).join(', '); }
      return { type:q.type, text:q.text, answerSummary, options };
    }).filter(q=>q.text && q.answerSummary);
  }

  async function addToPool(quiz){
    const pool = (await Store.get(POOL_KEY)) || [];
    pool.unshift(quiz);
    await Store.set(POOL_KEY, pool);
    return pool;
  }

  function addOptionToSelect(selectId, quiz){
    const sel = document.getElementById(selectId);
    if(!sel) return;
    const opt = document.createElement('option');
    opt.value = quiz.id;
    opt.textContent = quiz.name + ' — ' + quiz.questions.length + ' questions';
    sel.appendChild(opt);
    sel.value = quiz.id;
  }

  async function generate(){
    document.getElementById('ltqai-error').classList.remove('show');
    const slot = SLOTS[activeSlot];
    if(!slot) return;
    const name = (document.getElementById('ltqai-name').value || '').trim();
    const desc = (document.getElementById('in-desc').value || '').trim();
    const extra = (document.getElementById('ltqai-prompt').value || '').trim();
    const types = selectedTypes();
    const count = Math.max(1, parseInt(document.getElementById('ltqai-count').value, 10) || 5);
    const level = activeLevel;

    if(!name){ showError('Give this quiz a name first.'); return; }
    if(!types.length){ showError('Pick at least one question type.'); return; }
    const source = desc ? (desc + (extra ? ('\n\nAdditional focus: ' + extra) : '')) : extra;
    if(!source){ showError('This session has no description — type what the quiz should cover first.'); return; }

    setLoading(true);
    try{
      const api = window.LiveTraining?.academyApi;
      if (api) {
        const body = new FormData();
        body.set('action', 'quiz_ai');
        body.set('prompt', source);
        body.set('level', level);
        body.set('count', Math.min(count, 15));
        for (const type of types) body.append('types', type === 'mc-single' ? 'single' : type);
        const result = await api.request({}, body);
        body.set('action', 'instant_quiz');
        body.set('quiz', JSON.stringify({title: name, questions: result.drafts.map(draft => ({
          text: draft.question, options: draft.answers, correct: draft.correct[0],
        }))}));
        const saved = await api.request({}, body);
        const select = document.getElementById(slot.selectId);
        select.parentElement.querySelector('[data-generated-quiz]')?.remove();
        const generated = document.createElement('button');
        generated.type = 'button';
        generated.className = 'field-input';
        generated.dataset.generatedQuiz = saved.id;
        generated.textContent = name + ' (' + result.drafts.length + ' questions) - Change';
        generated.onclick = () => {
          generated.remove();
          select.hidden = false;
          document.getElementById('in-ai-used').value = document.querySelector('[data-generated-quiz]') ? '1' : '0';
        };
        select.hidden = true;
        select.after(generated);
        document.getElementById('in-ai-used').value = '1';
        setLoading(false);
        close();
        App.stub('Quiz generated and selected.');
        return;
      }
      let raw = await callTextAPI(buildPrompt(source, level, types, count));
      let mapped = mapToInternal(raw);
      if(!mapped.length) throw new Error('No usable questions came back');
      if(mapped.length < count){
        const retryNote = `\nYour last attempt only produced ${mapped.length} usable questions. Write exactly ${count} this time.\n`;
        const raw2 = await callTextAPI(buildPrompt(source, level, types, count, retryNote));
        const mapped2 = mapToInternal(raw2);
        if(mapped2.length > mapped.length) mapped = mapped2;
      }

      const quiz = { id: 'ltq-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2,6), name, questions: mapped, aiGenerated: true, createdAt: Date.now() };
      await addToPool(quiz);
      addOptionToSelect(slot.selectId, quiz);
      { const flag = document.getElementById('in-ai-used'); if(flag) flag.value = '1'; }

      setLoading(false);
      close();
      const toast = document.getElementById('app-toast');
      if(toast){
        toast.innerHTML = '<b>✨ "' + name + '" generated</b> — ' + mapped.length + ' questions, ready to reuse on any session.';
        toast.classList.add('show');
        setTimeout(()=>toast.classList.remove('show'), 2800);
      }
    } catch(e){
      setLoading(false);
      showError("Couldn't generate that quiz — " + (e.message || 'something went wrong') + '. Try again.');
    }
  }

  return { open, close, setLevel, syncSelectAll, toggleSelectAll, generate };
})();

