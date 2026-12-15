(() => {
  const settings = document.getElementById('view-settings');
  if (!settings) return;

  function updatePicker(group) {
    const choices = [...group.querySelectorAll('[data-handbook-choice]')];
    const count = choices.filter(choice => choice.checked).length;
    const label = group.querySelector('legend').textContent.trim().toLowerCase();
    const selection = group.querySelector('[data-handbook-selection]');
    selection.textContent = count ? count + ' selected' : selection.dataset.placeholder || 'Choose ' + label;
    const selectAll = group.querySelector('[data-handbook-select-all]');
    if (selectAll) {
      selectAll.checked = count === choices.length;
      selectAll.indeterminate = count > 0 && count < choices.length;
    }
    const error = group.querySelector('[data-handbook-target-error]');
    if (count && error) error.hidden = true;
  }

  settings.addEventListener('toggle', event => {
    if (event.target.matches('.handbook-target-picker[open]')) {
      updatePicker(event.target.closest('[data-handbook-target]'));
    }
  }, true);

  settings.addEventListener('click', event => {
    settings.querySelectorAll('.handbook-target-picker[open]').forEach(picker => {
      if (!picker.contains(event.target)) picker.open = false;
    });
    const toggle = event.target.closest('[data-handbook-toggle]');
    if (!toggle) return;
    const target = document.getElementById(toggle.dataset.handbookToggle);
    target.hidden = !target.hidden;
    toggle.setAttribute('aria-expanded', String(!target.hidden));
    if (!target.hidden) {
      target.querySelectorAll('[data-handbook-target]').forEach(updatePicker);
      target.querySelector('input[name="title"]')?.focus();
    }
  });

  settings.addEventListener('keydown', event => {
    const picker = event.target.closest('.handbook-target-picker[open]');
    if (event.key !== 'Escape' || !picker) return;
    picker.open = false;
    picker.querySelector('summary').focus();
  });

  settings.addEventListener('change', event => {
    const input = event.target;
    if (input.matches('[data-handbook-assignment]')) {
      input.form.querySelectorAll('[data-handbook-target]').forEach(group => {
        const selected = group.dataset.handbookTarget === input.value;
        group.hidden = !selected;
        group.disabled = !selected;
        group.querySelector('details').open = false;
        group.querySelector('[data-handbook-target-error]').hidden = true;
      });
    }
    const group = input.closest('[data-handbook-target]');
    if (group) {
      if (input.matches('[data-handbook-select-all]')) {
        group.querySelectorAll('[data-handbook-choice]').forEach(choice => { choice.checked = input.checked; });
      }
      updatePicker(group);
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
    const group = form.querySelector('[data-handbook-target]:not([disabled])');
    const selected = group && [...group.querySelectorAll('[data-handbook-choice]:checked')];
    if (selected && !selected.length) {
      group.querySelector('[data-handbook-target-error]').hidden = false;
      group.querySelector('details').open = true;
      group.querySelector('summary').focus();
      return;
    }
    const body = new FormData(form);
    if (selected) body.set('targets_' + group.dataset.handbookTarget, selected.map(choice => choice.value).join(','));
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
