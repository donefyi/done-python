(() => {
  const dialog = document.querySelector('[data-notes-url]');
  if (!dialog) return;
  const endpoint = new URL(dialog.dataset.notesUrl, window.location.href);
  let pending;

  async function refresh(query = '', body) {
    if (pending) return;
    const request = new AbortController();
    pending = request;
    dialog.setAttribute('aria-busy', 'true');
    const status = dialog.querySelector('[data-notes-error]');
    const target = new URL(query || endpoint.href, endpoint);
    if (status.getAttribute('role') === 'alert') status.hidden = true;
    try {
      const response = await fetch(target, {
        method: body ? 'POST' : 'GET', body, signal: request.signal,
      });
      const html = await response.text();
      if (!response.ok) {
        throw new Error(response.headers.get('Content-Type')?.startsWith('text/plain')
          ? html : 'Unable to load or save the note. Try again.');
      }
      const panel = new DOMParser().parseFromString(html, 'text/html').querySelector('[data-notes-panel]');
      if (!panel) throw new Error('Unable to load My Notes. Try again.');
      if (pending !== request) return;
      dialog.replaceChildren(panel);
      const focus = target.hash === '#notes-sharing'
        ? panel.querySelector('#notes-sharing select') : panel.querySelector('textarea');
      (focus || panel.querySelector('[data-notes-close]')).focus();
    } catch (error) {
      if (pending !== request) return;
      status.textContent = error.message;
      status.hidden = false;
    } finally {
      if (pending === request) {
        pending = null;
        dialog.removeAttribute('aria-busy');
      }
    }
  }

  function open() {
    if (dialog.open) return;
    dialog.innerHTML = '<div class="notes-body"><button type="button" data-notes-close>Close</button>'
      + '<p data-notes-error role="status">Loading My Notes…</p></div>';
    dialog.showModal();
    refresh();
  }

  function filterNotes() {
    const search = dialog.querySelector('[data-notes-search]').value.trim().toLocaleLowerCase();
    const filter = dialog.querySelector('.nt-tag-chip.active');
    const cards = [...dialog.querySelectorAll('[data-note-category]')];
    cards.forEach(card => {
      const matchesFilter = filter.hasAttribute('data-starred')
        ? card.dataset.noteStarred === 'true'
        : !filter.dataset.category || filter.dataset.category === card.dataset.noteCategory;
      card.hidden = !matchesFilter || !card.textContent.toLocaleLowerCase().includes(search);
    });
    dialog.querySelector('[data-notes-empty]').hidden = cards.some(card => !card.hidden);
  }

  dialog.addEventListener('close', () => {
    if (dialog.open) return;
    pending?.abort();
    pending = null;
    dialog.removeAttribute('aria-busy');
  });
  dialog.addEventListener('click', event => {
    if (event.target === dialog || event.target.closest('[data-notes-close]')) {
      pending?.abort();
      pending = null;
      dialog.close();
      return;
    }
    const link = event.target.closest('[data-notes-link]')
      || event.target.closest('.nt-note-body, .nt-note-ico')?.closest('.nt-note-card')
        .querySelector('.nt-note-top a');
    if (link) {
      event.preventDefault();
      refresh(link.getAttribute('href'));
      return;
    }
    const chip = event.target.closest('.nt-tag-chip');
    if (chip) {
      dialog.querySelectorAll('.nt-tag-chip').forEach(button => {
        button.classList.toggle('active', button === chip);
        button.setAttribute('aria-pressed', String(button === chip));
      });
      filterNotes();
    }
  });
  dialog.addEventListener('input', event => {
    if (event.target.matches('[data-notes-search]')) filterNotes();
  });
  dialog.addEventListener('submit', event => {
    event.preventDefault();
    if (pending) return;
    if (event.submitter?.value === 'delete' && !window.confirm('Delete this note?')) return;
    refresh('', new FormData(event.target, event.submitter));
  });

  window.AcademyNotes = { open };
})();
