(() => {
  const dialog = document.querySelector('[data-commendation-url]');
  if (!dialog) return;
  const endpoint = dialog.dataset.commendationUrl;
  let busy = false;
  let page = 1;
  let direction = 0;

  function renderHistory() {
    const search = dialog.querySelector('[data-commendation-history-search]');
    const query = search.value.trim().toLocaleLowerCase();
    const size = Number(dialog.querySelector('[data-commendation-page-size]').value);
    const rows = [...dialog.querySelectorAll('[data-commendation-row]')];
    if (direction) rows.sort((a, b) => direction * a.dataset.recipient.localeCompare(b.dataset.recipient));
    const matches = rows.filter(row => row.textContent.toLocaleLowerCase().includes(query));
    const count = Math.ceil(matches.length / size);
    page = Math.max(1, Math.min(page, count));
    const start = (page - 1) * size;
    const end = Math.min(start + size, matches.length);
    const empty = dialog.querySelector('[data-commendation-empty]');
    for (const row of rows) {
      empty.before(row);
      row.hidden = true;
    }
    matches.slice(start, end).forEach((row, index) => {
      row.hidden = false;
      row.querySelector('[data-row-number]').textContent = start + index + 1;
    });
    empty.hidden = matches.length > 0;
    dialog.querySelector('[data-commendation-range]').textContent = matches.length
      ? `Showing ${start + 1} to ${end} of ${matches.length} entries` : 'Showing 0 entries';
    const nav = dialog.querySelector('[data-commendation-pages]');
    nav.replaceChildren();
    if (!count) return;
    function button(label, target, disabled, accessibleName = label) {
      const item = document.createElement('button');
      item.type = 'button';
      item.textContent = label;
      item.dataset.historyPage = target;
      item.disabled = disabled;
      item.setAttribute('aria-label', accessibleName);
      if (target === page && !disabled) item.setAttribute('aria-current', 'page');
      nav.append(item);
    }
    button('‹', page - 1, page === 1, 'Previous page');
    for (let index = 1; index <= count; index++) button(String(index), index, false, 'Page ' + index);
    button('›', page + 1, page === count, 'Next page');
  }

  async function update(body) {
    if (busy) return;
    busy = true;
    dialog.setAttribute('aria-busy', 'true');
    try {
      const response = await fetch(endpoint, { method: body ? 'POST' : 'GET', body });
      const html = await response.text();
      if (!response.ok) {
        throw new Error(response.headers.get('Content-Type')?.startsWith('text/plain')
          ? html : 'Unable to complete the commendation request. Try again.');
      }
      const content = new DOMParser().parseFromString(html, 'text/html').querySelector('[data-commendation-content]');
      if (!content) throw new Error('Unable to load commendations.');
      dialog.replaceChildren(content);
      page = 1;
      direction = 0;
      renderHistory();
      dialog.scrollTop = 0;
    } catch (problem) {
      const error = dialog.querySelector('[data-commendation-error]');
      error.textContent = problem.message;
      error.hidden = false;
    } finally {
      busy = false;
      dialog.removeAttribute('aria-busy');
    }
  }

  window.AcademyCommendations = {
    open() {
      if (dialog.open) return;
      const heading = document.createElement('h2');
      heading.id = 'commendation-title';
      heading.textContent = 'Send a Commendation';
      const status = document.createElement('p');
      status.dataset.commendationError = '';
      status.setAttribute('role', 'status');
      status.textContent = 'Loading…';
      dialog.replaceChildren(heading, status);
      dialog.showModal();
      update();
    },
  };
  document.querySelectorAll('[data-open-commendation]').forEach(button => {
    button.addEventListener('click', () => window.AcademyCommendations.open());
  });

  dialog.addEventListener('click', event => {
    if (event.target === dialog || event.target.closest('[data-commendation-close]')) dialog.close();
    const chip = event.target.closest('[data-remove-commendation-chip]');
    if (chip) {
      const input = [...dialog.querySelectorAll('input[type="checkbox"]')].find(entry => entry.value === chip.dataset.removeCommendationChip);
      input.checked = false;
      const picker = input.closest('details');
      filterUsers();
      picker.querySelector('summary').focus();
    }
    const emoji = event.target.closest('[data-commendation-emoji]');
    if (emoji) {
      const message = dialog.querySelector('[name="message"]');
      const value = emoji.dataset.commendationEmoji;
      if (message.value.length - (message.selectionEnd - message.selectionStart) + value.length <= message.maxLength) {
        message.setRangeText(value, message.selectionStart, message.selectionEnd, 'end');
        message.dispatchEvent(new Event('input', { bubbles: true }));
      }
      message.focus();
    }
    const historyPage = event.target.closest('[data-history-page]');
    const sort = event.target.closest('[data-commendation-sort]');
    if (sort) {
      direction = direction === 1 ? -1 : 1;
      sort.closest('th').setAttribute('aria-sort', direction === 1 ? 'ascending' : 'descending');
      page = 1;
      renderHistory();
    }
    if (historyPage) {
      page = Number(historyPage.dataset.historyPage);
      renderHistory();
      dialog.querySelector('[data-history-page][aria-current]')?.focus();
    }
  });
  dialog.addEventListener('submit', event => {
    event.preventDefault();
    update(new FormData(event.target));
  });

  function filterUsers() {
    const departments = new Set([...dialog.querySelectorAll('[name="department"]:checked')].map(input => input.value));
    const query = dialog.querySelector('[data-commendation-user-search]').value.trim().toLocaleLowerCase();
    const users = [...dialog.querySelectorAll('[data-recipient-department]')];
    for (const user of users) {
      const input = user.querySelector('input');
      input.disabled = departments.size > 0 && !departments.has(user.dataset.recipientDepartment);
      if (input.disabled) input.checked = false;
      user.hidden = input.disabled || !user.textContent.toLocaleLowerCase().includes(query);
    }
    dialog.querySelector('[data-commendation-users-empty]').hidden = !users.length || users.some(user => !user.hidden);
    for (const type of ['department', 'recipient']) {
      const chips = dialog.querySelector('[data-commendation-chips="' + type + '"]');
      chips.replaceChildren(...[...dialog.querySelectorAll('[name="' + type + '"]:checked')].map(input => {
        const chip = document.createElement('button');
        chip.type = 'button';
        chip.className = 'cm-ms-chip';
        chip.dataset.removeCommendationChip = input.value;
        chip.textContent = input.labels[0].textContent.trim() + ' ×';
        chip.setAttribute('aria-label', 'Remove ' + input.labels[0].textContent.trim());
        return chip;
      }));
    }
  }

  dialog.addEventListener('change', event => {
    if (event.target.matches('input[type="checkbox"]')) filterUsers();
    if (event.target.matches('[data-commendation-page-size]')) {
      page = 1;
      renderHistory();
    }
  });
  dialog.addEventListener('input', event => {
    if (event.target.matches('[data-commendation-user-search]')) filterUsers();
    if (event.target.matches('[name="message"]')) {
      dialog.querySelector('[data-commendation-preview]').textContent = event.target.value.trim().slice(0, 80) || 'Commendation';
    }
    if (event.target.matches('[data-commendation-history-search]')) {
      page = 1;
      renderHistory();
    }
  });
})();
