window.FranchiseGate = {
  requestAccess() {
    const entry = document.getElementById('franchisesettings-sub-item');
    if (entry) Settings.selectSub(entry, 'franchisesettings');
  }
};

(() => {
  const settings = document.getElementById('view-settings');
  if (!settings) return;

  async function load(panel, url, body) {
    if (panel.getAttribute('aria-busy') === 'true') return;
    const status = panel.querySelector('[data-franchise-status]');
    const buttons = [...panel.querySelectorAll('button[type="submit"]:not([disabled])')];
    panel.setAttribute('aria-busy', 'true');
    buttons.forEach(button => { button.disabled = true; });
    status.hidden = false;
    status.textContent = body ? 'Saving…' : 'Loading folder…';
    try {
      const response = await fetch(url, { method: body ? 'POST' : 'GET', body });
      if (response.redirected) throw new Error('Your session expired. Sign in again to continue.');
      if (!response.ok) {
        const result = response.headers.get('Content-Type')?.includes('application/json') ? await response.json() : {};
        throw new Error(result.error || 'Franchise Manuals could not be loaded or saved.');
      }
      const document = new DOMParser().parseFromString(await response.text(), 'text/html');
      const replacement = document.getElementById(panel.id);
      if (!replacement) throw new Error('Franchise Manuals could not be refreshed.');
      replacement.classList.toggle('active', panel.classList.contains('active'));
      panel.replaceWith(replacement);
      if (replacement.classList.contains('active')) {
        const message = replacement.querySelector('[data-franchise-status]');
        if (!message.hidden) message.scrollIntoView({ block: 'nearest' });
      }
    } catch (error) {
      status.textContent = error.message;
      if (panel.classList.contains('active')) status.scrollIntoView({ block: 'nearest' });
    } finally {
      panel.removeAttribute('aria-busy');
      buttons.forEach(button => { button.disabled = false; });
    }
  }

  async function previewFile(link) {
    const panel = link.closest('.set-view');
    const dialog = panel.querySelector('[data-franchise-dialog]');
    if (dialog.open || panel.getAttribute('aria-busy') === 'true') return;
    const title = link.dataset.franchisePreview;
    const body = dialog.querySelector('[data-preview-body]');
    const request = new AbortController();
    let objectUrl;
    dialog.querySelector('[data-preview-title]').textContent = title;
    dialog.querySelector('[data-preview-download]').href = link.href;
    body.textContent = 'Loading preview…';
    dialog.addEventListener('close', () => {
      request.abort();
      body.replaceChildren();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      if (link.isConnected) link.focus();
    }, { once: true });
    dialog.showModal();

    const url = new URL(link.href);
    url.searchParams.set('preview', '1');
    try {
      const response = await fetch(url, { signal: request.signal });
      if (response.status === 415) {
        body.textContent = 'This file format has no preview. Use Download to open it.';
        return;
      }
      if (!response.ok || response.redirected) throw new Error('File unavailable');
      const file = await response.blob();
      if (request.signal.aborted) return;
      if (file.type === 'text/plain') {
        const text = document.createElement('pre');
        text.textContent = await file.text();
        if (!request.signal.aborted) body.replaceChildren(text);
        return;
      }
      const image = file.type.startsWith('image/');
      if (!image && file.type !== 'application/pdf') throw new Error('Preview unavailable');
      const media = document.createElement(image ? 'img' : 'iframe');
      if (image) {
        media.alt = title;
        media.addEventListener('error', () => {
          if (!request.signal.aborted) body.textContent = 'The image could not be displayed. You can still download it.';
        }, { once: true });
      } else {
        media.title = title;
      }
      objectUrl = URL.createObjectURL(file);
      media.src = objectUrl;
      body.replaceChildren(media);
    } catch (error) {
      if (!request.signal.aborted) body.textContent = 'The preview could not be loaded. Try again or download the file.';
    }
  }

  settings.addEventListener('click', event => {
    const link = event.target.closest('[data-franchise-navigation], [data-franchise-preview]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (link.matches('[data-franchise-preview]')) previewFile(link);
    else load(link.closest('.set-view'), link.href);
  });

  settings.addEventListener('submit', event => {
    const form = event.target;
    if (!form.matches('[data-franchise-form]')) return;
    event.preventDefault();
    if (form.dataset.franchiseConfirm && !window.confirm(form.dataset.franchiseConfirm)) return;
    load(form.closest('.set-view'), form.getAttribute('action'), new FormData(form));
  });
})();
