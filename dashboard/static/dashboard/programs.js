(() => {
    const view = document.querySelector('#view-programs');
    if (!view) return;
    const nav = document.querySelector('#nav-programs');
    const search = document.querySelector('#advanced-program-search');
    const listStatus = document.querySelector('#advanced-program-list-status');
    const rows = document.querySelector('#advanced-program-rows');
    const copy = document.querySelector('#advanced-program-copy');
    const previous = document.querySelector('#advanced-program-prev');
    const next = document.querySelector('#advanced-program-next');
    let listRequest = 0;
    let page = 1;
    let query = '';

    async function request(url, body) {
        const response = await fetch(url, { method: body ? 'POST' : 'GET', body, headers: { Accept: 'application/json' } });
        if (response.redirected) throw new Error('Sign in again to continue.');
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.error || 'Could not complete the request. Please try again.');
        return data;
    }

    async function updateStatus(program, button) {
        button.disabled = true;
        const body = new FormData();
        body.set('csrfmiddlewaretoken', copy.elements.csrfmiddlewaretoken.value);
        body.set('active', program.active ? '0' : '1');
        try {
            await request(view.dataset.statusUrl.replace(/0\/$/, `${program.id}/`), body);
            await loadList(page, program.active ? 'Program deactivated.' : 'Program activated.');
        } catch (error) {
            listStatus.textContent = error.message;
            button.disabled = false;
        }
    }

    async function loadList(target = 1, message = '') {
        const current = ++listRequest;
        const url = new URL(view.dataset.listUrl, location.origin);
        url.search = new URLSearchParams({ q: query, page: target });
        listStatus.textContent = 'Loading programs…';
        previous.disabled = next.disabled = true;
        rows.replaceChildren();
        try {
            const data = await request(url);
            if (current !== listRequest) return;
            page = data.page;
            previous.disabled = page <= 1;
            next.disabled = page >= data.pages;
            for (const program of data.programs) {
                const row = rows.insertRow();
                [program.title, program.location, program.brand, program.account, program.active ? 'Active' : 'Inactive'].forEach(value => {
                    row.insertCell().textContent = value || '—';
                });
                if (copy) {
                    const button = document.createElement('button');
                    button.type = 'button';
                    button.className = 'ai-suggest-btn regen';
                    button.textContent = program.active ? 'Deactivate' : 'Activate';
                    button.setAttribute('aria-label', `${button.textContent} ${program.title}`);
                    button.addEventListener('click', () => updateStatus(program, button));
                    row.insertCell().append(button);
                }
            }
            const count = data.total ? `${data.total} programs · Page ${page} of ${data.pages}` : 'No programs found.';
            listStatus.textContent = message ? `${message} ${count}` : count;
        } catch (error) {
            if (current === listRequest) listStatus.textContent = error.message;
        }
    }

    search.addEventListener('submit', event => {
        event.preventDefault();
        query = search.elements.q.value.trim();
        loadList();
    });
    previous.addEventListener('click', () => loadList(page - 1));
    next.addEventListener('click', () => loadList(page + 1));
    nav.addEventListener('click', () => {
        switchView('programs', nav);
        loadList(page);
    });

    if (!copy) return;
    const fields = copy.querySelector('fieldset');
    const formStatus = document.querySelector('#advanced-program-copy-status');
    const { account, brand, country, location: destination, program } = copy.elements;
    let options;
    let loadingOptions = false;

    function fill(select, placeholder, choices) {
        select.replaceChildren(new Option(placeholder, ''), ...choices.map(row => new Option(row.name || row.title, row.id)));
        select.disabled = !choices.length;
    }

    function updateLocations() {
        const ids = new Set(options.links
            .filter(link => String(link.brand_id) === brand.value && String(link.country_id) === country.value)
            .map(link => link.location_id));
        fill(destination, 'Select location', options.locations.filter(row => ids.has(row.id)));
    }

    function updateCountries() {
        const ids = new Set(options.links.filter(link => String(link.brand_id) === brand.value).map(link => link.country_id));
        fill(country, 'Select country', options.countries.filter(row => ids.has(row.id) && String(row.brand_id) === brand.value));
        updateLocations();
    }

    function updateBrands() {
        fill(brand, 'Select brand', options.brands.filter(row => String(row.account_id) === account.value));
        updateCountries();
    }

    nav.addEventListener('click', async () => {
        if (options || loadingOptions) return;
        loadingOptions = true;
        formStatus.textContent = 'Loading destination options…';
        try {
            options = await request(view.dataset.optionsUrl);
            fill(account, 'Select account', options.accounts);
            fill(program, 'Select source program', options.sources);
            updateBrands();
            fields.disabled = false;
            formStatus.textContent = '';
        } catch (error) {
            options = undefined;
            formStatus.textContent = error.message;
        } finally {
            loadingOptions = false;
        }
    });
    account.addEventListener('change', updateBrands);
    brand.addEventListener('change', updateCountries);
    country.addEventListener('change', updateLocations);
    copy.addEventListener('submit', async event => {
        event.preventDefault();
        if (fields.disabled) return;
        const body = new FormData(copy);
        fields.disabled = true;
        formStatus.textContent = 'Copying program…';
        try {
            const result = await request(copy.action, body);
            formStatus.textContent = `${result.message} Sessions copied: ${result.sessions}.`;
            search.reset();
            query = '';
            loadList();
        } catch (error) {
            formStatus.textContent = error.message;
        } finally {
            fields.disabled = false;
        }
    });
})();
