(() => {
  const feed = document.querySelector('#view-feed.academy-feed.active');
  const rootUrl = document.getElementById('done-logout')?.dataset.feedUrl;
  if (!feed || !rootUrl) return;
  const messages = {
    create: 'Update published.', edit: 'Changes saved.', delete: 'Post deleted.',
    comment: 'Comment sent.', like: 'Like updated.', react: 'Reaction saved.', 'react-comment': 'Reaction saved.',
  };
  let busy = false;

  function mountComposer() {
    const dialog = feed.querySelector('[data-feed-composer]');
    if (!dialog) return;
    dialog.removeAttribute('open');
    dialog.showModal();
    dialog.addEventListener('cancel', event => {
      event.preventDefault();
      refresh(rootUrl, { addHistory: true });
    });
    const paths = JSON.parse(dialog.querySelector('#feed-audience-links').textContent);
    const pickers = [...dialog.querySelectorAll('[data-feed-audience-picker]')];
    function updateAudience() {
      let matching = paths;
      for (const picker of pickers) {
        const field = picker.dataset.feedAudiencePicker;
        const available = new Set(matching.flatMap(path => path[field] ?? []));
        const selected = new Set();
        const names = [];
        const query = picker.querySelector('[data-feed-audience-search]')?.value.trim().toLocaleLowerCase() || '';
        let visible = 0;
        for (const option of picker.querySelectorAll('.feed-audience-options label')) {
          const checkbox = option.querySelector('input');
          const name = option.querySelector('span').textContent;
          checkbox.disabled = !available.has(checkbox.value);
          if (checkbox.disabled) checkbox.checked = false;
          if (checkbox.checked) {
            selected.add(checkbox.value);
            names.push(name);
          }
          option.hidden = checkbox.disabled || !name.toLocaleLowerCase().includes(query);
          if (!option.hidden) visible++;
        }
        const value = picker.querySelector('[data-feed-audience-value]');
        value.textContent = names.length > 1 ? `${names.length} selected` : names[0] || value.dataset.placeholder;
        value.title = names.join(', ');
        const empty = picker.querySelector('[data-feed-audience-empty]');
        if (empty) empty.hidden = visible > 0;
        if (selected.size && field !== 'users') matching = matching.filter(path => selected.has(path[field]));
      }
    }
    for (const picker of pickers) {
      const value = picker.querySelector('[data-feed-audience-value]');
      value.dataset.placeholder = value.textContent;
      picker.addEventListener('change', updateAudience);
      picker.addEventListener('toggle', () => {
        if (!picker.open) return;
        for (const other of pickers) {
          if (other !== picker) other.open = false;
        }
      });
      picker.querySelector('[data-feed-audience-search]')?.addEventListener('input', updateAudience);
    }
    updateAudience();
    dialog.addEventListener('click', event => {
      for (const picker of pickers) {
        if (!picker.contains(event.target)) picker.open = false;
      }
    });
    dialog.addEventListener('keydown', event => {
      const picker = event.target.closest('[data-feed-audience-picker][open]');
      if (event.key !== 'Escape' || !picker) return;
      event.preventDefault();
      picker.open = false;
      picker.querySelector('summary').focus();
    });
    const reference = dialog.querySelector('[data-feed-reference]');
    if (!reference) return;
    const search = dialog.querySelector('[data-feed-reference-search]');
    const groups = dialog.querySelectorAll('[data-feed-reference-group]');
    function filterReferences() {
      const query = search.value.trim().toLocaleLowerCase();
      for (const group of groups) {
        const active = group.dataset.feedReferenceGroup === reference.value;
        const select = group.querySelector('select');
        group.hidden = !active;
        select.disabled = !active;
        select.required = active;
        for (const option of select.options) {
          option.hidden = Boolean(option.value) && !option.selected && !option.text.toLocaleLowerCase().includes(query);
        }
      }
    }
    reference.addEventListener('change', () => {
      search.value = '';
      filterReferences();
    });
    search.addEventListener('input', filterReferences);
    filterReferences();
  }
  mountComposer();

  async function refresh(url, { body, article, loadMore, addHistory, action } = {}) {
    if (busy) return;
    busy = true;
    feed.setAttribute('aria-busy', 'true');
    const error = feed.querySelector('[data-feed-composer][open] [data-feed-compose-error]') ||
      feed.querySelector('[data-feed-error]');
    error.hidden = true;
    try {
      const response = await fetch(url, {
        method: body ? 'POST' : 'GET',
        body,
        headers: { 'X-Academy-Feed': '1' },
        credentials: 'same-origin',
      });
      const html = await response.text();
      if (!response.ok) {
        throw new Error(response.headers.get('Content-Type')?.includes('text/plain')
          ? html : 'This feed action could not be completed. Try again.');
      }
      const incoming = new DOMParser().parseFromString(html, 'text/html').querySelector('#view-feed.academy-feed');
      if (!incoming || !incoming.querySelector('[data-feed-posts]')) {
        throw new Error('The feed could not be updated. Try again.');
      }
      if (loadMore) {
        const list = feed.querySelector('[data-feed-posts]');
        for (const post of incoming.querySelectorAll('[data-feed-posts] article')) {
          if (!document.getElementById(post.id)) list.append(post);
        }
        const next = incoming.querySelector('.load-more');
        const current = feed.querySelector('.load-more');
        if (next) current.replaceWith(next);
        else current.remove();
      } else if (article && action !== 'delete') {
        const updated = incoming.querySelector('[data-feed-posts] article');
        if (!updated || updated.id !== article.id) throw new Error('This post could not be updated. Try again.');
        article.replaceWith(updated);
        if (action === 'comment') updated.querySelector('.comment-input[id]')?.focus({ preventScroll: true });
      } else if (article && !new URL(location.href).searchParams.has('post') &&
          feed.querySelectorAll('[data-feed-posts] article').length > 1) {
        article.remove();
      } else {
        feed.replaceChildren(...incoming.childNodes);
        mountComposer();
        if (addHistory || body) {
          const destination = new URL(response.url || url, window.location.href);
          const address = destination.pathname + destination.search;
          if (location.pathname + location.search !== address) history.pushState(null, '', address);
        }
      }
      const status = feed.querySelector('[data-feed-status]');
      if (status) status.textContent = messages[action] || (loadMore ? 'More posts loaded.' : '');
    } catch (problem) {
      error.textContent = problem.message || 'The request failed. Try again.';
      error.hidden = false;
      error.scrollIntoView({ block: 'nearest' });
    } finally {
      busy = false;
      feed.removeAttribute('aria-busy');
    }
  }

  feed.addEventListener('submit', event => {
    const form = event.target;
    const url = new URL(form.getAttribute('action') || rootUrl, window.location.href);
    if (url.origin !== window.location.origin || url.pathname !== rootUrl) return;
    event.preventDefault();
    const requiredPicker = form.querySelector('[data-feed-audience-required]');
    if (requiredPicker && !requiredPicker.querySelector('input:checked')) {
      const error = form.querySelector('[data-feed-compose-error]');
      error.textContent = 'Select at least one user to send a direct message.';
      error.hidden = false;
      requiredPicker.open = true;
      (requiredPicker.querySelector('[data-feed-audience-search]') || requiredPicker.querySelector('summary')).focus();
      return;
    }
    const body = new FormData(form);
    const button = event.submitter;
    if (button?.name) body.append(button.name, button.value);
    const article = form.closest('article.post');
    if (article) body.set('detail', '1');
    refresh(url, { body, article, action: body.get('action') });
  });

  feed.addEventListener('click', event => {
    const link = event.target.closest('a[href]');
    if (!link || link.target || event.defaultPrevented || event.button !== 0 ||
        event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || link.getAttribute('href').startsWith('#')) return;
    const url = new URL(link.getAttribute('href'), window.location.href);
    if (url.origin !== location.origin || url.pathname !== rootUrl) return;
    event.preventDefault();
    const loadMore = link.hasAttribute('data-feed-more');
    refresh(url, { loadMore, addHistory: !loadMore });
  });

  window.addEventListener('popstate', () => {
    if (location.pathname === rootUrl && !location.hash) refresh(location.href);
  });
})();
