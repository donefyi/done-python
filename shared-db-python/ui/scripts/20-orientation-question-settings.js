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
    const recordButton = event.target.closest('[data-question-view], [data-question-edit], [data-question-cancel]');
    if (recordButton) {
      const panel = recordButton.closest('.set-view');
      const form = panel.querySelector('[data-question-editor]');
      const id = recordButton.dataset.questionView || recordButton.dataset.questionEdit;
      const question = id && JSON.parse(panel.querySelector('#orientation-quiz-question-data').textContent)
        .find(item => String(item.id) === id);
      if (recordButton.matches('[data-question-view]')) {
        if (!question) return;
        const dialog = panel.querySelector('[data-question-dialog="answers"]');
        dialog.querySelector('[data-question-view-title]').textContent = question.text;
        const options = dialog.querySelector('[data-question-view-options]');
        options.replaceChildren(...question.options.map(option => {
          const item = document.createElement('li');
          item.textContent = option.text;
          if (option.correct) {
            const badge = document.createElement('strong');
            badge.className = 'si-status-badge active';
            badge.textContent = 'Correct';
            item.append(' ', badge);
          }
          return item;
        }));
        dialog.querySelector('[data-question-view-expected]').textContent = question.options.length
          ? '' : (question.answer ? 'Expected answer: ' + question.answer : 'No answer recorded.');
        dialog.showModal();
        return;
      }
      const edit = question?.edit;
      form.reset();
      form.elements.action.value = edit ? 'question_edit' : 'question';
      form.elements.question_id.value = edit?.id || '';
      form.elements.question.value = edit?.question || '';
      form.elements.question_type.value = edit?.type || 'single';
      form.elements.question_type.dataset.previous = form.elements.question_type.value;
      form.elements.minutes.value = ['0.5', '1', '2', '5'].includes(edit?.minutes) ? edit.minutes : '0.5';
      form.elements.expected.value = edit?.expected || '';
      const media = form.elements.question_media;
      media.hidden = media.disabled = true;
      media.required = false;
      const list = form.querySelector('[data-question-answers]');
      const template = form.querySelector('[data-question-answer-template]');
      const choices = edit?.options || [];
      list.replaceChildren();
      for (let index = 0; index < Math.max(2, choices.length); index++) {
        const row = template.content.firstElementChild.cloneNode(true);
        row.querySelector('[name="answer"]').value = choices[index]?.text || '';
        row.querySelector('[name="correct"]').checked = choices[index]?.correct || (!edit && index === 0);
        list.append(row);
      }
      form.querySelector('[data-question-submit]').textContent = edit ? 'Save changes' : 'Save question';
      form.querySelector('[data-question-cancel]').hidden = !edit;
      setRows(form);
      form.elements.question.focus();
      return;
    }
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
      if (input.value === 'tf' || input.value === 'yn') {
        const labels = input.value === 'tf' ? ['True', 'False'] : ['Yes', 'No'];
        [...form.querySelectorAll('[name="answer"]')].slice(0, 2).forEach((answer, index) => { answer.value = labels[index]; });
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
        item.className = 'quiz-draft-card';
        const label = document.createElement('label');
        label.className = 'quiz-draft-question';
        const check = document.createElement('input');
        check.type = 'checkbox';
        check.checked = true;
        check.value = index;
        check.dataset.questionDraft = '';
        const prompt = document.createElement('span');
        prompt.textContent = (index + 1) + '. ' + draft.question;
        label.append(check, prompt);
        const answers = document.createElement('ul');
        answers.className = 'quiz-draft-options';
        const choices = draft.type === 'text' ? [draft.expected] : draft.answers;
        choices.forEach((value, choiceIndex) => {
          const answer = document.createElement('li');
          const correct = draft.type === 'text' || draft.correct.includes(choiceIndex);
          answer.className = correct ? 'quiz-draft-option is-correct' : 'quiz-draft-option';
          const marker = document.createElement('span');
          marker.className = 'quiz-draft-option-marker';
          marker.textContent = draft.type === 'text' ? '✓' : String.fromCharCode(65 + choiceIndex);
          marker.setAttribute('aria-hidden', 'true');
          const text = document.createElement('span');
          text.textContent = value;
          answer.append(marker, text);
          if (correct) {
            const badge = document.createElement('strong');
            badge.className = 'quiz-draft-correct';
            badge.textContent = draft.type === 'text' ? 'Expected answer' : '✓ Correct';
            answer.append(badge);
          }
          answers.append(answer);
        });
        item.append(label, answers);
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
