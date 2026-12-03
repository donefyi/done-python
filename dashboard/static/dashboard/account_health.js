(() => {
    const preview = document.querySelector('#account-health-preview');
    const full = document.querySelector('#view-accounthealth');
    if (!preview || !full) return;

    const field = (root, name) => root.querySelector(`[data-health-${name}]`);
    const labels = { high: 'High risk', risk: 'At risk', watch: 'Watch', low: 'Low risk' };
    const number = new Intl.NumberFormat();
    const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 });
    const date = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeZone: 'UTC' });
    const summaryUrl = preview.dataset.healthUrl;
    let data;
    let loading = false;
    let candidates = false;
    let locationRequest;
    let selectedAccount;

    function element(tag, content, className) {
        const node = document.createElement(tag);
        if (content !== undefined) node.textContent = content;
        if (className) node.className = className;
        return node;
    }

    async function getJson(url, signal) {
        const response = await fetch(url, { headers: { Accept: 'application/json' }, signal });
        if (!response.ok || !response.headers.get('content-type')?.includes('application/json')) {
            throw new Error('Account Health could not be loaded.');
        }
        return response.json();
    }

    function renderSummary(root) {
        const metrics = [
            ...Object.entries(labels).map(([key, label]) => [number.format(data.summary[key]), label, key]),
            [money.format(data.summary.at_risk_value), 'Est. annual license value at risk'],
            [number.format(data.summary.never_logged_in), 'Users never logged in'],
        ];
        field(root, 'summary').replaceChildren(...metrics.map(([value, label, risk]) => {
            const item = element('div', undefined, root === full ? 'card ah-metric' : 'ah-metric');
            const caption = element('span', label);
            if (risk) caption.prepend(element('i', undefined, `ah-dot ah-risk-${risk}`));
            item.append(element('strong', value), caption);
            return item;
        }));
    }

    function renderChart(root, records, locations = false) {
        const size = row => Number(locations ? row.users : row.annual_value) || 0;
        const maxSize = Math.max(1, ...records.map(size));
        const bubbles = records.slice().sort((a, b) => size(b) - size(a)).map(row => {
            const bubble = element(locations ? 'span' : 'button', undefined, `ah-bubble ah-risk-${row.risk}`);
            const diameter = 12 + 54 * Math.sqrt(Math.max(0, size(row)) / maxSize);
            bubble.style.left = `${row.adoption}%`;
            bubble.style.bottom = `${row.admin_activity}%`;
            bubble.style.width = bubble.style.height = `${diameter}px`;
            const description = `${row.name}, ${labels[row.risk]}, ${row.adoption}% adoption, ${row.admin_activity} admin activity`;
            bubble.title = description;
            bubble.setAttribute('aria-label', description);
            bubble.classList.toggle('ah-left-label', row.adoption > 65);
            bubble.append(element('span', row.name, 'ah-bubble-name'));
            if (!locations) {
                bubble.type = 'button';
                bubble.addEventListener('click', () => {
                    if (root === preview) openFull(false);
                    openAccount(row);
                });
            }
            return bubble;
        });
        field(root, 'bubbles').replaceChildren(...bubbles);
        field(root, 'chart').hidden = !records.length;
    }

    function renderRows(container, records, locations = false) {
        container.replaceChildren(...records.map(row => {
            const tr = element('tr');
            const name = element('th');
            name.scope = 'row';
            if (locations) {
                name.textContent = row.name;
            } else {
                const button = element('button', row.name, 'ah-account-link');
                button.type = 'button';
                button.addEventListener('click', () => openAccount(row));
                name.append(button);
            }
            const risk = element('td');
            risk.append(element('span', labels[row.risk], `ah-risk-pill ah-risk-${row.risk}`));
            tr.append(name, risk);
            const values = [row.score, `${row.adoption}%`, number.format(row.users),
                number.format(row.never_logged_in), `${row.admins_active} of ${row.admins}`];
            if (!locations) {
                values.push(
                    row.last_admin_days === null ? 'Never' : row.last_admin_days === 0 ? 'Today' : `${row.last_admin_days}d ago`,
                    money.format(row.annual_value), row.renewal ? date.format(new Date(row.renewal)) : '—',
                );
            }
            tr.append(...values.map(value => element('td', value)));
            return tr;
        }));
    }

    function showAccounts() {
        locationRequest?.abort();
        selectedAccount = undefined;
        field(full, 'location-actions').hidden = true;
        field(full, 'location-detail').hidden = true;
        field(full, 'location-status').textContent = '';
        field(full, 'candidates').setAttribute('aria-pressed', String(candidates));
        field(full, 'table-title').textContent = candidates ? 'High-risk and at-risk accounts' : 'Every account, highest risk first';
        if (!data) return;
        const accounts = candidates ? data.accounts.filter(row => ['high', 'risk'].includes(row.risk)) : data.accounts;
        renderChart(full, accounts);
        renderRows(field(full, 'rows'), accounts);
        field(full, 'status').textContent = accounts.length
            ? `As of ${date.format(new Date(data.as_of))}`
            : (candidates ? 'No high-risk or at-risk accounts.' : 'No accounts with eligible users.');
    }

    async function openAccount(row) {
        selectedAccount = row.id;
        locationRequest?.abort();
        const request = new AbortController();
        locationRequest = request;
        const status = field(full, 'location-status');
        field(full, 'location-actions').hidden = false;
        field(full, 'location-title').textContent = row.name;
        field(full, 'location-detail').hidden = true;
        field(full, 'chart').hidden = true;
        status.textContent = 'Loading locations…';
        field(full, 'location-actions').scrollIntoView({ block: 'nearest' });
        field(full, 'all').focus({ preventScroll: true });
        try {
            const url = field(full, 'location-actions').dataset.locationsUrl.replace('/0/', `/${row.id}/`);
            const result = await getJson(url, request.signal);
            if (request.signal.aborted) return;
            renderChart(full, result.locations, true);
            renderRows(field(full, 'location-rows'), result.locations, true);
            field(full, 'location-detail').hidden = !result.locations.length;
            status.textContent = result.locations.length ? '' : 'No active locations found.';
        } catch {
            if (!request.signal.aborted) status.textContent = 'Locations could not be loaded. Select the account to retry.';
        }
    }

    async function load() {
        if (loading) return;
        loading = true;
        field(full, 'refresh').disabled = true;
        [preview, full].forEach(root => { field(root, 'status').textContent = 'Loading Account Health…'; });
        try {
            data = await getJson(summaryUrl);
            const accountId = selectedAccount;
            renderSummary(preview);
            renderSummary(full);
            renderChart(preview, data.accounts);
            field(preview, 'status').textContent = data.accounts.length
                ? `As of ${date.format(new Date(data.as_of))}`
                : 'No accounts with eligible users.';
            showAccounts();
            const previous = data.accounts.find(row => row.id === accountId);
            if (previous) openAccount(previous);
        } catch {
            [preview, full].forEach(root => {
                field(root, 'status').textContent = 'Account Health could not be loaded. Open Full view to refresh.';
            });
            field(full, 'status').textContent = 'Account Health could not be loaded. Select Refresh to try again.';
        } finally {
            loading = false;
            field(full, 'refresh').disabled = false;
        }
    }

    function openFull(showCandidates) {
        switchView('accounthealth');
        candidates = showCandidates;
        showAccounts();
        if (!data) load();
    }

    [preview, full].forEach(root => { field(root, 'chart').hidden = true; });
    preview.querySelector('[data-open-account-health]').addEventListener('click', () => openFull(false));
    preview.querySelector('[data-open-adoption]').addEventListener('click', () => openFull(true));
    field(full, 'back').addEventListener('click', () => switchView('dashboard', document.getElementById('nav-live-now')));
    field(full, 'refresh').addEventListener('click', load);
    field(full, 'all').addEventListener('click', showAccounts);
    field(full, 'candidates').addEventListener('click', () => {
        candidates = !candidates;
        showAccounts();
    });

    const observer = new IntersectionObserver(entries => {
        if (entries.some(entry => entry.isIntersecting)) {
            observer.disconnect();
            if (!data) load();
        }
    });
    observer.observe(preview);
})();
