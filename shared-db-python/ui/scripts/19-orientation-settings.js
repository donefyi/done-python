(() => {
  const settings = document.getElementById('view-settings');
  if (!settings) return;

  async function load(panel, url, body, focusTitle = false) {
    if (panel.getAttribute('aria-busy') === 'true') return;
    const status = panel.querySelector('[data-orientation-status]');
    const buttons = [...panel.querySelectorAll('button:not([disabled])')];
    panel.setAttribute('aria-busy', 'true');
    buttons.forEach(button => { button.disabled = true; });
    status.hidden = false;
    status.textContent = body ? 'Saving…' : 'Loading programs…';
    try {
      const response = await fetch(url, { method: body ? 'POST' : 'GET', body });
      if (response.redirected) throw new Error('Your session expired. Sign in again to continue.');
      if (!response.ok) {
        const result = response.headers.get('Content-Type')?.includes('application/json') ? await response.json() : {};
        throw new Error(result.error || 'Orientation Programs could not be loaded or saved.');
      }
      const html = new DOMParser().parseFromString(await response.text(), 'text/html');
      const replacement = html.getElementById(panel.id);
      if (!replacement) throw new Error('Orientation Programs could not be refreshed.');
      const active = panel.classList.contains('active');
      replacement.classList.toggle('active', active);
      panel.replaceWith(replacement);
      if (active) {
        const target = replacement.querySelector(focusTitle ? '.orientation-program-form' : '[data-orientation-editor]') || replacement;
        target.scrollIntoView({ block: 'nearest' });
        target.querySelector('input[name="title"], select')?.focus({ preventScroll: true });
      }
    } catch (error) {
      status.textContent = error.message;
      const form = panel.querySelector('[data-orientation-editor]');
      if (form) {
        form.prepend(status);
      }
      if (panel.classList.contains('active')) status.scrollIntoView({ block: 'nearest' });
    } finally {
      panel.removeAttribute('aria-busy');
      buttons.forEach(button => { button.disabled = false; });
    }
  }

  settings.addEventListener('click', event => {
    const assist = event.target.closest('[data-orientation-session-ai]');
    if (assist) {
      const form = assist.form;
      const choice = form.elements.program?.selectedOptions[0];
      AIAssist.open('orientation', { form, program: choice?.value ? choice.textContent : '' });
      return;
    }
    const link = event.target.closest('[data-orientation-link]');
    if (link && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      const panel = link.closest('.set-view');
      const editor = panel.querySelector('[data-orientation-session-editor]');
      if (link.matches('[data-session-create]') && editor?.elements.action.value === 'create') {
        editor.elements.title.focus();
      } else {
        load(panel, link.href);
      }
      return;
    }

    const control = event.target.closest('[data-orientation-create], [data-orientation-add], [data-orientation-move], [data-orientation-remove]');
    if (!control) return;
    const panel = control.closest('.set-view');
    if (control.matches('[data-orientation-create]')) {
      const editor = panel.querySelector('.orientation-program-form');
      if (editor.querySelector('input[name="action"]').value !== 'create') {
        load(panel, editor.getAttribute('action'), undefined, true);
      } else {
        editor.querySelector('input[name="title"]').focus();
      }
      return;
    }
    const form = control.form;
    const list = form.querySelector('[data-orientation-entries]');
    const row = control.closest('[data-orientation-entry]');
    if (control.matches('[data-orientation-remove]')) {
      const next = row.nextElementSibling || row.previousElementSibling;
      row.remove();
      (next?.querySelector('[data-orientation-remove]') || form.querySelector('[data-orientation-catalog]')).focus();
      return;
    }
    if (control.dataset.orientationMove) {
      const up = control.dataset.orientationMove === 'up';
      const target = up ? row.previousElementSibling : row.nextElementSibling;
      if (target) {
        if (up) target.before(row);
        else target.after(row);
        control.focus();
      }
      return;
    }

    const kind = control.dataset.orientationAdd;
    const select = form.querySelector('[data-orientation-catalog]');
    const template = form.querySelector('[data-orientation-template="' + kind + '"]');
    const entry = template.content.firstElementChild.cloneNode(true);
    if (kind === 'session') {
      if (!select.value) {
        select.focus();
        return;
      }
      const existing = [...list.querySelectorAll('input[type="hidden"][name="entry_value"]')].find(input => input.value === select.value);
      if (existing) {
        existing.closest('li').querySelector('[data-orientation-remove]').focus();
        return;
      }
      entry.querySelector('[name="entry_value"]').value = select.value;
      entry.querySelector('[data-orientation-session-title]').textContent = select.selectedOptions[0].textContent;
      select.value = '';
    }
    list.append(entry);
    entry.querySelector('input:not([type="hidden"]), [data-orientation-move]').focus();
  });

  settings.addEventListener('submit', event => {
    const form = event.target;
    if (!form.matches('[data-orientation-form]')) return;
    event.preventDefault();
    const confirm = event.submitter?.dataset.orientationConfirm;
    if (confirm && !window.confirm(confirm)) return;
    const panel = form.closest('.set-view');
    const data = new FormData(form);
    if (event.submitter?.name) data.set(event.submitter.name, event.submitter.value);
    const url = new URL(form.getAttribute('action'), location.href);
    if (form.method === 'get') {
      url.search = new URLSearchParams(data);
      load(panel, url);
    } else {
      load(panel, url, data);
    }
  });
})();
