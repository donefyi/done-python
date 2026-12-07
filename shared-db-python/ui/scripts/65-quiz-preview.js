/* =====================================================================
   QUIZ PREVIEW — the read-only, learner-facing view of a session's
   full quiz. Correct answers are highlighted so whoever built the
   quiz (or is reviewing an AI-generated one) can see exactly what a
   learner will be shown.
   ===================================================================== */
window.QuizPreview = (function(){
  function escHtml(s){ return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  function ensureModal(){
    if(document.getElementById('qzp-scrim')) return;
    const el = document.createElement('div');
    el.id = 'qzp-scrim';
    el.innerHTML = `
      <div class="qzp-panel" onclick="event.stopPropagation()">
        <div class="qzp-head">
          <h2 id="qzp-title"></h2>
          <div style="display:flex; align-items:center; gap:14px;">
            <span class="qzp-count" id="qzp-count"></span>
            <button class="qzp-close" onclick="QuizPreview.close()" aria-label="Close">✕</button>
          </div>
        </div>
        <div class="qzp-body" id="qzp-body"></div>
      </div>`;
    document.body.appendChild(el);
    el.addEventListener('click', close);
  }

  function optionRow(text, isCorrect){
    return `<div class="qzp-opt${isCorrect ? ' correct' : ''}"><span class="qzp-dot"></span><span>${escHtml(text)}</span></div>`;
  }

  function questionHtml(q, i){
    let optsHtml;
    if(q.type === 'text'){
      optsHtml = `<div class="qzp-text-answer"><span class="qzp-dot" style="background:var(--success-600,#2F7D5D); border-color:var(--success-600,#2F7D5D);"></span>Expected answer: ${escHtml(q.answerSummary)}</div>`;
    } else if(q.options && q.options.length){
      optsHtml = q.options.map(o=>optionRow(o.text, !!o.correct)).join('');
    } else {
      // Manually-created questions saved before options were tracked — fall back to the correct-answer summary only.
      optsHtml = optionRow(q.answerSummary, true);
    }
    return `<div class="qzp-card">
      <p class="qzp-qtext">${i+1}. ${escHtml(q.text)}</p>
      ${optsHtml}
    </div>`;
  }

  function open(sectionNumber){
    ensureModal();
    const ctx = QuestionBuilder.getSessionContext();
    const questions = QuestionBuilder.getQuestions();
    const num = String(sectionNumber || 1).padStart(2,'0');
    document.getElementById('qzp-title').textContent = num + ' · ' + (ctx.title || 'Session');
    document.getElementById('qzp-count').textContent = questions.length + (questions.length===1 ? ' question' : ' questions');
    document.getElementById('qzp-body').innerHTML = questions.length
      ? questions.map((q,i)=>questionHtml(q,i)).join('')
      : '<div class="qzp-empty">No questions yet — add some above, or use AI Assist.</div>';
    document.getElementById('qzp-scrim').classList.add('open');
  }
  function close(){
    const el = document.getElementById('qzp-scrim');
    if(el) el.classList.remove('open');
  }

  return { open, close };
})();

