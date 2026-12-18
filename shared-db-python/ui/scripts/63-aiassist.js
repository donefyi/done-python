/* =====================================================================
   AI ASSIST — generates a real, complete training session (objective,
   a narrative sized to the chosen level, and key-point bullets) from a
   short prompt, using the real Anthropic API (no key needed here — the
   platform handles that). Built generically so the same modal can
   target any session-creation form; only the Orientation Sessions form
   is wired to it so far.
   ===================================================================== */
window.AIAssist = (function(){
  const CONTEXTS = {
    orientation: { kind:'session', titleId:'os-title', descId:'os-desc', label:'Orientation session',
      caption:'Describe the session — AI writes the full lesson',
      buildPlaceholder: (data)=>{
        const program = (data && data.program || '').trim();
        return program ? `e.g. A session for new hires in the ${program} program, covering…` : 'e.g. A session on food safety and handwashing for new kitchen staff';
      } },
    livetraining: { kind:'session', titleId:'in-title', descId:'in-desc', label:'Live Training session',
      caption:'Describe the session — AI writes the full lesson',
      buildPlaceholder: (data)=>{
        const title = (data && data.title || '').trim();
        const isRealTitle = title && title !== 'New Menu Walkthrough';
        return isRealTitle ? `e.g. A live session on "${title}", covering…` : 'e.g. A session on food safety and handwashing for new kitchen staff';
      } },
    jd: { kind:'jd', label:'Job Description',
      caption:'Describe the role — AI writes the job description',
      buildPlaceholder: (data)=>{
        const dept = (data && data.deptName || '').trim();
        const prog = (data && data.progTitle || '').trim();
        if(prog && dept) return `e.g. A ${prog} role in the ${dept} department, responsible for…`;
        if(prog) return `e.g. A ${prog} role, responsible for…`;
        if(dept) return `e.g. A role in the ${dept} department, responsible for…`;
        return 'e.g. A line cook responsible for prepping and cooking menu items during dinner service';
      } },
  };
  const LEVELS = {
    basic:        { label:'Basic',        min:100, max:150 },
    intermediate: { label:'Intermediate', min:140, max:250 },
    advanced:     { label:'Advanced',     min:220, max:500 },
  };
  let activeContext = null;
  let activeForm = null;
  let activeLevel = 'intermediate';

  function ensureModal(){
    if(document.getElementById('ai-assist-scrim')) return;
    const el = document.createElement('div');
    el.id = 'ai-assist-scrim';
    el.innerHTML = `
      <div class="aia-panel" onclick="event.stopPropagation()">
        <div class="aia-head">
          <div><b>✨ AI Assist</b><span id="aia-modal-caption">Describe the session — AI writes the full lesson</span></div>
          <button class="aia-close" onclick="AIAssist.close()" aria-label="Close">✕</button>
        </div>
        <div class="aia-body">
          <textarea id="aia-prompt" placeholder="e.g. A session on food safety and handwashing for new kitchen staff"></textarea>
          <p class="aia-hint">Be as specific as you like — audience, tone, what they should walk away knowing. You can always edit the result afterward.</p>
          <span class="aia-level-label">Select learning content level</span>
          <div class="aia-level-row" id="aia-level-row">
            <button type="button" class="aia-level-opt" data-level="basic" onclick="AIAssist.setLevel('basic')"><b>Basic</b><span>100–150 words</span></button>
            <button type="button" class="aia-level-opt active" data-level="intermediate" onclick="AIAssist.setLevel('intermediate')"><b>Intermediate</b><span>140–250 words</span></button>
            <button type="button" class="aia-level-opt" data-level="advanced" onclick="AIAssist.setLevel('advanced')"><b>Advanced</b><span>220–500 words</span></button>
          </div>
          <div class="aia-error" id="aia-error"></div>
        </div>
        <div class="aia-foot">
          <button class="aia-cancel" onclick="AIAssist.close()">Cancel</button>
          <button class="aia-generate" id="aia-generate-btn" onclick="AIAssist.generate()">
            <span class="aia-spinner"></span><span class="aia-label">✨ Generate</span>
          </button>
        </div>
      </div>`;
    document.body.appendChild(el);
    el.addEventListener('click', close);
  }

  function setLevel(key){
    activeLevel = key;
    document.querySelectorAll('.aia-level-opt').forEach(b=>b.classList.toggle('active', b.dataset.level === key));
  }

  function open(contextKey, data){
    const ctx = CONTEXTS[contextKey];
    if(!ctx){ App.stub('AI Assist for this form'); return; }
    activeContext = ctx;
    activeForm = data?.form || null;
    ensureModal();
    document.getElementById('aia-prompt').value = '';
    document.getElementById('aia-prompt').placeholder = ctx.buildPlaceholder ? ctx.buildPlaceholder(data) : (ctx.placeholder || '');
    document.getElementById('aia-modal-caption').textContent = ctx.caption;
    document.getElementById('aia-error').classList.remove('show');
    setLevel('intermediate');
    document.getElementById('ai-assist-scrim').classList.add('open');
    setTimeout(()=> document.getElementById('aia-prompt').focus(), 100);
  }
  function close(){
    const el = document.getElementById('ai-assist-scrim');
    if(el) el.classList.remove('open');
  }

  function showError(msg){
    const el = document.getElementById('aia-error');
    el.textContent = msg;
    el.classList.add('show');
  }

  function setLoading(on){
    const btn = document.getElementById('aia-generate-btn');
    btn.disabled = on;
    btn.classList.toggle('loading', on);
  }

  // Strips markdown code fences if the model wraps its JSON in them
  // despite being asked not to — cheap insurance, costs nothing to keep.
  function parseJsonReply(text){
    const cleaned = text.replace(/^```json\s*|^```\s*|```\s*$/gim, '').trim();
    return JSON.parse(cleaned);
  }

  function wordCount(text){ return ((text||'').trim().match(/\S+/g) || []).length; }

  function buildSessionPrompt(userPrompt, level, retryNote){
    return `You are writing a real, complete hospitality staff training session for a platform called DONE. This is the actual content a learner will read to learn the material — not a summary or a teaser. Be specific and practical: real steps, real examples, real reasoning, the way an experienced trainer would actually explain it. Avoid generic filler like "it is important to..." — teach the thing.

Topic: ${userPrompt}

Write these four parts:

1. TITLE — a short, clear session title (under 10 words, no quotation marks).

2. OBJECTIVE — one or two sentences stating exactly what the learner will know or be able to do after this session. This does not count toward the word count below.

3. NARRATIVE — the actual lesson content, in flowing prose (paragraphs, not bullets). This is the part the learner reads to actually learn the material — go into real detail: specific steps, correct technique, common mistakes, why it matters. Must be between ${level.min} and ${level.max} words — this is a hard requirement, count carefully before answering.

4. KEY POINTS — 3 to 6 short bullet points summarizing the most important takeaways from the narrative. These do not count toward the word count above.
${retryNote || ''}
Respond ONLY with valid JSON, no markdown code fences, no other text, in exactly this shape:
{"title": "...", "objective": "...", "narrative": "...", "keyPoints": ["...", "..."]}`;
  }

  function buildJDPrompt(userPrompt, level, retryNote){
    return `You are writing a real, usable job description for a hospitality role on the platform DONE — not a summary or a teaser. Be specific and practical, the way an experienced operations or HR lead would actually write one.

Role: ${userPrompt}

Write these seven parts:

1. TITLE — a clear, standard job title for this role (a few words, no quotation marks).

2. REPORTS TO — the job title this role reports to (one line, e.g. "Head Chef"). Does not count toward the word count below.

3. WORKS WITH — the teams or roles this person works with day to day (one line). Does not count toward the word count below.

4. QUALITIES — 6 to 10 short traits or qualities looked for in this role (single words or very short phrases, e.g. "Fired up", "Great with people"). Does not count toward the word count below.

5. QUOTE — one short, memorable line that captures the spirit of doing this job well (under 20 words, no quotation marks in your answer). Does not count toward the word count below.

6. CADENCE — real, specific activities this role actually does, split into four tiers: daily (mindset/presence — 1-2 items), weekly (2-4 items), monthly (1-3 items), quarterly (1-3 items). Each item is a short phrase, not a sentence. Does not count toward the word count below.

7. SUMMARY — the role's real day-to-day responsibilities, in flowing prose (paragraphs, not bullets). Go into real detail: specific duties, standards expected, what doing this job well actually looks like. Must be between ${level.min} and ${level.max} words — this is a hard requirement, count carefully before answering.
${retryNote || ''}
Respond ONLY with valid JSON, no markdown code fences, no other text, in exactly this shape:
{"title": "...", "reportsTo": "...", "worksWith": "...", "qualities": ["...", "..."], "quote": "...", "cadence": {"daily": ["..."], "weekly": ["...", "..."], "monthly": ["..."], "quarterly": ["..."]}, "summary": "..."}`;
  }

  async function callSessionAPI(promptText, form){
    const liveApi = !form && window.LiveTraining?.academyApi;
    if (liveApi) {
      const body = new FormData();
      body.set('action', 'description_ai');
      body.set('prompt', promptText);
      const result = await liveApi.request({}, body);
      return parseJsonReply((result.content || []).find(block => block.type === 'text')?.text || '');
    }
    const data = form && new FormData();
    if (form) {
      data.set('csrfmiddlewaretoken', form.elements.csrfmiddlewaretoken.value);
      data.set('selection', form.elements.selection.value);
      data.set('action', 'ai');
      data.set('prompt', promptText);
    }
    const response = await fetch(form ? form.getAttribute('action') : 'https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: form ? {} : { 'Content-Type': 'application/json' },
      body: form ? data : JSON.stringify({
        model: 'claude-sonnet-4-6',
        max_tokens: 1200,
        messages: [{ role: 'user', content: promptText }],
      }),
    });
    const result = await response.json();
    if(!response.ok) throw new Error(result.error || 'API request failed (' + response.status + ')');
    const textBlock = (result.content || []).find(b=>b.type === 'text');
    if(!textBlock) throw new Error('No text in the response');
    const parsed = parseJsonReply(textBlock.text);
    if(!parsed.title || !parsed.objective || !parsed.narrative || !Array.isArray(parsed.keyPoints)){
      throw new Error('Response was missing a required part');
    }
    return parsed;
  }

  async function callJDAPI(promptText){
    const response = await fetch('https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        model: 'claude-sonnet-4-6',
        max_tokens: 1200,
        messages: [{ role: 'user', content: promptText }],
      }),
    });
    if(!response.ok) throw new Error('API request failed (' + response.status + ')');
    const data = await response.json();
    const textBlock = (data.content || []).find(b=>b.type === 'text');
    if(!textBlock) throw new Error('No text in the response');
    const parsed = parseJsonReply(textBlock.text);
    if(!parsed.title || !parsed.reportsTo || !parsed.worksWith || !parsed.summary || !Array.isArray(parsed.qualities) || !parsed.cadence){
      throw new Error('Response was missing a required part');
    }
    return parsed;
  }

  function formatDescription(parsed){
    const bullets = parsed.keyPoints.map(p=>'• ' + p).join('\n');
    return `Learning Objective: ${parsed.objective}\n\n${parsed.narrative}\n\nKey Points:\n${bullets}`;
  }

  async function generate(){
    const promptEl = document.getElementById('aia-prompt');
    const userPrompt = (promptEl.value || '').trim();
    document.getElementById('aia-error').classList.remove('show');
    if(!userPrompt){ showError('Describe what this should cover first.'); return; }
    if(!activeContext) return;
    const level = LEVELS[activeLevel];
    const form = activeForm;
    const context = activeContext;

    setLoading(true);
    try{
      if(activeContext.kind === 'jd'){
        let parsed = await callJDAPI(buildJDPrompt(userPrompt, level));
        let count = wordCount(parsed.summary);
        if(count < level.min || count > level.max){
          const retryNote = `\nYour last attempt was ${count} words, which is ${count < level.min ? 'too short' : 'too long'}. Write between ${level.min} and ${level.max} words this time — no more, no less.\n`;
          parsed = await callJDAPI(buildJDPrompt(userPrompt, level, retryNote));
        }
        const titleEl = document.getElementById('jd-title');
        if(titleEl && !titleEl.value.trim()) titleEl.value = parsed.title;
        document.getElementById('jd-reportsto').value = parsed.reportsTo;
        document.getElementById('jd-workswith').value = parsed.worksWith;
        document.getElementById('jd-qualities').value = (parsed.qualities||[]).join(', ');
        document.getElementById('jd-quote').value = parsed.quote || '';
        const cad = parsed.cadence || {};
        document.getElementById('jd-daily').value = (cad.daily||[]).join('\n');
        document.getElementById('jd-weekly').value = (cad.weekly||[]).join('\n');
        document.getElementById('jd-monthly').value = (cad.monthly||[]).join('\n');
        document.getElementById('jd-quarterly').value = (cad.quarterly||[]).join('\n');
        document.getElementById('jd-summary').value = parsed.summary;

        setLoading(false);
        close();
        const toast = document.getElementById('app-toast');
        if(toast){
          toast.innerHTML = '<b>✨ Job Description drafted by AI</b> — review and adjust before saving.';
          toast.classList.add('show');
          setTimeout(()=>toast.classList.remove('show'), 2600);
        }
        return;
      }

      let parsed = await callSessionAPI(buildSessionPrompt(userPrompt, level), form);
      let count = wordCount(parsed.narrative);

      // The model doesn't always hit an exact count on the first try —
      // one retry with the miss called out explicitly, then accept
      // whatever comes back rather than looping indefinitely.
      if(count < level.min || count > level.max){
        const retryNote = `\nYour last attempt was ${count} words, which is ${count < level.min ? 'too short' : 'too long'}. Write between ${level.min} and ${level.max} words this time — no more, no less.\n`;
        parsed = await callSessionAPI(buildSessionPrompt(userPrompt, level, retryNote), form);
      }

      const titleEl = form ? form.elements.title : document.getElementById(context.titleId);
      const descEl = form ? form.elements.description : document.getElementById(context.descId);
      if(titleEl && !titleEl.value.trim()) titleEl.value = parsed.title;
      if(form){
        form.elements.objectives.value = parsed.objective;
        descEl.value = parsed.narrative + '\n\nKey Points:\n' + parsed.keyPoints.map(point => '• ' + point).join('\n');
        const editor = form.querySelector('[data-session-description]');
        if (editor) {
          editor.textContent = descEl.value;
          editor.dispatchEvent(new Event('input', { bubbles: true }));
        }
      } else if(descEl) descEl.value = formatDescription(parsed);
      if(activeContext.titleId === 'in-title'){ const flag = document.getElementById('in-ai-used'); if(flag) flag.value = '1'; }

      setLoading(false);
      close();
      const toast = document.getElementById('app-toast');
      if(toast){
        toast.innerHTML = '<b>✨ Session drafted by AI</b> — review and adjust before saving.';
        toast.classList.add('show');
        setTimeout(()=>toast.classList.remove('show'), 2600);
      }
    } catch(e){
      setLoading(false);
      showError("Couldn't generate that — " + (e.message || 'something went wrong') + ". Try rephrasing, or write it yourself.");
    }
  }

  return { open, close, generate, setLevel };
})();

/* =====================================================================
   ACADEMY WIKI module
   ===================================================================== */
