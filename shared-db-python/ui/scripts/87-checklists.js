window.updateAcademyChecklistBuilder = function(root) {
    const form = root.querySelector('[data-checklist-builder]');
    if (!form) return;
    const { department, program } = form.elements;
    for (const option of program.options) {
      option.disabled = Boolean(option.value) && option.dataset.department !== department.value;
      option.hidden = option.disabled;
    }
    if (program.selectedOptions[0]?.disabled) program.selectedIndex = 0;
    const rows = [...form.querySelectorAll('.checklist-builder-item')];
    form.querySelector('[data-checklist-no-items]').hidden = rows.length > 0;
    const preview = root.querySelector('[data-checklist-preview]');
    preview.replaceChildren();
    function append(tag, className, value) {
      const element = document.createElement(tag);
      element.className = className;
      element.textContent = value;
      preview.append(element);
    }
    const title = form.elements.name.value.trim();
    if (title || rows.length) {
      const shift = form.elements.type.value;
      append('span', 'type-tag ' + shift, shift);
      append('h4', 'pv-title', title || 'Untitled checklist');
    } else {
      append('p', 'checklist-empty-items', 'Start typing to preview your checklist.');
    }
    rows.forEach((row, index) => {
      row.querySelector('[data-checklist-number]').textContent = index + 1;
      row.querySelector('[name="required"]').value = row.querySelector('[data-checklist-required]').checked ? '1' : '0';
      const critical = row.querySelector('[data-checklist-critical-toggle]').checked;
      const rule = row.querySelector('[data-checklist-critical]');
      row.querySelector('[data-checklist-critical-fields]').hidden = !critical;
      if (!critical) rule.value = '';
      else if (!rule.value) rule.value = 'always';
      row.querySelector('.checklist-range').hidden = rule.value !== 'range';
      for (const attachment of row.querySelectorAll('[data-checklist-attachment]')) attachment.name = 'attachments_' + index;
      const response = row.querySelector('[name="item_type"]').selectedOptions[0].textContent;
      const label = row.querySelector('[name="label"]').value.trim();
      append('div', 'pv-item', response + ' · ' + (label || 'Untitled item') + (critical ? ' · Critical' : ''));
    });
};

document.getElementById('view-settings')?.addEventListener('click', event => {
  const control = event.target.closest('[data-checklist-add], [data-checklist-remove]');
  const panel = control?.closest('#set-view-checklistsdepts');
  if (!panel) return;
  const form = control.closest('[data-checklist-builder]');
  if (control.matches('[data-checklist-add]')) {
    const items = form.querySelector('[data-checklist-builder-items]');
    if (items.children.length >= 200) return;
    items.append(form.querySelector('[data-checklist-builder-template]').content.cloneNode(true));
    items.lastElementChild.querySelector('input').focus();
  } else {
    control.closest('.checklist-builder-item').remove();
  }
  window.updateAcademyChecklistBuilder(panel);
});

document.getElementById('view-settings')?.addEventListener('input', event => {
  const panel = event.target.closest('#set-view-checklistsdepts');
  if (panel && event.target.closest('[data-checklist-builder]')) window.updateAcademyChecklistBuilder(panel);
});

