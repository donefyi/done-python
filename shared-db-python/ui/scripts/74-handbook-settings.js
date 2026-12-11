(() => {
  const settings = document.getElementById('view-settings');
  if (!settings) return;

  settings.addEventListener('click', event => {
    const toggle = event.target.closest('[data-handbook-toggle]');
    if (!toggle) return;
    const target = document.getElementById(toggle.dataset.handbookToggle);
    target.hidden = !target.hidden;
    toggle.setAttribute('aria-expanded', String(!target.hidden));
    if (!target.hidden) target.querySelector('input[name="title"]')?.focus();
  });

  settings.addEventListener('change', event => {
    const input = event.target;
    if (input.matches('[data-handbook-assignment]')) {
      input.form.querySelectorAll('[data-handbook-target]').forEach(group => {
        const selected = group.dataset.handbookTarget === input.value;
        const choices = group.querySelector('select');
        group.hidden = !selected;
        choices.required = selected;
        choices.disabled = !selected;
      });
    }
    if (input.matches('[data-handbook-format]')) {
      const file = input.form.querySelector('input[type="file"]');
      file.value = '';
      file.multiple = input.value === 'image';
      file.accept = file.multiple ? '.jpg,.jpeg,.png,.gif,.webp' : '.pdf,application/pdf';
    }
  });

  settings.addEventListener('submit', async event => {
    const form = event.target;
    if (!form.matches('[data-handbook-settings]')) return;
    event.preventDefault();
    const panel = form.closest('.set-view');
    if (panel.getAttribute('aria-busy') === 'true') return;
    if (form.dataset.handbookConfirm && !window.confirm(form.dataset.handbookConfirm)) return;
    const body = new FormData(form);
    body.set('action', event.submitter?.value || form.querySelector('button[name="action"]').value);
    const status = panel.querySelector('[data-handbook-settings-status]');
    const buttons = [...panel.querySelectorAll('button[type="submit"]')];
    panel.setAttribute('aria-busy', 'true');
    status.hidden = false;
    status.textContent = 'Saving…';
    buttons.forEach(button => { button.disabled = true; });
    try {
      const response = await fetch(form.getAttribute('action'), { method: 'POST', body });
      if (response.redirected) throw new Error('Your session expired. Sign in again to continue.');
      if (!response.ok) {
        const error = response.headers.get('Content-Type')?.includes('application/json') ? await response.json() : {};
        throw new Error(error.error || 'The handbook could not be saved. Try again.');
      }
      const html = new DOMParser().parseFromString(await response.text(), 'text/html');
      const updated = html.getElementById(panel.id);
      if (!updated) throw new Error('The handbook settings could not be refreshed.');
      updated.classList.toggle('active', panel.classList.contains('active'));
      panel.replaceWith(updated);
      if (updated.classList.contains('active')) {
        updated.querySelector('[data-handbook-settings-status]').scrollIntoView({ block: 'nearest' });
      }
    } catch (error) {
      status.textContent = error.message;
      status.scrollIntoView({ block: 'nearest' });
    } finally {
      panel.removeAttribute('aria-busy');
      buttons.forEach(button => { button.disabled = false; });
    }
  });
})();
