(() => {
  const dialog = document.querySelector('[data-ideas-url]');
  if (!dialog) return;
  let busy = false;

  async function refresh(body) {
    if (busy) return;
    busy = true;
    dialog.setAttribute('aria-busy', 'true');
    const error = dialog.querySelector('[data-ideas-error]');
    if (body) error.hidden = true;
    try {
      const response = await fetch(dialog.dataset.ideasUrl, { method: body ? 'POST' : 'GET', body });
      const html = await response.text();
      if (!response.ok) {
        throw new Error(response.headers.get('Content-Type')?.startsWith('text/plain')
          ? html : 'Unable to load or save the idea. Try again.');
      }
      const next = new DOMParser().parseFromString(html, 'text/html').querySelector('[data-ideas-content]');
      if (!next) throw new Error('Unable to load My Ideas. Try again.');
      dialog.replaceChildren(next);
      dialog.scrollTop = 0;
      dialog.querySelector('[data-ideas-close]').focus({ preventScroll: true });
    } catch (problem) {
      error.textContent = problem.message;
      error.hidden = false;
    } finally {
      busy = false;
      dialog.removeAttribute('aria-busy');
    }
  }

  function open() {
    if (dialog.open || busy) return;
    const title = document.createElement('h2');
    title.id = 'academy-ideas-title';
    title.textContent = 'My Ideas';
    const status = document.createElement('p');
    status.dataset.ideasError = '';
    status.setAttribute('role', 'status');
    status.textContent = 'Loading...';
    dialog.replaceChildren(title, status);
    dialog.showModal();
    refresh();
  }

  window.AcademyIdeas = { open };
  document.querySelectorAll('[data-open-ideas]').forEach(button => button.addEventListener('click', open));
  dialog.addEventListener('click', event => {
    if (event.target === dialog || event.target.closest('[data-ideas-close]')) dialog.close();
  });
  dialog.addEventListener('submit', event => {
    event.preventDefault();
    refresh(new FormData(event.target));
  });
})();