(() => {
  const root = document.querySelector('.academy-checklists.active');
  const endpoint = document.getElementById('done-logout')?.dataset.checklistsUrl;
  if (!root || !endpoint) return;
  let busy = false;
  const updateBuilder = () => window.updateAcademyChecklistBuilder(root);
  updateBuilder();

  async function update(url, body, addHistory = true) {
    if (busy) return;
    busy = true;
    root.setAttribute('aria-busy', 'true');
    const error = root.querySelector('[data-checklist-error]');
    error.hidden = true;
    try {
      const response = await fetch(url, {
        method: body ? 'POST' : 'GET', body, headers: { 'X-Academy-Checklists': '1' },
      });
      const html = await response.text();
      if (!response.ok) throw new Error(response.headers.get('Content-Type')?.startsWith('text/plain') ? html : 'Unable to update the checklist.');
      const next = new DOMParser().parseFromString(html, 'text/html').querySelector('.academy-checklists.active');
      if (!next) throw new Error('Unable to load the checklist. Try again.');
      root.replaceChildren(...next.childNodes);
      updateBuilder();
      if (addHistory && response.url !== location.href) history.pushState(null, '', response.url);
      const heading = root.querySelector('.topbar h1');
      heading.tabIndex = -1;
      heading.focus({ preventScroll: true });
      root.querySelector('.content-wrap').scrollTop = 0;
    } catch (problem) {
      error.textContent = problem.message || 'Unable to update the checklist.';
      error.hidden = false;
      error.scrollIntoView({ block: 'nearest' });
    } finally {
      busy = false;
      root.removeAttribute('aria-busy');
    }
  }

  root.addEventListener('click', event => {
    const add = event.target.closest('[data-checklist-add]');
    if (add) {
      const items = root.querySelector('[data-checklist-builder-items]');
      if (items.children.length >= 200) return;
      const template = root.querySelector('[data-checklist-builder-template]');
      items.append(template.content.cloneNode(true));
      updateBuilder();
      items.lastElementChild.querySelector('input').focus();
      return;
    }
    const remove = event.target.closest('[data-checklist-remove]');
    if (remove) {
      const item = remove.closest('.checklist-builder-item');
      item.remove();
      updateBuilder();
      return;
    }
    const link = event.target.closest('a[href]');
    if (!link || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const url = new URL(link.href);
    if (url.origin !== location.origin || url.pathname !== endpoint) return;
    event.preventDefault();
    update(url);
  });

  root.addEventListener('input', event => {
    if (event.target.matches('[data-checklist-report-search]')) {
      const query = event.target.value.trim().toLocaleLowerCase();
      const rows = [...root.querySelectorAll('[data-checklist-report-row]')];
      for (const row of rows) row.hidden = !row.dataset.search.toLocaleLowerCase().includes(query);
      root.querySelector('[data-checklist-report-empty]').hidden = !rows.length || rows.some(row => !row.hidden);
    }
    if (event.target.closest('[data-checklist-builder]')) updateBuilder();
    const runner = event.target.closest('[data-checklist-runner]');
    if (!runner) return;
    const items = [...runner.querySelectorAll('[data-checklist-item]')];
    const completed = items.filter(item => [...item.querySelectorAll('input[name^="item_"]')].some(input =>
      ['radio', 'checkbox'].includes(input.type) ? input.checked : input.value.trim())).length;
    const bar = root.querySelector('[data-checklist-progress]');
    if (bar) bar.style.width = `${items.length ? completed * 100 / items.length : 0}%`;
    const label = root.querySelector('[data-checklist-progress-label]');
    if (label) label.textContent = `${completed} of ${items.length} complete`;
  });

  root.addEventListener('change', async event => {
    if (!event.target.matches('[data-checklist-qr]') || !event.target.files.length) return;
    const item = event.target.closest('.checklist-evidence') || event.target.closest('[data-checklist-item]');
    const status = item.querySelector('[data-checklist-qr-status]');
    const field = item.querySelector('[data-checklist-qr-value], input[name^="item_"]');
    try {
      const bitmap = await createImageBitmap(event.target.files[0]);
      const canvas = document.createElement('canvas');
      const scale = Math.min(1, 1600 / Math.max(bitmap.width, bitmap.height));
      canvas.width = Math.max(1, Math.round(bitmap.width * scale));
      canvas.height = Math.max(1, Math.round(bitmap.height * scale));
      const context = canvas.getContext('2d');
      context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      bitmap.close();
      const image = context.getImageData(0, 0, canvas.width, canvas.height);
      const code = window.jsQR?.(image.data, image.width, image.height);
      if (!code?.data) throw new Error();
      field.value = code.data;
      field.dispatchEvent(new Event('input', { bubbles: true }));
      status.textContent = 'QR code scanned.';
    } catch {
      status.textContent = 'Could not read the QR code. Try another image or enter the value.';
    } finally {
      event.target.value = '';
    }
  });

  root.addEventListener('submit', event => {
    event.preventDefault();
    update(endpoint, new FormData(event.target, event.submitter));
  });

  window.addEventListener('popstate', () => {
    if (location.pathname === endpoint && !location.hash) update(location.href, undefined, false);
  });
})();
