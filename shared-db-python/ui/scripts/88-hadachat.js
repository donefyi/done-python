(() => {
  const root = document.querySelector('.academy-hadachat.active');
  const endpoint = document.getElementById('done-logout')?.dataset.hadachatUrl;
  if (!root || !endpoint) return;
  let busy = false;

  function mountComposer() {
    const dialog = root.querySelector('[data-chat-compose]');
    if (!dialog) return;
    dialog.removeAttribute('open');
    dialog.showModal();
    dialog.addEventListener('cancel', event => {
      event.preventDefault();
      update(endpoint);
    });
  }

  async function update(url, body, addHistory = true) {
    if (busy) return;
    busy = true;
    root.setAttribute('aria-busy', 'true');
    const error = root.querySelector('[data-chat-compose-error]') || root.querySelector('[data-chat-error]');
    error.hidden = true;
    try {
      const response = await fetch(url, {
        method: body ? 'POST' : 'GET', body, headers: { 'X-Academy-Hadachat': '1' },
      });
      const html = await response.text();
      if (!response.ok) throw new Error(response.headers.get('Content-Type')?.startsWith('text/plain')
        ? html : 'Unable to update Had a Chat.');
      const next = new DOMParser().parseFromString(html, 'text/html').querySelector('.academy-hadachat.active');
      if (!next) throw new Error('Unable to load Had a Chat. Try again.');
      root.replaceChildren(...next.childNodes);
      if (addHistory && response.url !== location.href) history.pushState(null, '', response.url);
      mountComposer();
    } catch (problem) {
      error.textContent = problem.message;
      error.hidden = false;
      error.scrollIntoView({ block: 'nearest' });
    } finally {
      busy = false;
      root.removeAttribute('aria-busy');
    }
  }

  root.addEventListener('click', event => {
    const link = event.target.closest('a[href]');
    if (!link || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const url = new URL(link.href);
    if (url.origin !== location.origin || url.pathname !== endpoint) return;
    event.preventDefault();
    update(url);
  });

  root.addEventListener('change', event => {
    if (!event.target.matches('[data-chat-followup]')) return;
    const date = event.target.form.querySelector('[data-chat-due]');
    date.hidden = !event.target.checked;
    date.querySelector('input').required = event.target.checked;
  });

  root.addEventListener('submit', event => {
    const form = event.target;
    event.preventDefault();
    const data = new FormData(form, event.submitter);
    if (form.method === 'get') {
      update(endpoint + '?' + new URLSearchParams(data));
    } else {
      update(endpoint, data);
    }
  });
  window.addEventListener('popstate', () => {
    if (location.pathname === endpoint && !location.hash) update(location.href, undefined, false);
  });
  mountComposer();
})();
