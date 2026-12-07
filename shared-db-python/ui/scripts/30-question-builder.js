window.QuestionBuilder = (function(){
  const MIN_REQUIRED = 7;
  let sessionTitle = '';
  let sessionDesc = '';
  let sessionVideoFile = null;
  let sessionVideoLink = '';
  let sessionNs = null;
  let sessionId = null;
  let questions = [];
  let answerRows = []; // working answers for the question currently being built

  function typeLabel(t){
    return { 'mc-single':'Multiple choice', 'mc-multi':'Multiple choice (multi)', 'tf':'True/False', 'yn':'Yes/No', 'text':'Text' }[t] || t;
  }

  function questionsKey(){ return 'session_questions_' + (sessionNs || 'orient') + '_' + (sessionId || sessionTitle.replace(/\s+/g,'_')); }

  // Autosaves immediately after every change — not just when leaving
  // the page. This is what stops a generated or hand-built quiz from
  // vanishing if the person navigates away, refreshes, or the browser
  // hiccups before they think to click "Return to session".
  function autosave(){
    Store.set(questionsKey(), questions);
    if(window[sessionNs] && window[sessionNs].loadRealQuestionCounts) window[sessionNs].loadRealQuestionCounts();
  }

  async function open(title, desc, videoFile, ns, id, videoLink){
    sessionTitle = title || 'New Session';
    sessionDesc = (desc || '').trim();
    sessionVideoFile = videoFile || null;
    sessionVideoLink = (videoLink || '').trim();
    sessionNs = ns || 'orient';
    sessionId = id || null;
    document.getElementById('qb-session-title').textContent = 'Questions — ' + sessionTitle;
    document.getElementById('qb-crumb').textContent = 'Settings / Upload Central / Orientation Sessions / ' + sessionTitle + ' / Question Builder';
    resetForm();
    // Restore whatever was already saved for this session — manual or AI-generated — instead of starting blank.
    const saved = await Store.get(questionsKey());
    questions = (saved && saved.length) ? saved : [];
    renderQuestions();
  }

  function getQuestions(){ return questions; }
  function getSessionContext(){ return { title: sessionTitle, desc: sessionDesc, videoFile: sessionVideoFile, videoLink: sessionVideoLink }; }

  function addGeneratedQuestions(list){
    questions = questions.concat(list);
    renderQuestions();
    autosave();
  }

  function resetForm(){
    document.getElementById('qb-type').value = 'mc-single';
    document.getElementById('qb-time').value = '0.5 Minutes';
    document.getElementById('qb-qtext').value = '';
    document.getElementById('qb-media').value = '--Image/video--';
    document.getElementById('qb-text-expected').value = '';
    answerRows = [{ text:'', correct:true }, { text:'', correct:false }];
    onTypeChange();
  }

  const FIXED_TYPES = { tf:[{text:'True',correct:true},{text:'False',correct:false}], yn:[{text:'Yes',correct:true},{text:'No',correct:false}] };
  let lastType = 'mc-single';

  function onTypeChange(){
    const type = document.getElementById('qb-type').value;
    const isText = type === 'text';
    document.getElementById('qb-mc-wrap').classList.toggle('hide', isText);
    document.getElementById('qb-text-wrap').classList.toggle('show', isText);
    if(FIXED_TYPES[type]){
      // Only True/False and Yes/No get their fixed pair prefilled.
      answerRows = FIXED_TYPES[type].map(a=>({ ...a }));
    } else if(FIXED_TYPES[lastType]){
      // Coming FROM True/False or Yes/No into Multiple Choice or Text —
      // clear those fixed answers instead of carrying them over.
      answerRows = [{ text:'', correct:true }, { text:'', correct:false }];
    }
    lastType = type;
    renderAnswerRows();
  }

  function renderAnswerRows(){
    const el = document.getElementById('qb-ans-rows');
    const type = document.getElementById('qb-type').value;
    const lockText = !!FIXED_TYPES[type]; // True/False and Yes/No options aren't freely editable
    el.innerHTML = answerRows.map((a,i)=>`
      <div class="qb-ans-row">
        <div><input type="text" value="${a.text.replace(/"/g,'&quot;')}" ${lockText?'readonly':''} placeholder="Answer text…" oninput="QuestionBuilder.setAnswerText(${i}, this.value)"></div>
        <div style="text-align:center;"><input type="checkbox" ${a.correct?'checked':''} onchange="QuestionBuilder.setAnswerCorrect(${i}, this.checked)"></div>
        <div class="qb-ans-del" onclick="QuestionBuilder.removeAnswerRow(${i})">🗑</div>
      </div>`).join('');
  }

  function addAnswerRow(){
    answerRows.push({ text:'', correct:false });
    renderAnswerRows();
  }
  function removeAnswerRow(i){
    if(answerRows.length <= 2){ App.stub('At least 2 answers are required'); return; }
    answerRows.splice(i,1);
    renderAnswerRows();
  }
  function setAnswerText(i, val){ answerRows[i].text = val; }
  function setAnswerCorrect(i, val){
    const type = document.getElementById('qb-type').value;
    if(type === 'mc-single' || FIXED_TYPES[type]){
      // single-answer types: checking one clears the others
      answerRows.forEach((a,idx)=> a.correct = (idx===i) ? val : false);
      renderAnswerRows();
    } else {
      answerRows[i].correct = val;
    }
  }

  function saveQuestion(){
    const type = document.getElementById('qb-type').value;
    const qtext = document.getElementById('qb-qtext').value.trim();
    if(!qtext){ App.stub('Question text is required'); return; }

    let answerSummary, correctCount, options;
    if(type === 'text'){
      const expected = document.getElementById('qb-text-expected').value.trim();
      if(!expected){ App.stub('Add the expected answer first'); return; }
      answerSummary = expected;
    } else {
      const filled = answerRows.filter(a=>a.text.trim());
      correctCount = filled.filter(a=>a.correct).length;
      if(filled.length < 2){ App.stub('Add at least 2 answers'); return; }
      if(correctCount < 1){ App.stub('Mark at least one answer as correct'); return; }
      answerSummary = filled.filter(a=>a.correct).map(a=>a.text).join(', ');
      options = filled.map(a=>({ text:a.text, correct:a.correct }));
    }

    questions.push({ type, time: document.getElementById('qb-time').value, text: qtext, answerSummary, options });
    App.stub('Question saved');
    resetForm();
    renderQuestions();
    autosave();
  }

  function renderQuestions(){
    const tbody = document.getElementById('qb-q-tbody');
    tbody.innerHTML = questions.map((q,i)=>`<tr>
      <td>${i+1} -</td>
      <td style="color:var(--gold-600); cursor:pointer;">${q.text}</td>
      <td>View Answers<div style="font-size:10.5px; color:var(--ink-400);">${q.answerSummary}</div></td>
      <td>${typeLabel(q.type)}</td>
      <td><span style="color:var(--danger-600); cursor:pointer;" onclick="QuestionBuilder.removeQuestion(${i})">🗑</span></td>
    </tr>`).join('') || '<tr><td colspan="5" style="color:var(--ink-400); text-align:center; padding:20px;">No questions added yet.</td></tr>';

    const remaining = Math.max(MIN_REQUIRED - questions.length, 0);
    const badge = document.getElementById('qb-req-badge');
    const note = document.getElementById('qb-min-note');
    if(remaining > 0){
      badge.textContent = remaining + ' MORE QUESTION(S) REQUIRED';
      badge.classList.remove('valid');
      note.textContent = 'You need ' + MIN_REQUIRED + ' questions for this session to be valid — ' + remaining + ' to go.';
    } else {
      badge.textContent = '✓ Session has enough questions';
      badge.classList.add('valid');
      note.textContent = 'This session meets the ' + MIN_REQUIRED + '-question minimum.';
    }
  }

  function removeQuestion(i){
    const q = questions[i];
    questions.splice(i,1);
    renderQuestions();
    autosave();
    if(q) DeleteLog.softDelete('Question Builder — '+sessionTitle, q.text || '(untitled question)', typeLabel(q.type), ()=>{ questions.splice(i,0,q); renderQuestions(); autosave(); });
  }

  function returnToSession(){
    // Autosave already ran after every change — this is just a final
    // sync in case anything is still in flight.
    autosave();
    Settings.switchSub('orientsessions');
    App.stub('Returned to session — ' + questions.length + ' question(s) saved');
  }

  return { open, onTypeChange, addAnswerRow, removeAnswerRow, setAnswerText, setAnswerCorrect, saveQuestion, removeQuestion, returnToSession, getSessionContext, addGeneratedQuestions, getQuestions };
})();

// Holds real uploaded video File objects, keyed by session id, for as
// long as this browser tab stays open — File objects can't be written
// to Store (JSON only), so this is the honest ceiling: previewable and
// usable for quiz generation all session long, gone on a hard reload.
