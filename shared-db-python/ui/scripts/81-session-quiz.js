(function(){
  const form = document.getElementById('academy-quiz-form');
  if(!form) return;

  const questions = Array.from(form.querySelectorAll('[data-quiz-question]'));
  const next = form.querySelector('[data-quiz-next]');
  const position = form.querySelector('[data-quiz-position]');
  const progress = form.querySelector('[data-quiz-progress]');
  const clock = form.querySelector('[data-quiz-clock]');
  const display = form.querySelector('[data-quiz-time]');
  const arc = form.querySelector('[data-quiz-arc]');
  const expired = form.querySelector('[data-quiz-expired]');
  const error = form.querySelector('[data-quiz-error]');
  const seconds = Number(form.dataset.seconds);
  const deadline = performance.now() + seconds * 1000;
  let index = 0;
  let submitting = false;

  function hasAnswer(){
    const question = questions[index];
    return Boolean(question.querySelector('input:checked') || question.querySelector('textarea')?.value.trim()
      || question.querySelector('input[type="file"]')?.files.length);
  }

  function showQuestion(){
    questions.forEach((question, i)=>{ question.hidden = i !== index; });
    position.textContent = 'Q' + (index + 1) + '/' + questions.length;
    progress.style.width = (index * 100 / questions.length) + '%';
    next.textContent = index === questions.length - 1 ? 'Submit' : 'Next';
    next.disabled = !hasAnswer();
  }

  function updateClock(){
    if(!seconds) return true;
    const remaining = Math.max(0, Math.ceil((deadline - performance.now()) / 1000));
    display.textContent = Math.floor(remaining / 60) + ':' + String(remaining % 60).padStart(2, '0');
    arc.setAttribute('stroke-dasharray', (remaining * 100 / seconds) + ' 100');
    clock.classList.toggle('low', remaining <= 15);
    if(remaining === 0){
      clearInterval(timer);
      questions[index].hidden = true;
      next.hidden = true;
      expired.hidden = false;
    }
    return remaining > 0;
  }

  form.addEventListener('input', ()=>{
    next.disabled = submitting || !hasAnswer();
  });
  form.addEventListener('submit', async event=>{
    event.preventDefault();
    if(submitting || !updateClock() || !hasAnswer()) return;
    if(index === questions.length - 1){
      submitting = true;
      next.disabled = true;
      next.textContent = 'Submitting…';
      error.hidden = true;
      try {
        const response = await fetch(form.action, {
          method: 'POST',
          headers: { Accept: 'application/json' },
          body: new FormData(form),
          credentials: 'same-origin',
        });
        const result = await response.json();
        if(!response.ok || !result.html) throw new Error(result.error);
        const parsed = new DOMParser().parseFromString(result.html, 'text/html');
        const panel = parsed.getElementById('academy-quiz-panel');
        if(!panel) throw new Error();
        clearInterval(timer);
        document.getElementById('academy-quiz-panel').replaceWith(panel);
        if(result.passed){
          const completed = document.getElementById('academy-session-completed');
          if(completed) completed.hidden = false;
          const home = result.home && new DOMParser().parseFromString(result.home, 'text/html').getElementById('view-home');
          if(home){
            home.hidden = true;
            document.getElementById('view-home')?.replaceWith(home);
          }
        }
        panel.querySelector('h2').focus();
      } catch (problem) {
        error.textContent = problem.message && problem instanceof Error && problem.name === 'Error'
          ? problem.message : 'Could not submit the quiz. Try again.';
        error.hidden = false;
        submitting = false;
        next.textContent = 'Submit';
        next.disabled = !updateClock() || !hasAnswer();
      }
      return;
    }
    index++;
    showQuestion();
    questions[index].querySelector('legend').focus();
  });

  const timer = seconds ? setInterval(updateClock, 250) : null;
  showQuestion();
  updateClock();
})();
