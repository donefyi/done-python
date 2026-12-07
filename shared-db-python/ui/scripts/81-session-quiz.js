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
  const seconds = Number(form.dataset.seconds);
  const deadline = performance.now() + seconds * 1000;
  let index = 0;

  function hasAnswer(){
    const question = questions[index];
    return Boolean(question.querySelector('input:checked') || question.querySelector('textarea')?.value.trim());
  }

  function showQuestion(){
    questions.forEach((question, i)=>{ question.hidden = i !== index; });
    position.textContent = 'Q' + (index + 1) + '/' + questions.length;
    progress.style.width = (index * 100 / questions.length) + '%';
    next.textContent = index === questions.length - 1 ? 'Submit' : 'Next';
    next.disabled = !hasAnswer();
  }

  function updateClock(){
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
    next.disabled = !hasAnswer();
  });
  form.addEventListener('submit', event=>{
    if(!updateClock() || !hasAnswer()){
      event.preventDefault();
      return;
    }
    if(index === questions.length - 1){
      clearInterval(timer);
      next.disabled = true;
      return;
    }
    event.preventDefault();
    index++;
    showQuestion();
    questions[index].querySelector('legend').focus();
  });

  const timer = setInterval(updateClock, 250);
  showQuestion();
  updateClock();
})();
