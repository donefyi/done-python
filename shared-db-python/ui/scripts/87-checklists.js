(() => {
  const root = document.querySelector('.academy-checklists.active');
  const endpoint = document.getElementById('done-logout')?.dataset.checklistsUrl;
  if (!root || !endpoint) return;
  let busy = false;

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
      items.lastElementChild.querySelector('input').focus();
      return;
    }
    const remove = event.target.closest('[data-checklist-remove]');
    if (remove) {
      const item = remove.closest('.checklist-builder-item');
      if (item.parentElement.children.length > 1) item.remove();
      else item.querySelector('[name="label"]').focus();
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
    if (event.target.matches('[data-checklist-critical]')) {
      event.target.closest('.checklist-builder-item').querySelector('.checklist-range').hidden =
        event.target.value !== 'range';
    }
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
    const item = event.target.closest('[data-checklist-item]');
    const status = item.querySelector('[data-checklist-qr-status]');
    const field = item.querySelector('input[name^="item_"]');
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
