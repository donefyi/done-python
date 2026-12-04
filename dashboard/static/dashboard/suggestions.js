(() => {
    const nav = document.querySelector('#nav-suggestions');
    const filters = document.querySelector('#suggestions-filters');
    const results = document.querySelector('#suggestions-results');
    const status = document.querySelector('#suggestions-status');
    let query = new URLSearchParams(new FormData(filters));
    let latestRequest = 0;
    let saving = false;

    async function load(message = '') {
        const version = ++latestRequest;
        status.textContent = 'Loading suggestions…';
        results.replaceChildren();
        try {
            const url = new URL(filters.action);
            url.search = query.toString();
            const response = await fetch(url, { headers: { 'X-Dashboard-Fragment': 'suggestions' } });
            if (!response.ok || response.redirected) throw new Error('Could not load suggestions.');
            const html = await response.text();
            if (version !== latestRequest) return;
            results.innerHTML = html;
            status.textContent = message;
        } catch (error) {
            if (version === latestRequest) status.textContent = error.message;
        }
    }

    function search() {
        query = new URLSearchParams(new FormData(filters));
        load();
    }

    nav?.addEventListener('click', event => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || typeof switchView !== 'function') return;
        event.preventDefault();
        switchView('suggestions', nav);
        search();
    });
    filters.addEventListener('submit', event => {
        event.preventDefault();
        search();
    });
    filters.elements.status.addEventListener('change', search);
    results.addEventListener('click', event => {
        const button = event.target.closest('[data-suggestions-page]');
        if (!button) return;
        query.set('page', button.dataset.suggestionsPage);
        load();
    });
    results.addEventListener('submit', async event => {
        event.preventDefault();
        const button = event.submitter;
        if (!button || saving) return;
        saving = true;
        button.disabled = true;
        status.textContent = 'Updating status…';
        try {
            const body = new FormData(event.target);
            body.set('status', button.value);
            const response = await fetch(event.target.action, { method: 'POST', body });
            if (!response.ok || response.redirected) throw new Error('Could not update the suggestion. Please try again.');
            await load(button.value === '3' ? 'Suggestion accepted.' : 'Suggestion rejected.');
        } catch (error) {
            status.textContent = error.message;
            button.disabled = false;
        } finally {
            saving = false;
        }
    });
})();
