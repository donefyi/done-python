/* =====================================================================
   QUIZ — gated on video completion. Auto-opens when the tied video
   finishes; blocked with a message if a user tries to jump ahead.
   Pass unlocks the next session automatically; fail offers retake now
   or later, and never locks the user out of anything already passed.
   ===================================================================== */
window.Quiz = (function(){
  const QUIZZES = {
    'founders-welcome': {
      videoPlayerId: 'orient-video-player',
      title: "Founder's Welcome Quiz",
      passScore: 70,
      gradeField: 'eg-orient-session', // Master Dashboard → Exam Grade → Orientation controls this live
      questions: [
        { q:'What year did Done start operating?', options:['2012','2015','2018','2020'], correct:1 },
        { q:"According to the welcome, what should every new hire feel like on day one?", options:['Tested','Overwhelmed','Welcome','Rushed'], correct:2 },
        { q:'Who delivers the founder\'s welcome message?', options:['The HR Director','Mark Dickinson','A training video narrator','The department head'], correct:1 },
      ],
      onPass:{ unlockRowId:'orient-row-software', unlockLabel:'Learning our software Orientation' },
    },
    'onboarding-quickcheck': { videoPlayerId:null, title:'Onboarding Quick Check', passScore:70, gradeField:'eg-orient-session',
      questions:[
        { q:'Who should you tell first if you\'re unsure about a task on your first week?', options:['No one, figure it out alone','Your supervisor or HR','A guest','Wait until next month'], correct:1 },
        { q:'Where can you find the current onboarding checklist?', options:['It\'s emailed once and then gone','Onboarding Checklist tab, always available','Only your manager has it','There isn\'t one'], correct:1 },
        { q:'What happens once every item on your onboarding checklist is verified?', options:['Nothing changes','It moves to the end of your Training priority list, marked complete','You have to redo it','It gets deleted'], correct:1 },
        { type:'text', q:'In your own words — who should you go to first if you\'re unsure about something in your first week?', expectedAnswer:'your supervisor or HR' },
      ]},
    'menu-starters': { videoPlayerId:null, title:'Starters Quiz', passScore:70, gradeField:'eg-product-section',
      questions:[
        { q:'What temperature should cold starters be held at?', options:['Room temp','Below 5°C / 41°F','Just out the fridge is fine','No requirement'], correct:1 },
        { q:'What should you always check before plating a starter with nuts?', options:['Nothing','Guest allergy notes','Table number','Nothing, plate it'], correct:1 },
      ]},
    'menu-main': { videoPlayerId:null, title:'Main Course Quiz', passScore:70, gradeField:'eg-product-section',
      questions:[
        { q:'What internal temperature should chicken reach before serving?', options:['55°C / 131°F','63°C / 145°F','74°C / 165°F','No minimum'], correct:2 },
        { q:'Who should you tell if a guest orders a dish "well done" but the kitchen recommends medium?', options:['No one, just cook it well done','The guest\'s server, and confirm', 'Nobody, ignore the request','The dishwasher'], correct:1 },
      ]},
    'menu-blueplate': { videoPlayerId:null, title:'Blue Plate Specials Quiz', passScore:70, gradeField:'eg-product-section',
      questions:[
        { q:'How often do the Blue Plate Specials typically rotate?', options:['Daily','Weekly','Monthly','Never'], correct:1 },
        { q:'Where can staff find the current specials before a shift?', options:['They guess','Pre-shift briefing / menu board','Ask a guest','It\'s a surprise'], correct:1 },
      ],
      onPass:{ completeRowIds:['mn-quiz-blueplate-overview','mn-quiz-blueplate-detail'], label:'Blue Plate Specials' } },
    'accreditation-exam': { videoPlayerId:null, title:'Accreditation Exam', passScore:80, gradeField:'eg-accred-grade',
      questions:[
        { q:'What comes first — checking a guest allergy note or plating the dish?', options:['Plate first, ask later','Check allergy notes first','Neither matters','Ask the kitchen only'], correct:1 },
        { q:'What should you do if a task on your checklist is unclear?', options:['Skip it','Ask your supervisor or HR','Guess','Wait a month'], correct:1 },
        { q:'Where do current Blue Plate Specials get posted before a shift?', options:['Nowhere','Pre-shift briefing / menu board','A group chat only','They don\'t change'], correct:1 },
      ] },
  };

  let progress = {};
  let currentQuizId = null;
  let currentIdx = 0;
  let answers = [];
  let workingQuestions = [];
  let currentThreshold = 70;
  let timerInterval = null;
  let timeLeft = 0, timeTotal = 0;

  async function loadProgress(){
    const saved = await Store.get('quiz_progress');
    if(saved) progress = saved;
    reflectStatusLabels();
  }

  function reflectStatusLabels(){
    const statusEl = document.getElementById('orient-quiz-status');
    if(statusEl){
      const rec = progress['founders-welcome'];
      if(rec && rec.status === 'passed') statusEl.textContent = 'Passed ✓';
      else if(Player.hasWatched('orient-video-player')) statusEl.textContent = 'Ready — take the quiz';
      else statusEl.textContent = 'Watch the video to unlock the quiz';
    }
  }

  function attemptStart(quizId){
    const quiz = QUIZZES[quizId];
    if(!quiz) return;
    if(quiz.videoPlayerId && !Player.hasWatched(quiz.videoPlayerId)){
      App.stub('Watch the video first — the quiz unlocks once it finishes.');
      return;
    }
    openReady(quizId);
  }

  function onVideoComplete(playerId){
    const entry = Object.entries(QUIZZES).find(([,q]) => q.videoPlayerId === playerId);
    reflectStatusLabels();
    if(entry) openReady(entry[0]);
  }

  // ---- "Ready for the quiz?" gate ----
  function openReady(quizId){
    currentQuizId = quizId;
    const quiz = QUIZZES[quizId];
    document.getElementById('qz-ready-title').textContent = 'Ready for ' + quiz.title + '?';
    document.getElementById('qz-ready-sub').textContent = quiz.questions.length + ' questions, order shuffled each attempt — take a breath, then go.';
    document.getElementById('qz-ready-scrim').classList.add('show');
  }
  function declineReady(){ document.getElementById('qz-ready-scrim').classList.remove('show'); }
  function confirmReady(){
    document.getElementById('qz-ready-scrim').classList.remove('show');
    start(currentQuizId);
  }

  function shuffle(arr){
    const a = arr.slice();
    for(let i=a.length-1;i>0;i--){
      const j = Math.floor(Math.random()*(i+1));
      [a[i],a[j]] = [a[j],a[i]];
    }
    return a;
  }

  function start(quizId){
    currentQuizId = quizId;
    currentIdx = 0;
    const quiz = QUIZZES[quizId];

    // Randomize question order every attempt, and — for multiple choice —
    // randomize the option order too, remapping which index is "correct"
    // so grading still works against the shuffled layout.
    const qOrder = shuffle(quiz.questions.map((_,i)=>i));
    workingQuestions = qOrder.map(origIdx=>{
      const q = quiz.questions[origIdx];
      if(q.type === 'text') return { ...q };
      const optOrder = shuffle(q.options.map((_,i)=>i));
      return { ...q, options: optOrder.map(i=>q.options[i]), correct: optOrder.indexOf(q.correct) };
    });
    answers = new Array(workingQuestions.length).fill(null);

    startTimer(workingQuestions.length);
    document.getElementById('qz-scrim').classList.add('show');
    renderQuestion();
  }

  function startTimer(qCount){
    clearInterval(timerInterval);
    timeTotal = qCount * 30; // 30 seconds per question, budgeted for the whole quiz
    timeLeft = timeTotal;
    timerInterval = setInterval(()=>{
      timeLeft--;
      updateTimerDisplay();
      if(timeLeft <= 0){
        clearInterval(timerInterval);
        submit(); // time's up — submit whatever's answered
      }
    }, 1000);
  }
  function updateTimerDisplay(){
    const ring = document.getElementById('qz-timer-arc');
    const text = document.getElementById('qz-timer-text');
    if(!ring || !text) return;
    const mm = Math.floor(Math.max(timeLeft,0)/60), ss = Math.max(timeLeft,0)%60;
    text.textContent = mm+':'+String(ss).padStart(2,'0');
    const c = 2*Math.PI*20;
    const pct = Math.max(timeLeft,0)/timeTotal;
    ring.setAttribute('stroke-dasharray', c.toFixed(1));
    ring.setAttribute('stroke-dashoffset', (c*(1-pct)).toFixed(1));
    document.getElementById('qz-timer-ring')?.classList.toggle('low', timeLeft <= 15);
  }

  function renderQuestion(){
    const q = workingQuestions[currentIdx];
    const isLast = currentIdx === workingQuestions.length - 1;
    const pct = (currentIdx / workingQuestions.length) * 100;
    const answered = answers[currentIdx];
    const hasAnswer = q.type === 'text' ? !!(answered && answered.trim()) : answered !== null;

    const bodyHtml = q.type === 'text'
      ? `<textarea class="qz-text-input" id="qz-text-answer" placeholder="Type your answer…" oninput="Quiz.setTextAnswer(this.value)">${answered||''}</textarea><div class="qz-text-hint">Graded for meaning, not exact wording — close answers count.</div>`
      : `<div id="qz-opts">${q.options.map((opt,i)=>`<div class="qz-opt ${answered===i?'selected':''}" onclick="Quiz.selectOption(${i})"><span class="dot"></span>${opt}</div>`).join('')}</div>`;

    document.getElementById('qz-modal').innerHTML = `
      <div class="qz-progress">
        <span>Q${currentIdx+1}/${workingQuestions.length}</span>
        <div class="qz-progress-track"><div class="qz-progress-fill" style="width:${pct}%;"></div></div>
        <div class="qz-timer-ring" id="qz-timer-ring"><svg viewBox="0 0 44 44" width="44" height="44"><circle cx="22" cy="22" r="20" fill="none" stroke="var(--cream-100)" stroke-width="4"></circle><circle cx="22" cy="22" r="20" fill="none" stroke="var(--gold-500)" stroke-width="4" stroke-linecap="round" id="qz-timer-arc" transform="rotate(-90 22 22)"></circle></svg><div class="t"><b id="qz-timer-text">0:00</b><span>left</span></div></div>
      </div>
      <h2 class="qz-q">${q.q}</h2>
      ${bodyHtml}
      <div class="qz-actions"><button class="qz-next-btn" id="qz-next-btn" ${hasAnswer?'':'disabled'} onclick="Quiz.next()">${isLast?'Submit':'Next'}</button></div>
    `;
    updateTimerDisplay();
  }

  function selectOption(i){
    answers[currentIdx] = i;
    document.querySelectorAll('#qz-opts .qz-opt').forEach((el,idx)=>el.classList.toggle('selected', idx===i));
    document.getElementById('qz-next-btn').disabled = false;
  }
  function setTextAnswer(val){
    answers[currentIdx] = val;
    document.getElementById('qz-next-btn').disabled = !val.trim();
  }

  function next(){
    if(currentIdx < workingQuestions.length - 1){
      currentIdx++;
      renderQuestion();
    } else {
      submit();
    }
  }

  // Approximate text-answer grading — stands in for an AI grader in this
  // prototype. Normalizes both strings and scores on how much of the
  // expected answer's key wording shows up in what the person typed,
  // rather than requiring an exact match.
  function gradeText(userAnswer, expected){
    const norm = s => (s||'').toLowerCase().replace(/[^\w\s]/g,'').trim();
    const u = norm(userAnswer), e = norm(expected);
    if(!u) return false;
    if(u === e) return true;
    if(u.includes(e) || e.includes(u)) return true;
    const stop = new Set(['a','an','the','to','of','and','or','your','you','is','it','in','on','for']);
    const eWords = e.split(/\s+/).filter(w=>w && !stop.has(w));
    if(!eWords.length) return false;
    const matched = eWords.filter(w=>u.includes(w)).length;
    return (matched / eWords.length) >= 0.6; // 60%+ of the key wording present counts as correct
  }

  function isCorrect(q, answer){
    if(q.type === 'text') return gradeText(answer, q.expectedAnswer);
    return answer === q.correct;
  }

  async function getThreshold(quiz){
    if(!quiz.gradeField) return quiz.passScore;
    const saved = await Store.get('exam_grade_settings');
    if(saved && saved[quiz.gradeField] !== undefined) return saved[quiz.gradeField];
    return quiz.passScore;
  }

  async function submit(){
    clearInterval(timerInterval);
    const quiz = QUIZZES[currentQuizId];
    const correctCount = workingQuestions.filter((q,i)=>isCorrect(q, answers[i])).length;
    const score = Math.round((correctCount / workingQuestions.length) * 100);
    currentThreshold = await getThreshold(quiz);
    const passed = score >= currentThreshold;
    renderResult(passed, score);

    progress[currentQuizId] = {
      status: passed ? 'passed' : 'failed',
      score,
      date: new Date().toISOString().slice(0,10),
      attempts: ((progress[currentQuizId] && progress[currentQuizId].attempts) || 0) + 1,
    };
    Store.set('quiz_progress', progress);
    if(passed) reflectStatusLabels();
  }

  function renderResult(passed, score){
    const quiz = QUIZZES[currentQuizId];
    if(passed){
      document.getElementById('qz-modal').innerHTML = `
        <div class="qz-result">
          <div class="ic">🎉</div>
          <h2>Congratulations!</h2>
          <p>You scored <span class="score">${score}%</span> on the ${quiz.title} — that's a pass.</p>
          <div class="qz-result-actions"><button class="qz-btn-primary" onclick="Quiz.finishAndAdvance()">Continue →</button></div>
        </div>`;
    } else {
      const wrongItems = workingQuestions.map((q,i)=>({ q, given:answers[i], i }))
        .filter(x=>!isCorrect(x.q, x.given));
      const wrongHtml = wrongItems.map(x=>{
        const givenText = x.q.type === 'text' ? (x.given || '—') : (x.q.options[x.given] ?? '—');
        const correctText = x.q.type === 'text' ? x.q.expectedAnswer : x.q.options[x.q.correct];
        return `<div class="qz-wrong-item">
          <div class="rq">${x.q.q}</div>
          <div class="ans-row wrong">✕ Your answer: ${givenText}</div>
          <div class="ans-row right">✓ Correct answer: ${correctText}</div>
        </div>`;
      }).join('');
      document.getElementById('qz-modal').innerHTML = `
        <div class="qz-result">
          <div class="ic">🔁</div>
          <h2>Not quite — ${score}%</h2>
          <p>You need ${currentThreshold}% to pass the ${quiz.title}. Take a look at what to fix below, then retry whenever you're ready.</p>
          <div class="qz-result-actions">
            <button class="qz-btn-primary" onclick="Quiz.retake()">Retake now</button>
            <button class="qz-btn-secondary" onclick="Quiz.close()">Take it later</button>
          </div>
          ${wrongItems.length ? `<div class="qz-wrong-list"><h4>What to review</h4>${wrongHtml}</div>` : ''}
        </div>`;
    }
  }

  function retake(){ openReady(currentQuizId); }

  function close(){ clearInterval(timerInterval); document.getElementById('qz-scrim').classList.remove('show'); }

  function finishAndAdvance(){
    close();
    const quiz = QUIZZES[currentQuizId];
    if(quiz.onPass && quiz.onPass.unlockRowId){
      const row = document.getElementById(quiz.onPass.unlockRowId);
      if(row){
        const pctEl = row.querySelector('.lr-pct');
        const statusEl = row.querySelector('.lr-status');
        const flag = row.querySelector('.lr-flag');
        if(flag) flag.remove();
        if(statusEl){ statusEl.textContent = 'Start course'; statusEl.classList.add('start'); }
        row.classList.add('current');
      }
      App.stub('Nice work — moving you to "' + quiz.onPass.unlockLabel + '"');
      // Take them straight there rather than leaving them to find it themselves —
      // this is Program landing, where the newly-unlocked item now sits ready to open.
      Training.switchOrient(document.getElementById('orient-tab-landing'), 'landing');
    } else if(quiz.onPass && quiz.onPass.completeRowIds){
      quiz.onPass.completeRowIds.forEach(id=>{
        const row = document.getElementById(id);
        if(!row) return;
        row.id = '';
        row.removeAttribute('onclick');
        row.style.cursor = 'default';
        row.innerHTML = `<div class="quiz-ico">✓</div><div class="quiz-body"><b>${quiz.onPass.label}</b><span>Quiz completed</span></div><div class="quiz-status">Completed</div>`;
      });
      App.stub('Nice work — ' + quiz.onPass.label + ' quiz passed!');
    } else {
      App.stub('Quiz passed!');
    }
  }

  function reviewPassed(label, quizId){
    const quiz = quizId && QUIZZES[quizId];
    document.getElementById('qz-scrim').classList.add('show');
    if(quiz){
      const rows = quiz.questions.map((q,i)=>{
        if(q.type === 'text'){
          return `<div class="qz-review-q"><div class="qz-review-qtext">${i+1}. ${q.q}</div><div class="qz-review-opts"><div class="qz-review-opt correct">✓ ${q.expectedAnswer}</div></div></div>`;
        }
        return `<div class="qz-review-q">
          <div class="qz-review-qtext">${i+1}. ${q.q}</div>
          <div class="qz-review-opts">
            ${q.options.map((opt,oi)=>`<div class="qz-review-opt ${oi===q.correct?'correct':''}">${oi===q.correct?'✓ ':''}${opt}</div>`).join('')}
          </div>
        </div>`;
      }).join('');
      const rec = progress[quizId];
      const scoreNote = rec && typeof rec.score === 'number' ? ` · scored ${rec.score}%` : '';
      document.getElementById('qz-modal').innerHTML = `
        <div class="qz-review-head"><span class="badge">✓ Already passed${scoreNote}</span><h2>${label}</h2></div>
        <div class="qz-review-body">${rows}</div>
        <div class="qz-actions"><button class="qz-next-btn" onclick="Quiz.close()">Close</button></div>`;
    } else {
      document.getElementById('qz-modal').innerHTML = `
        <div class="qz-result">
          <div class="ic">✓</div>
          <h2>Already passed</h2>
          <p>You've already completed <b>${label}</b> — nothing more needed here.</p>
          <div class="qz-result-actions"><button class="qz-btn-primary" onclick="Quiz.close()">Close</button></div>
        </div>`;
    }
  }

  document.getElementById('qz-scrim').addEventListener('click', e=>{
    if(e.target.id === 'qz-scrim') close();
  });
  document.getElementById('qz-ready-scrim').addEventListener('click', e=>{
    if(e.target.id === 'qz-ready-scrim') declineReady();
  });

  loadProgress();

  return { attemptStart, onVideoComplete, openReady, declineReady, confirmReady, selectOption, setTextAnswer, next, retake, close, finishAndAdvance, reviewPassed };
})();

/* =====================================================================
   EMPLOYEE HANDBOOK module
   ===================================================================== */
