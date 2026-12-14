(() => {
  const settings = document.getElementById('view-settings');
  if (!settings) return;
  const draftsByForm = new WeakMap();

  function setRows(form) {
    const kind = form.elements.question_type.value;
    const text = kind === 'text';
    const fixed = kind === 'tf' || kind === 'yn';
    const list = form.querySelector('[data-question-answers]');
    const rows = [...list.children];
    form.querySelector('[data-question-choice-group]').hidden = text;
    form.querySelector('[data-question-text-group]').hidden = !text;
    form.elements.expected.disabled = !text;
    form.querySelector('[data-question-add]').hidden = fixed || rows.length >= 12;
    rows.forEach((row, index) => {
      const answer = row.querySelector('[name="answer"]');
      const correct = row.querySelector('[name="correct"]');
      const visible = !text && (!fixed || index < 2);
      row.hidden = !visible;
      answer.disabled = correct.disabled = !visible;
      if (fixed && index < 2) answer.value = (kind === 'tf' ? ['True', 'False'] : ['Yes', 'No'])[index];
      answer.readOnly = fixed;
      correct.value = index;
      row.querySelector('[data-question-remove]').disabled = fixed || rows.length <= 2;
    });
    if (kind !== 'multiple') {
      const checked = rows.map(row => row.querySelector('[name="correct"]')).filter(input => input.checked && !input.disabled);
      checked.slice(1).forEach(input => { input.checked = false; });
    }
  }

  settings.addEventListener('click', event => {
    const button = event.target.closest('[data-question-open], [data-question-add], [data-question-remove], [data-question-ai-save]');
    if (!button) return;
    if (button.dataset.questionOpen) {
      button.closest('.set-view').querySelector('[data-question-dialog="' + button.dataset.questionOpen + '"]').showModal();
      return;
    }
    const form = button.form;
    if (button.matches('[data-question-ai-save]')) {
      const drafts = draftsByForm.get(form) || [];
      const selected = [...form.querySelectorAll('[data-question-draft]:checked')].map(input => drafts[Number(input.value)]);
      if (!selected.length) {
        form.querySelector('[data-question-ai-status]').textContent = 'Select at least one question.';
        return;
      }
      const submit = form.closest('.set-view').querySelector('[data-question-batch]');
      submit.elements.drafts.value = JSON.stringify(selected);
      form.closest('dialog').close();
      submit.requestSubmit();
      return;
    }
    const list = form.querySelector('[data-question-answers]');
    if (button.matches('[data-question-add]')) {
      const row = form.querySelector('template').content.firstElementChild.cloneNode(true);
      row.querySelector('[name="correct"]').checked = false;
      list.append(row);
      row.querySelector('input').focus();
    } else if (list.children.length > 2) {
      button.closest('[data-question-answer]').remove();
    }
    setRows(form);
  });

  settings.addEventListener('change', event => {
    const input = event.target;
    const form = input.form;
    if (input.matches('[data-question-type]')) {
      if (input.dataset.previous === 'tf' || input.dataset.previous === 'yn') {
        [...form.querySelectorAll('[name="answer"]')].slice(0, 2).forEach(answer => { answer.value = ''; });
      }
      input.dataset.previous = input.value;
      setRows(form);
    }
    if (input.matches('[data-question-editor] [name="correct"]') && input.checked && form.elements.question_type.value !== 'multiple') {
      form.querySelectorAll('[name="correct"]').forEach(other => { if (other !== input) other.checked = false; });
    }
    if (input.matches('[data-question-media]')) {
      const file = form.elements.question_media;
      file.value = '';
      file.disabled = file.hidden = !input.value;
      file.required = Boolean(input.value);
      file.accept = input.value === 'image' ? '.png,.jpg,.jpeg,.gif,.webp' : '.mp4,.webm';
    }
    if (input.matches('[data-question-ai-select-all], [data-question-ai] [name="types"]')) {
      const choices = [...form.querySelectorAll('[name="types"]')];
      if (input.matches('[data-question-ai-select-all]')) choices.forEach(choice => { choice.checked = input.checked; });
      const all = form.querySelector('[data-question-ai-select-all]');
      all.checked = choices.every(choice => choice.checked);
      all.indeterminate = !all.checked && choices.some(choice => choice.checked);
    }
  });

  settings.addEventListener('submit', async event => {
    const form = event.target;
    if (!form.matches('[data-question-ai]')) return;
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    if (button.disabled) return;
    const status = form.querySelector('[data-question-ai-status]');
    const list = form.querySelector('[data-question-ai-drafts]');
    const save = form.querySelector('[data-question-ai-save]');
    const data = new FormData(form);
    if (!data.getAll('types').length) {
      status.textContent = 'Choose at least one question type.';
      return;
    }
    status.textContent = 'Generating quiz…';
    button.disabled = true;
    save.hidden = true;
    list.replaceChildren();
    try {
      const response = await fetch(form.getAttribute('action'), { method: 'POST', body: data });
      if (response.redirected) throw new Error('Your session expired. Sign in again to continue.');
      const result = await response.json();
      if (!response.ok || !Array.isArray(result.drafts)) throw new Error(result.error || 'Could not generate the quiz.');
      draftsByForm.set(form, result.drafts);
      result.drafts.forEach((draft, index) => {
        const item = document.createElement('li');
        const label = document.createElement('label');
        const check = document.createElement('input');
        check.type = 'checkbox';
        check.checked = true;
        check.value = index;
        check.dataset.questionDraft = '';
        label.append(check, ' ' + draft.question);
        const answer = document.createElement('p');
        answer.textContent = draft.type === 'text' ? draft.expected : draft.answers.join(' · ') + ' | Correct: ' + draft.correct.map(i => draft.answers[i]).join(', ');
        item.append(label, answer);
        list.append(item);
      });
      status.textContent = 'Review the drafts and select the questions to save.';
      save.hidden = false;
    } catch (error) {
      status.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
})();
