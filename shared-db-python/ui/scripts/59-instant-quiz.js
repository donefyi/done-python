/* =====================================================================
   INSTANT QUIZ module (Live Training) — build a quiz with photos in
   minutes, generate a QR code, staff scan it and play on their phone.
   The take-quiz player reuses the app's existing .qz-* quiz-player
   classes (defined for the main Quiz module) so it looks and feels
   identical to every other quiz in the app.
   ===================================================================== */
window.InstantQuiz = (function(){
  let questions = [];   // builder state: [{id, text, image, options:[{text}], correctIdx}]
  let library = [];     // generated quizzes: [{id, title, questions:[{text,image,options,correct}], createdAt}]
  let completions = []; // every finished attempt: [{id, quizId, title, correctCount, total, score, perfect, date}]
  let lastId = null;
  let qCounter = 0;

  function uid(){ return 'q' + (++qCounter) + '-' + Date.now().toString(36); }
  function esc(s){ return (s||'').replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;'); }

  function blankQuestion(){
    return { id: uid(), text:'', image:null, options:[{text:''},{text:''}], correctIdx:0 };
  }
  function findQ(qid){ return questions.find(q=>q.id===qid); }
  function findQuiz(id){ return library.find(q=>q.id===id); }

  // ---------------- Builder ----------------
  function addQuestion(){
    questions.push(blankQuestion());
    renderQuestions();
    renderPhonePreview();
    updateGenerateState();
  }
  function removeQuestion(qid){
    const q = questions.find(x=>x.id===qid);
    questions = questions.filter(q=>q.id!==qid);
    renderQuestions();
    renderPhonePreview();
    updateGenerateState();
    if(q) DeleteLog.softDelete('Instant Quiz — question', q.text || '(untitled question)', '', ()=>{ questions.push(q); renderQuestions(); renderPhonePreview(); updateGenerateState(); });
  }
  function onTitleInput(){ updateGenerateState(); }
  function updateQuestionText(qid, val){
    const q = findQ(qid); if(!q) return;
    q.text = val;
    renderPhonePreview();
    updateGenerateState();
  }
  function updateOptionText(qid, idx, val){
    const q = findQ(qid); if(!q) return;
    q.options[idx].text = val;
    renderPhonePreview();
    updateGenerateState();
  }
  function setCorrect(qid, idx){
    const q = findQ(qid); if(!q) return;
    q.correctIdx = idx;
    renderQuestions();
    renderPhonePreview();
  }
  function addOption(qid){
    const q = findQ(qid); if(!q || q.options.length>=4) return;
    q.options.push({text:''});
    renderQuestions();
  }
  function removeOption(qid, idx){
    const q = findQ(qid); if(!q || q.options.length<=2) return;
    q.options.splice(idx,1);
    if(q.correctIdx>=q.options.length || q.correctIdx===idx) q.correctIdx = 0;
    renderQuestions();
    renderPhonePreview();
    updateGenerateState();
  }
  function handleImageUpload(qid, input){
    const file = input.files && input.files[0];
    if(!file) return;
    if(!file.type.startsWith('image/')){ App.stub('Please choose an image file'); return; }
    const reader = new FileReader();
    reader.onload = e=>{
      const q = findQ(qid); if(!q) return;
      q.image = e.target.result;
      q.imageFile = file;
      renderQuestions();
      renderPhonePreview();
    };
    reader.readAsDataURL(file);
  }
  function removeImage(qid){
    const q = findQ(qid); if(!q) return;
    q.image = null;
    renderQuestions();
    renderPhonePreview();
  }

  function renderQuestions(){
    const el = document.getElementById('iq-questions');
    if(!el) return;
    el.innerHTML = questions.map((q,i)=>`
      <div class="iq-qcard">
        <div class="iq-qhead">
          <div class="iq-qnum"><div class="b">${i+1}</div><span>Question</span></div>
          <div class="iq-qdel" onclick="InstantQuiz.removeQuestion('${q.id}')" title="Remove question">🗑</div>
        </div>
        <input class="iq-qtext" type="text" placeholder="Type your question…" value="${esc(q.text)}" oninput="InstantQuiz.updateQuestionText('${q.id}', this.value)">
        <div class="iq-img-row">
          <div class="iq-img-drop" onclick="document.getElementById('iq-file-${q.id}').click()">${q.image ? `<img src="${q.image}">` : '📷'}</div>
          <input type="file" accept="image/*" id="iq-file-${q.id}" style="display:none;" onchange="InstantQuiz.handleImageUpload('${q.id}', this)">
          <div class="iq-img-txt">
            ${q.image
              ? `<b>Photo added</b>Great for spotting the right plating, tool, or setup.<span class="iq-img-remove" onclick="InstantQuiz.removeImage('${q.id}')">Remove photo</span>`
              : `<b>Add a photo (optional)</b>Show a dish, a setup, a hazard — anything staff should recognize.`}
          </div>
        </div>
        <div class="iq-opts">
          ${q.options.map((opt,idx)=>`
            <div class="iq-opt-row">
              <div class="iq-opt-radio ${q.correctIdx===idx?'correct':''}" onclick="InstantQuiz.setCorrect('${q.id}',${idx})" title="Mark as the correct answer">${q.correctIdx===idx?'✓':''}</div>
              <input class="iq-opt-input" type="text" placeholder="Answer option ${idx+1}" value="${esc(opt.text)}" oninput="InstantQuiz.updateOptionText('${q.id}',${idx},this.value)">
              ${q.options.length>2 ? `<div class="iq-opt-del" onclick="InstantQuiz.removeOption('${q.id}',${idx})" title="Remove option">✕</div>` : ''}
            </div>`).join('')}
        </div>
        ${q.options.length<4 ? `<div class="iq-opt-add" onclick="InstantQuiz.addOption('${q.id}')">+ Add another option</div>` : ''}
        <div class="iq-correct-hint">Tap the circle next to the <b>correct answer</b>.</div>
      </div>
    `).join('');
  }

  function renderPhonePreview(){
    const el = document.getElementById('iq-phone-preview');
    if(!el) return;
    const q = questions.find(x=>x.text.trim() || x.options.some(o=>o.text.trim()));
    if(!q){
      el.innerHTML = `<div class="iq-phone-empty">Start typing your first question to see how it'll look on staff's phones.</div>`;
      return;
    }
    el.innerHTML = `
      ${q.image ? `<div class="iq-phone-img"><img src="${q.image}"></div>` : ''}
      <div class="iq-phone-q">${esc(q.text) || 'Your question will appear here…'}</div>
      ${q.options.filter(o=>o.text.trim()).map(o=>`<div class="iq-phone-opt">${esc(o.text)}</div>`).join('') || '<div class="iq-phone-opt" style="opacity:.5;">Answer options…</div>'}
    `;
  }

  function isQuestionComplete(q){
    return !!(q.text.trim() && q.options.filter(o=>o.text.trim()).length>=2 && q.options[q.correctIdx] && q.options[q.correctIdx].text.trim());
  }
  function updateGenerateState(){
    const titleEl = document.getElementById('iq-title');
    const title = titleEl ? titleEl.value : '';
    const complete = questions.length>0 && questions.every(isQuestionComplete);
    const ready = !!(title.trim() && complete);
    const btn = document.getElementById('iq-generate-btn');
    const note = document.getElementById('iq-generate-note');
    if(btn) btn.disabled = !ready;
    if(note) note.textContent = ready
      ? questions.length + ' question' + (questions.length>1?'s':'') + ' ready — generate when you are.'
      : 'Add a title and finish every question (text + a marked correct answer) to generate.';
  }

  // ---------------- Generate + QR ----------------
  function quizUrl(id){
    const saved = findQuiz(id);
    if (saved?.url) return new URL(saved.url, location.origin).href;
    try { return location.origin + location.pathname + '#livetraining/quiz/' + id; }
    catch(e){ return '#livetraining/quiz/' + id; }
  }
  function renderQR(containerId, text, size){
    const el = document.getElementById(containerId);
    if(!el) return;
    el.innerHTML = '';
    try { new QRCode(el, { text, width:size, height:size, colorDark:'#0A1F3A', colorLight:'#ffffff', correctLevel: QRCode.CorrectLevel.M }); }
    catch(e){ el.innerHTML = '<div style="font-size:9px; color:var(--ink-400); padding:6px; text-align:center;">QR preview unavailable — download/print still work.</div>'; }
  }

  async function generate(){
    const titleEl = document.getElementById('iq-title');
    const title = titleEl.value.trim();
    if(!title || !questions.length || !questions.every(isQuestionComplete)){
      App.stub('Finish the title and every question first');
      return;
    }
    const quiz = {
      id: 'iq-' + Date.now().toString(36),
      title,
      questions: questions.map(q=>({
        text: q.text.trim(),
        image: q.image,
        options: q.options.map(o=>o.text.trim()),
        correct: q.correctIdx,
      })),
      createdAt: new Date().toISOString(),
    };
    const api = window.LiveTraining?.academyApi;
    if (api) {
      const button = document.getElementById('iq-generate-btn');
      const body = new FormData();
      body.set('action', 'instant_quiz');
      body.set('quiz', JSON.stringify({title, questions: quiz.questions.map(({text, options, correct}) => ({
        text, options, correct,
      }))}));
      questions.forEach((question, index) => {
        if (question.image && question.imageFile) body.set('image_' + index, question.imageFile);
      });
      button.disabled = true;
      try {
        Object.assign(quiz, await api.request({}, body));
        LiveTraining.refreshCatalogue();
      } catch (error) {
        App.stub(error.message);
        return;
      } finally {
        button.disabled = false;
      }
    } else {
      await Store.append('instant_quizzes', quiz, 50);
    }
    library.unshift(quiz);
    lastId = quiz.id;

    renderResult(quiz);
    renderLibrary();
    syncSessionQuizDropdowns();
    if(window.Reports) Reports.refreshInstantQuizMetrics();

    // reset the builder so the next quiz starts clean
    questions = [];
    titleEl.value = '';
    renderQuestions();
    renderPhonePreview();
    updateGenerateState();

    App.stub('Instant Quiz created: ' + title);
  }

  function renderResult(quiz){
    const card = document.getElementById('iq-result-card');
    card.style.display = 'block';
    const count = quiz.questions.length;
    document.getElementById('iq-result-sub').textContent = count + ' question' + (count>1?'s':'') + ' · scan to play instantly';
    const url = quizUrl(quiz.id);
    document.getElementById('iq-result-link').value = url;
    renderQR('iq-result-qr', url, 150);
    card.scrollIntoView({behavior:'smooth', block:'nearest'});
  }

  function lastGeneratedId(){ return lastId; }

  function copyLink(id){
    if(!id) return;
    const url = quizUrl(id);
    if(navigator.clipboard && navigator.clipboard.writeText){
      navigator.clipboard.writeText(url).then(()=>App.stub('Link copied')).catch(()=>App.stub('Link: ' + url));
    } else {
      App.stub('Link: ' + url);
    }
  }

  function ensureCanvasFor(id, cb){
    if(!id){ cb(null); return; }
    const visible = document.querySelector('#iq-result-qr canvas') || document.querySelector('#iq-lib-qr-'+id+' canvas');
    if(visible){ cb(visible); return; }
    renderQR('iq-qr-scratch', quizUrl(id), 240);
    setTimeout(()=> cb(document.querySelector('#iq-qr-scratch canvas')), 30);
  }
  function download(id){
    ensureCanvasFor(id, canvas=>{
      if(!canvas){ App.stub('QR not ready yet — try again in a moment'); return; }
      const q = findQuiz(id);
      const a = document.createElement('a');
      a.href = canvas.toDataURL('image/png');
      a.download = (q ? q.title : 'instant-quiz').replace(/\s+/g,'-').toLowerCase() + '-qr.png';
      a.click();
      App.stub('QR downloaded');
    });
  }
  function print(id){
    ensureCanvasFor(id, canvas=>{
      if(!canvas) return;
      const q = findQuiz(id);
      document.getElementById('guideqr-print-box').innerHTML =
        `<img src="${canvas.toDataURL('image/png')}"><div class="pt">${q ? esc(q.title) : 'Instant Quiz'}</div><div class="ps">Scan to take this quiz on your phone</div>`;
      window.print();
    });
  }

  // ---------------- Library ----------------
  function renderLibrary(){
    const grid = document.getElementById('iq-lib-grid');
    const empty = document.getElementById('iq-lib-empty');
    const countEl = document.getElementById('iq-lib-count');
    if(!grid) return;
    if(countEl) countEl.textContent = library.length + ' created';
    if(!library.length){
      grid.innerHTML = '';
      if(empty) grid.appendChild(empty);
      return;
    }
    grid.innerHTML = library.map(q=>{
      const d = new Date(q.createdAt);
      const dateStr = isNaN(d) ? '' : d.toLocaleDateString('en-US', {month:'short', day:'numeric'});
      return `
      <div class="iq-lib-card">
        <div class="iq-lib-top">
          <div class="iq-lib-qr" id="iq-lib-qr-${q.id}"></div>
          <div class="iq-lib-info"><b>${esc(q.title)}</b><span>Created ${dateStr}</span></div>
        </div>
        <div class="iq-lib-stats">
          <span class="iq-lib-stat">${q.questions.length} question${q.questions.length>1?'s':''}</span>
          <span class="iq-lib-stat">QR ready</span>
        </div>
        <div class="iq-lib-actions">
          <button class="play" onclick="InstantQuiz.openPlayer('${q.id}')">▶ Play</button>
          <button class="ghost" onclick="InstantQuiz.copyLink('${q.id}')">🔗 Link</button>
          <button class="del" onclick="InstantQuiz.removeQuiz('${q.id}')" title="Delete">🗑</button>
        </div>
      </div>`;
    }).join('');
    library.forEach(q=> renderQR('iq-lib-qr-'+q.id, quizUrl(q.id), 52));
    if (window.LiveTraining?.academyApi) grid.querySelectorAll('.del').forEach(button => { button.hidden = true; });
  }

  async function removeQuiz(id){
    const q = library.find(x=>x.id===id);
    library = library.filter(q=>q.id!==id);
    const stored = (await Store.get('instant_quizzes')) || [];
    await Store.set('instant_quizzes', stored.filter(q=>q.id!==id));
    renderLibrary();
    syncSessionQuizDropdowns();
    if(window.Reports) Reports.refreshInstantQuizMetrics();
    if(q) DeleteLog.softDelete('Instant Quiz', q.title || '(untitled quiz)', (q.questions?q.questions.length:0)+' question(s)', async ()=>{
      library.unshift(q);
      const cur = (await Store.get('instant_quizzes')) || [];
      await Store.set('instant_quizzes', [q, ...cur]);
      renderLibrary();
      syncSessionQuizDropdowns();
      if(window.Reports) Reports.refreshInstantQuizMetrics();
    });
    App.stub('Quiz moved to the Log');
  }

  async function loadLibrary(){
    const api = window.LiveTraining?.academyApi;
    if (api) {
      try {
        const result = await api.request({mode: 'instant_quiz'});
        library = result.quizzes;
        document.querySelector('[data-live-quiz-builder]').hidden = !result.canSchedule;
        document.querySelector('#lt-view-instantquiz .iq-intro p').textContent = result.canSchedule
          ? 'Create a quiz and share its QR code. Team members sign in to record their results.'
          : 'Scan a shared quiz QR code to play and record your result.';
        renderLibrary();
      } catch (error) {
        App.stub(error.message);
      }
      return;
    }
    const saved = await Store.get('instant_quizzes');
    if(saved && saved.length){
      library = saved.slice().reverse();
      renderLibrary();
      syncSessionQuizDropdowns();
    }
  }

  // Wire generated quizzes straight into the "Create Session" assessment
  // pickers, so a quiz built here can be attached to a real session —
  // real functionality, not a disconnected demo.
  function syncSessionQuizDropdowns(){
    if (window.LiveTraining?.academyApi) return;
    const sels = [
      document.querySelector('#pre-select select'),
      document.querySelector('#live-select select'),
      document.querySelector('#post-select select'),
    ];
    sels.forEach(sel=>{
      if(!sel) return;
      sel.querySelectorAll('option[data-iq]').forEach(o=>o.remove());
      library.forEach(q=>{
        const opt = document.createElement('option');
        opt.textContent = '⚡ ' + q.title + ' — ' + q.questions.length + ' question' + (q.questions.length>1?'s':'');
        opt.dataset.iq = q.id;
        sel.appendChild(opt);
      });
    });
  }

  // ---------------- Player (the actual learning experience) ----------------
  let playIdx = 0, playAnswers = [], playQuiz = null;

  function openPlayer(id){
    const q = findQuiz(id);
    if (q?.url) {
      window.open(q.url, '_blank', 'noopener');
      return;
    }
    if(!q){ App.stub('Quiz not found'); return; }
    playQuiz = q; playIdx = 0; playAnswers = new Array(q.questions.length).fill(null);
    document.getElementById('iqp-quiz-title').textContent = q.title;
    document.getElementById('iqp-scrim').classList.add('show');
    renderPlayQuestion();
  }
  function openPlayerFromHash(id){
    // Called on a fresh page load / scanned QR — the library may still
    // be loading from storage, so poll briefly rather than failing.
    let tries = 0;
    (function tryOpen(){
      if(findQuiz(id)){ openPlayer(id); return; }
      if(++tries > 20){ App.stub('Quiz not found — it may have been deleted'); return; }
      setTimeout(tryOpen, 150);
    })();
  }
  function closePlayer(){
    document.getElementById('iqp-scrim').classList.remove('show');
  }
  function renderPlayQuestion(){
    const q = playQuiz.questions[playIdx];
    const isLast = playIdx === playQuiz.questions.length - 1;
    const pct = (playIdx / playQuiz.questions.length) * 100;
    const answered = playAnswers[playIdx];
    document.getElementById('iqp-modal').innerHTML = `
      <div class="qz-progress">
        <span>Q${playIdx+1}/${playQuiz.questions.length}</span>
        <div class="qz-progress-track"><div class="qz-progress-fill" style="width:${pct}%;"></div></div>
      </div>
      ${q.image ? `<img class="qz-q-img" src="${q.image}">` : ''}
      <h2 class="qz-q">${esc(q.text)}</h2>
      <div id="iqp-opts">${q.options.map((opt,i)=>`<div class="qz-opt ${answered===i?'selected':''}" onclick="InstantQuiz.selectPlayOption(${i})"><span class="dot"></span>${esc(opt)}</div>`).join('')}</div>
      <div class="qz-actions"><button class="qz-next-btn" id="iqp-next-btn" ${answered!==null?'':'disabled'} onclick="InstantQuiz.nextPlay()">${isLast?'Submit':'Next'}</button></div>
    `;
  }
  function selectPlayOption(i){
    playAnswers[playIdx] = i;
    document.querySelectorAll('#iqp-opts .qz-opt').forEach((el,idx)=>el.classList.toggle('selected', idx===i));
    document.getElementById('iqp-next-btn').disabled = false;
  }
  function nextPlay(){
    if(playIdx < playQuiz.questions.length - 1){ playIdx++; renderPlayQuestion(); return; }
    return submitPlay();
  }
  async function submitPlay(){
    const correctCount = playQuiz.questions.filter((q,i)=>playAnswers[i]===q.correct).length;
    const total = playQuiz.questions.length;
    const score = Math.round((correctCount / total) * 100);
    const perfect = correctCount === total;
    const icon = perfect ? '🎉' : score>=50 ? '👍' : '🔁';
    // Quick fix: once every answer is right, there's nothing left to retake —
    // show a single "Done" instead of offering "Try again" on a perfect run.
    const actionsHtml = perfect
      ? `<div class="qz-result-actions"><button class="qz-btn-primary" onclick="InstantQuiz.closePlayer()">Done</button></div>`
      : `<div class="qz-result-actions"><button class="qz-btn-primary" onclick="InstantQuiz.retakePlay()">Try again</button><button class="qz-btn-secondary" onclick="InstantQuiz.closePlayer()">Done</button></div>`;
    document.getElementById('iqp-modal').innerHTML = `
      <div class="qz-result">
        <div class="ic">${icon}</div>
        <h2>${score}%</h2>
        <p>${perfect ? 'Perfect score! ' : ''}You got <span class="score">${correctCount} of ${total}</span> right on <b>${esc(playQuiz.title)}</b>.</p>
        ${actionsHtml}
      </div>`;
    await recordCompletion({ quizId: playQuiz.id, title: playQuiz.title, correctCount, total, score, perfect });
  }

  // Every finished attempt becomes a real training record — logged for
  // this staff member's certification history, and rolled up live into
  // Management Performance so leadership can see how much Instant Quiz
  // is actually being used.
  async function recordCompletion(data){
    const entry = {
      id: 'iqc-' + Date.now().toString(36),
      quizId: data.quizId,
      title: data.title,
      correctCount: data.correctCount,
      total: data.total,
      score: data.score,
      perfect: data.perfect,
      date: new Date().toISOString(),
    };
    completions.unshift(entry);
    await Store.append('instant_quiz_completions', entry, 200);
    if(window.Certification) Certification.addInstantQuizRecord(entry);
    if(window.Reports) Reports.refreshInstantQuizMetrics();
  }
  function retakePlay(){
    playIdx = 0;
    playAnswers = new Array(playQuiz.questions.length).fill(null);
    renderPlayQuestion();
  }

  async function loadCompletions(){
    const saved = await Store.get('instant_quiz_completions');
    if(saved && saved.length) completions = saved.slice().reverse();
  }
  function getCompletions(){ return completions; }

  const scrimEl = document.getElementById('iqp-scrim');
  if(scrimEl) scrimEl.addEventListener('click', e=>{ if(e.target.id === 'iqp-scrim') closePlayer(); });

  // initial render + persisted state
  renderQuestions();
  renderPhonePreview();
  updateGenerateState();
  loadLibrary();
  loadCompletions();

  return {
    addQuestion, removeQuestion, updateQuestionText, updateOptionText, setCorrect,
    addOption, removeOption, handleImageUpload, removeImage, onTitleInput,
    generate, lastGeneratedId, copyLink, download, print, removeQuiz,
    openPlayer, openPlayerFromHash, closePlayer, selectPlayOption, nextPlay, retakePlay,
    getCompletions, loadLibrary,
  };
})();

