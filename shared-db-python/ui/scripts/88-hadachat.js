(() => {
  const root = document.querySelector('.academy-hadachat.active');
  const endpoint = document.getElementById('done-logout')?.dataset.hadachatUrl;
  if (!root || !endpoint) return;
  let busy = false;

  function addTopic(dialog) {
    const field = dialog.querySelector('[data-chat-topic-input]');
    const topic = field.value.trim();
    if (!topic) {
      field.focus();
      return;
    }
    const topics = dialog.querySelector('[data-chat-topics]');
    let option = [...topics.querySelectorAll('input')].find(input =>
      input.value.toLocaleLowerCase() === topic.toLocaleLowerCase());
    if (!option) {
      const label = document.createElement('label');
      const text = document.createElement('span');
      option = document.createElement('input');
      option.type = 'radio';
      option.name = 'topic';
      option.value = topic;
      option.required = true;
      text.textContent = topic;
      label.append(option, text);
      topics.append(label);
    }
    option.checked = true;
    field.value = '';
    option.focus();
  }

  function mountDialog() {
    const dialog = root.querySelector('[data-chat-detail], [data-chat-compose]');
    if (!dialog) return;
    dialog.removeAttribute('open');
    dialog.showModal();
    dialog.addEventListener('cancel', event => {
      event.preventDefault();
      update(dialog.querySelector('[data-chat-close]').href);
    });
  }

  async function update(url, body, addHistory = true) {
    if (busy) return;
    busy = true;
    root.setAttribute('aria-busy', 'true');
    const error = root.querySelector('[data-chat-detail-error], [data-chat-compose-error]') || root.querySelector('[data-chat-error]');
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
      const scroll = ['.hcv-main', '.hcv-list-items'].map(selector => [selector, root.querySelector(selector).scrollTop]);
      const toggleDialog = root.querySelector('dialog') || next.querySelector('dialog');
      root.replaceChildren(...next.childNodes);
      if (addHistory && response.url !== location.href) history.pushState(null, '', response.url);
      if (toggleDialog) for (const [selector, top] of scroll) root.querySelector(selector).scrollTop = top;
      mountDialog();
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
    const add = event.target.closest('[data-chat-topic-add]');
    if (add) {
      addTopic(add.closest('dialog'));
      return;
    }
    const link = event.target.closest('a[href]');
    if (!link || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const url = new URL(link.href);
    if (url.origin !== location.origin || url.pathname !== endpoint) return;
    event.preventDefault();
    update(url);
  });

  root.addEventListener('keydown', event => {
    if (event.key !== 'Enter' || event.isComposing || !event.target.matches('[data-chat-topic-input]')) return;
    event.preventDefault();
    addTopic(event.target.closest('dialog'));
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
      const filter = new URL(location.href).searchParams.get('filter');
      if (filter) data.set('filter', filter);
      update(endpoint, data);
    }
  });
  window.addEventListener('popstate', () => {
    if (location.pathname === endpoint && !location.hash) update(location.href, undefined, false);
  });
  mountDialog();
})();
