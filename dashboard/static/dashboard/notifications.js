(() => {
    const list = document.querySelector('#notification-rules');
    if (!list) return;
    const nav = document.querySelector('#nav-notifications');
    const search = document.querySelector('#notification-search');
    const rows = document.querySelector('#notification-rows');
    const listStatus = document.querySelector('#notification-list-status');
    const heading = document.querySelector('#notification-heading');
    const form = document.querySelector('#notification-form');
    const fields = form.querySelector('fieldset');
    const formStatus = document.querySelector('#notification-form-status');
    const submit = form.querySelector('[type=submit]');
    const reminders = document.querySelector('#notification-reminders');
    const reminderTemplate = document.querySelector('#notification-reminder-template');
    const addReminderButton = document.querySelector('#notification-add-reminder');
    const recipientNames = JSON.parse(document.querySelector('#notification-recipients').textContent);
    let rules = [];
    let editId;
    let requestId = 0;

    function detailUrl(id) {
        return list.dataset.detailUrl.replace(/0\/$/, `${id}/`);
    }

    async function request(url, body) {
        const response = await fetch(url, { method: body ? 'POST' : 'GET', body, headers: { Accept: 'application/json' } });
        if (response.redirected) throw new Error('Your session has ended. Sign in again to continue.');
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.error || 'Could not complete the request. Please try again.');
        return data;
    }

    function action(label, handler) {
        const button = document.createElement('button');
        button.className = 'ai-suggest-btn regen';
        button.type = 'button';
        button.textContent = label;
        button.addEventListener('click', handler);
        return button;
    }

    function render() {
        const term = search.value.trim().toLowerCase();
        const filtered = rules.filter(rule => rule.title.toLowerCase().includes(term));
        rows.replaceChildren();
        for (const rule of filtered) {
            const tr = rows.insertRow();
            const frequency = rule.reminders.map(offset => `T${Number(offset) > 0 ? '+' : ''}${Number(offset) || ''}`);
            if (rule.daily_reminder) frequency.push('Daily until complete');
            const values = [
                rule.title, rule.recipients.map(id => recipientNames[id] || `Role #${id}`).join(', ') || '—',
                rule.email ? 'On' : 'Off', rule.app ? 'On' : 'Off', rule.done_mail ? 'On' : 'Off',
                frequency.join(', ') || 'Target only',
            ];
            values.forEach(value => { tr.insertCell().textContent = value; });
            tr.insertCell().append(action('View', () => openEditor(rule.id, true)), action('Edit', () => openEditor(rule.id)));
        }
        if (!filtered.length) {
            const cell = rows.insertRow().insertCell();
            cell.colSpan = 7;
            cell.textContent = 'No notifications found.';
        }
    }

    async function openList(message = '') {
        const current = ++requestId;
        switchView('notificationlist', nav);
        listStatus.textContent = 'Loading notifications…';
        try {
            const data = await request(list.dataset.url);
            if (current !== requestId) return;
            rules = data.rules;
            render();
            listStatus.textContent = message;
        } catch (error) {
            if (current === requestId) listStatus.textContent = error.message;
        }
    }

    function addReminder(value = '') {
        const row = reminderTemplate.content.firstElementChild.cloneNode(true);
        row.querySelector('input').value = value;
        row.querySelector('button').addEventListener('click', () => {
            row.remove();
            addReminderButton.disabled = false;
        });
        reminders.append(row);
        addReminderButton.disabled = reminders.children.length >= 20;
    }

    async function openEditor(id, readonly = false) {
        const current = ++requestId;
        editId = id;
        switchView('notificationeditor', nav);
        form.reset();
        reminders.replaceChildren();
        heading.textContent = readonly ? 'View Notification' : id ? 'Edit Notification' : 'Create Notification';
        submit.hidden = readonly;
        fields.disabled = Boolean(id);
        formStatus.textContent = id ? 'Loading notification…' : '';
        if (!id) {
            addReminder();
            form.elements.title.focus();
            return;
        }

        try {
            const rule = await request(detailUrl(id));
            if (current !== requestId) return;
            form.elements.title.value = rule.title;
            form.elements.message.value = rule.message;
            ['email', 'app', 'done_mail', 'daily_reminder'].forEach(key => { form.elements[key].checked = rule[key]; });
            form.querySelectorAll('[name=recipients]').forEach(input => { input.checked = rule.recipients.includes(input.value); });
            (rule.reminders.length ? rule.reminders : ['']).forEach(addReminder);
            fields.disabled = readonly;
            formStatus.textContent = '';
        } catch (error) {
            if (current === requestId) formStatus.textContent = error.message;
        }
    }

    nav.addEventListener('click', () => openList());
    document.querySelector('#notification-create').addEventListener('click', () => openEditor());
    document.querySelector('#notification-back').addEventListener('click', () => openList());
    addReminderButton.addEventListener('click', () => addReminder());
    search.addEventListener('input', render);
    form.addEventListener('submit', async event => {
        event.preventDefault();
        if (fields.disabled) return;
        const current = ++requestId;
        const data = new FormData(form);
        fields.disabled = true;
        formStatus.textContent = 'Saving notification…';
        try {
            const result = await request(editId ? detailUrl(editId) : list.dataset.url, data);
            if (current === requestId) openList(result.message);
        } catch (error) {
            if (current !== requestId) return;
            formStatus.textContent = error.message;
            fields.disabled = false;
        }
    });
})();
