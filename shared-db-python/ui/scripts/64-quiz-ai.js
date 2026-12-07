/* =====================================================================
   QUIZ AI — generates a real batch of questions for Question Builder.
   Prefers the session's description; if there is none, extracts real
   frames from the uploaded video and asks the API to infer the content
   from what's actually visible. Either way, this is real API content,
   not templated filler.
   ===================================================================== */
window.QuizAI = (function(){
  const TYPE_OPTIONS = [
    { key:'mc-single', label:'Multiple choice - 1 answer correct' },
    { key:'mc-multi', label:'Multiple choice - select all correct answers' },
    { key:'tf', label:'True/False' },
    { key:'yn', label:'Yes/No' },
    { key:'text', label:'Text' },
  ];
  const LEVELS = {
    basic:        { label:'Basic',        desc:'Simple recall' },
    intermediate: { label:'Intermediate', desc:'Applies the material' },
    advanced:     { label:'Advanced',     desc:'Scenario-based' },
  };
  const MIN_QUESTIONS = 7;
  let activeLevel = 'intermediate';

  function escHtml(s){ return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  function ensureModal(){
    if(document.getElementById('qbai-scrim')) return;
    const el = document.createElement('div');
    el.id = 'qbai-scrim';
    el.innerHTML = `
      <div class="qbai-panel" onclick="event.stopPropagation()">
        <div class="qbai-head">
          <div><b>✨ AI Assist — Generate Quiz</b><span>Real questions, written from this session's content</span></div>
          <button class="aia-close" onclick="QuizAI.close()" aria-label="Close">✕</button>
        </div>
        <div class="qbai-body">
          <div class="qbai-source-note" id="qbai-source-note"></div>

          <span class="qbai-section-label">Select learning content level</span>
          <div class="aia-level-row" id="qbai-level-row" style="margin-bottom:20px;">
            <button type="button" class="aia-level-opt" data-level="basic" onclick="QuizAI.setLevel('basic')"><b>Basic</b><span>Simple recall</span></button>
            <button type="button" class="aia-level-opt active" data-level="intermediate" onclick="QuizAI.setLevel('intermediate')"><b>Intermediate</b><span>Applies the material</span></button>
            <button type="button" class="aia-level-opt" data-level="advanced" onclick="QuizAI.setLevel('advanced')"><b>Advanced</b><span>Scenario-based</span></button>
          </div>

          <span class="qbai-section-label">Select quiz question types that you would like to include in the quiz</span>
          <div class="qbai-type-list" id="qbai-type-list">
            ${TYPE_OPTIONS.map(t=>`<label class="qbai-type-opt"><input type="checkbox" value="${t.key}" checked onchange="QuizAI.syncSelectAll()">${t.label}</label>`).join('')}
          </div>
          <label class="qbai-select-all"><input type="checkbox" id="qbai-select-all" checked onchange="QuizAI.toggleSelectAll(this.checked)">Select All</label>

          <div class="qbai-count-row">
            <span class="qbai-section-label" style="margin:0;">Select minimum number of questions per quiz</span>
            <input type="number" id="qbai-count" value="${MIN_QUESTIONS}" min="${MIN_QUESTIONS}" max="30">
            <span>Minimum ${MIN_QUESTIONS} questions per quiz.</span>
          </div>

          <div class="qbai-error" id="qbai-error"></div>
        </div>
        <div class="qbai-foot">
          <button class="qbai-cancel" onclick="QuizAI.close()">Cancel</button>
          <button class="qbai-generate" id="qbai-generate-btn" onclick="QuizAI.generate()">
            <span class="qbai-spinner"></span><span class="qbai-label">✨ Generate Quiz</span>
          </button>
        </div>
      </div>`;
    document.body.appendChild(el);
    el.addEventListener('click', close);
  }

  function setLevel(key){
    activeLevel = key;
    document.querySelectorAll('#qbai-level-row .aia-level-opt').forEach(b=>b.classList.toggle('active', b.dataset.level===key));
  }

  function selectedTypes(){
    return Array.from(document.querySelectorAll('#qbai-type-list input:checked')).map(i=>i.value);
  }
  function syncSelectAll(){
    const all = document.querySelectorAll('#qbai-type-list input').length;
    const checked = document.querySelectorAll('#qbai-type-list input:checked').length;
    document.getElementById('qbai-select-all').checked = (all === checked);
  }
  function toggleSelectAll(on){
    document.querySelectorAll('#qbai-type-list input').forEach(i=> i.checked = on);
    document.getElementById('qbai-select-all').checked = on;
  }

  function open(){
    ensureModal();
    const ctx = QuestionBuilder.getSessionContext();
    const note = document.getElementById('qbai-source-note');
    if(ctx.videoFile){
      note.innerHTML = `🎥 <span>Generating from the actual <b>uploaded video</b> ("${escHtml(ctx.videoFile.name)}") — the video is what learners watch, so it takes priority over the written description.</span>`;
    } else if(ctx.desc && ctx.videoLink){
      note.innerHTML = `📄🔗 <span>Generating from the description, written to match the <b>linked video</b> — the questions are built to be answerable specifically from watching it.</span>`;
    } else if(ctx.desc){
      note.innerHTML = `📄 <span>Generating from this session's <b>description and learning objectives</b>.</span>`;
    } else if(ctx.videoLink){
      note.innerHTML = `🔗 <span>This session has a linked video, but no uploaded file or description to generate from directly — describe what the video covers below.</span>`;
    } else {
      note.innerHTML = `⚠️ <span>This session has no description and no video yet — add one of those first, then come back here.</span>`;
    }
    document.getElementById('qbai-error').classList.remove('show');
    document.getElementById('qbai-count').value = MIN_QUESTIONS;
    setLevel('intermediate');
    toggleSelectAll(true);
    document.getElementById('qbai-scrim').classList.add('open');
  }
  function close(){
    const el = document.getElementById('qbai-scrim');
    if(el) el.classList.remove('open');
  }

  function showError(msg){
    const el = document.getElementById('qbai-error');
    el.textContent = msg;
    el.classList.add('show');
  }
  function setLoading(on){
    const btn = document.getElementById('qbai-generate-btn');
    btn.disabled = on;
    btn.classList.toggle('loading', on);
  }

  function parseJsonReply(text){
    const cleaned = text.replace(/^```json\s*|^```\s*|```\s*$/gim, '').trim();
    return JSON.parse(cleaned);
  }

  // ----- Real frame extraction from an uploaded video File, for the
  // no-text case. Samples evenly across the duration; each frame is
  // sent to the API as a real image for it to actually look at. -----
  function extractFrames(file, count){
    return new Promise((resolve, reject)=>{
      const video = document.createElement('video');
      video.preload = 'metadata';
      video.muted = true;
      video.playsInline = true;
      const url = URL.createObjectURL(file);
      video.src = url;

      const frames = [];
      let idx = 0;
      let timestamps = [];
      let settled = false;

      function cleanup(){ URL.revokeObjectURL(url); clearTimeout(timeoutId); }
      function fail(err){ if(settled) return; settled = true; cleanup(); reject(err); }
      function succeed(val){ if(settled) return; settled = true; cleanup(); resolve(val); }

      // Belt-and-suspenders: if metadata never loads at all (corrupt
      // file, unsupported codec, browser quirk), don't leave the
      // Generate button stuck spinning forever.
      const timeoutId = setTimeout(()=> fail(new Error('That video took too long to read')), 15000);

      video.addEventListener('error', ()=> fail(new Error('Could not read that video file')));

      video.addEventListener('loadedmetadata', ()=>{
        const duration = video.duration;
        if(!isFinite(duration) || duration <= 0){ fail(new Error("Could not read that video's length")); return; }
        const n = Math.min(count, Math.max(2, Math.floor(duration)));
        timestamps = Array.from({length:n}, (_,i)=> (duration * (i+1)) / (n+1));
        seekNext();
      });

      function seekNext(){
        if(idx >= timestamps.length){ succeed(frames); return; }
        video.currentTime = timestamps[idx];
      }

      video.addEventListener('seeked', ()=>{
        const canvas = document.createElement('canvas');
        canvas.width = Math.min(video.videoWidth || 640, 640);
        canvas.height = Math.round(canvas.width * ((video.videoHeight||360)/(video.videoWidth||640)));
        const ctx2d = canvas.getContext('2d');
        ctx2d.drawImage(video, 0, 0, canvas.width, canvas.height);
        const dataUrl = canvas.toDataURL('image/jpeg', 0.72);
        frames.push(dataUrl.split(',')[1]);
        idx++;
        seekNext();
      });
    });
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

  function buildTextPrompt(desc, level, types, count, retryNote, hasLinkedVideo){
    const videoNote = hasLinkedVideo
      ? "\nThis content is the script/basis for a real training video the learner watches — not just a page they read. Write every question as something only answerable by someone who watched a real presentation of this material: reference what would be shown, said, or demonstrated, not abstract facts from a document."
      : '';
    return `You are writing a real quiz for a hospitality staff training session on the platform DONE. Base every question directly on the session content below — nothing invented, nothing generic. A question should only be answerable by someone who actually engaged with this material.

SESSION CONTENT:
${desc}
${videoNote}

DIFFICULTY LEVEL: ${LEVELS[level].label} — ${LEVELS[level].desc}

Write exactly ${count} questions, using only these question types, mixed reasonably across the set: ${types.join(', ')}.

${TYPE_RULES}
${retryNote || ''}
${RESPONSE_SHAPE}`;
  }

  function buildVideoPrompt(level, types, count, retryNote){
    return `You are writing a real quiz for a hospitality staff training video on the platform DONE. Attached are several frames sampled across the video. Infer what the training is actually teaching from what's visible — setting, equipment, actions, on-screen text, body language — and write questions that only someone who watched this video could answer confidently.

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

  async function callVisionAPI(promptText, frames){
    const content = [
      { type:'text', text: promptText },
      ...frames.map(f=>({ type:'image', source:{ type:'base64', media_type:'image/jpeg', data:f } })),
    ];
    const response = await fetch('https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model:'claude-sonnet-4-6', max_tokens:3000, messages:[{ role:'user', content }] }),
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
      if(q.type === 'text'){
        answerSummary = q.expectedAnswer || '';
      } else if(q.type === 'tf'){
        answerSummary = q.correct ? 'True' : 'False';
        options = [{ text:'True', correct: q.correct===true }, { text:'False', correct: q.correct===false }];
      } else if(q.type === 'yn'){
        answerSummary = q.correct ? 'Yes' : 'No';
        options = [{ text:'Yes', correct: q.correct===true }, { text:'No', correct: q.correct===false }];
      } else {
        options = q.options || [];
        answerSummary = options.filter(o=>o.correct).map(o=>o.text).join(', ');
      }
      return { type:q.type, time:'0.5 Minutes', text:q.text, answerSummary, options };
    }).filter(q=>q.text && q.answerSummary);
  }

  async function generate(){
    document.getElementById('qbai-error').classList.remove('show');
    const ctx = QuestionBuilder.getSessionContext();
    const types = selectedTypes();
    const count = Math.max(MIN_QUESTIONS, parseInt(document.getElementById('qbai-count').value, 10) || MIN_QUESTIONS);
    const level = activeLevel;

    if(!types.length){ showError('Pick at least one question type.'); return; }
    if(!ctx.desc && !ctx.videoFile){ showError('This session has no description and no video to generate from — add one first.'); return; }

    setLoading(true);
    try{
      let raw;
      if(ctx.videoFile){
        // The video is what learners actually watch — it takes priority over the written description whenever a real file exists.
        const frames = await extractFrames(ctx.videoFile, 6);
        if(!frames.length) throw new Error("Couldn't extract any frames from that video");
        raw = await callVisionAPI(buildVideoPrompt(level, types, count), frames);
      } else {
        raw = await callTextAPI(buildTextPrompt(ctx.desc, level, types, count, '', !!ctx.videoLink));
      }
      let mapped = mapToInternal(raw);
      if(!mapped.length) throw new Error('No usable questions came back');

      if(mapped.length < count){
        // Short by a few — one retry calling out the shortfall, rather than looping indefinitely.
        const retryNote = `\nYour last attempt only produced ${mapped.length} usable questions. Write exactly ${count} this time.\n`;
        const raw2 = ctx.videoFile
          ? await callVisionAPI(buildVideoPrompt(level, types, count, retryNote), await extractFrames(ctx.videoFile, 6))
          : await callTextAPI(buildTextPrompt(ctx.desc, level, types, count, retryNote, !!ctx.videoLink));
        const mapped2 = mapToInternal(raw2);
        if(mapped2.length > mapped.length) mapped = mapped2;
      }

      QuestionBuilder.addGeneratedQuestions(mapped);
      setLoading(false);
      close();
      const toast = document.getElementById('app-toast');
      if(toast){
        toast.innerHTML = '<b>✨ ' + mapped.length + ' questions generated</b> — here they are for review.';
        toast.classList.add('show');
        setTimeout(()=>toast.classList.remove('show'), 2800);
      }
      QuizPreview.open(1);
    } catch(e){
      setLoading(false);
      showError("Couldn't generate the quiz — " + (e.message || 'something went wrong') + '. Try again, or add questions manually.');
    }
  }

  return { open, close, setLevel, syncSelectAll, toggleSelectAll, generate };
})();

