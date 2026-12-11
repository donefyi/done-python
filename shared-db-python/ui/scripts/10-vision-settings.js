(() => {
  const settings = document.getElementById('view-settings');
  if (!settings) return;

  settings.addEventListener('click', event => {
    const control = event.target.closest('[data-mvv-add], [data-mvv-remove]');
    if (!control) return;
    const form = control.closest('[data-mvv-settings]');
    const list = form.querySelector('[data-mvv-values]');
    if (control.matches('[data-mvv-add]')) {
      list.append(form.querySelector('[data-mvv-template]').content.cloneNode(true));
      list.lastElementChild.querySelector('input').focus();
    } else {
      const row = control.closest('[data-mvv-value]');
      const adjacent = row.nextElementSibling || row.previousElementSibling;
      row.remove();
      (adjacent?.querySelector('[data-mvv-remove]') || form.querySelector('[data-mvv-add]')).focus();
    }
  });

  settings.addEventListener('input', event => {
    const form = event.target.closest('[data-mvv-settings]');
    if (form && form.getAttribute('aria-busy') !== 'true') {
      form.querySelector('[data-mvv-status]').textContent = '';
    }
  });

  settings.addEventListener('submit', async event => {
    const form = event.target;
    if (!form.matches('[data-mvv-settings]')) return;
    event.preventDefault();
    if (form.getAttribute('aria-busy') === 'true') return;
    const data = new FormData(form);
    const controls = [...form.querySelectorAll('button, input:not([type="hidden"]), textarea')];
    const status = form.querySelector('[data-mvv-status]');
    form.setAttribute('aria-busy', 'true');
    controls.forEach(control => { control.disabled = true; });
    status.textContent = 'Saving…';
    try {
      const response = await fetch(form.getAttribute('action'), { method: 'POST', body: data });
      if (response.redirected) throw new Error('Your session expired. Sign in again to continue.');
      const result = response.headers.get('Content-Type')?.includes('application/json') ? await response.json() : {};
      if (!response.ok || !result.saved) throw new Error(result.error || 'Could not save Mission, Vision & Values.');
      status.textContent = 'Saved for this location.';
    } catch (error) {
      status.textContent = error.message;
    } finally {
      form.removeAttribute('aria-busy');
      controls.forEach(control => { control.disabled = false; });
    }
  });
})();
