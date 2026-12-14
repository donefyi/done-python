(() => {
  const settings = document.getElementById('view-settings');
  if (!settings) return;

  settings.addEventListener('change', event => {
    if (event.target.matches('[data-department-autosave]')) event.target.form.requestSubmit();
  });

  settings.addEventListener('click', async event => {
    const toggle = event.target.closest('[data-department-expand], [data-department-job-assist], [data-department-generate-job]');
    if (!toggle) return;
    if (toggle.matches('[data-department-expand]')) {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const panel = toggle.closest('.set-view');
      const expanded = toggle.getAttribute('aria-checked') !== 'true';
      toggle.setAttribute('aria-checked', String(expanded));
      toggle.querySelector('.department-status-switch').classList.toggle('on', expanded);
      toggle.href = panel.querySelector('[data-department-search]').action + (expanded ? '' : '?view=programs');
      panel.querySelectorAll('[data-department-count]').forEach(label => { label.hidden = expanded; });
      panel.querySelectorAll('[data-department-program-list]').forEach(list => { list.hidden = !expanded; });
      return;
    }
    const form = toggle.closest('dialog').querySelector('[data-department-job-form]');
    const drafts = form.querySelector('[data-department-job-draft]');
    if (toggle.matches('[data-department-job-assist]')) {
      drafts.hidden = !drafts.hidden;
      if (!drafts.hidden) form.elements.ai_prompt.focus();
      return;
    }
    const status = form.querySelector('[data-department-job-ai-status]');
    const topic = form.elements.ai_prompt.value.trim() || form.elements.job_title.value.trim();
    if (!topic) {
      status.textContent = 'Enter a job title or tell AI Assist what the role covers.';
      return;
    }
    const data = new FormData(form);
    data.set('action', 'job_ai');
    data.set('modal', 'job');
    data.set('prompt', 'Draft a hospitality job description for this role: ' + topic.slice(0, 2000) +
      '\nReturn JSON with title, reportsTo, worksWith, qualities (array), quote (one line), description, and activities with daily, weekly, monthly, and quarterly arrays.');
    status.textContent = 'Generating draft…';
    toggle.disabled = true;
    const submit = form.querySelector('button[type="submit"]');
    submit.disabled = true;
    try {
      const response = await fetch(form.getAttribute('action'), { method: 'POST', body: data });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'AI Assist could not generate a draft.');
      const text = result.content?.find(item => item.type === 'text')?.text || '';
      const draft = JSON.parse(text.trim().replace(/^```(?:json)?\s*|\s*```$/gi, ''));
      if (typeof draft.description !== 'string' || !draft.description.trim()) throw new Error('AI Assist returned an incomplete draft.');
      for (const [field, key] of Object.entries({ job_title: 'title', reports_to: 'reportsTo', works_with: 'worksWith', quote: 'quote', description: 'description' })) {
        if (typeof draft[key] === 'string') form.elements[field].value = draft[key];
      }
      if (Array.isArray(draft.qualities)) form.elements.qualities.value = draft.qualities.join(', ');
      for (const period of ['daily', 'weekly', 'monthly', 'quarterly']) {
        if (Array.isArray(draft.activities?.[period])) form.elements[period].value = draft.activities[period].join('\n');
      }
      status.textContent = 'Draft ready. Review it before saving.';
    } catch (error) {
      status.textContent = error instanceof SyntaxError ? 'AI Assist returned an incomplete draft.' : error.message;
    } finally {
      toggle.disabled = submit.disabled = false;
    }
  });
})();
