(() => {
    const inbox = document.getElementById('view-livehelp');
    let currentUrl = inbox.dataset.inboxUrl;
    let loaded = false;
    let busy = false;
    let revision = 0;

    async function load(url, body, refresh = false) {
        if (busy) return;
        const requestRevision = revision;
        if (!refresh) {
            busy = true;
            revision++;
        }
        try {
            const response = await fetch(url, {
                method: body ? 'POST' : 'GET',
                body,
                headers: { 'X-Live-Help': 'dashboard' },
            });
            if (response.status === 403 || response.redirected) {
                throw new Error('Live Help access expired or was denied. Reload the dashboard and try again.');
            }
            if (!response.ok) {
                throw new Error(`Live Help request failed (HTTP ${response.status}).`);
            }

            const fragment = document.createElement('template');
            fragment.innerHTML = await response.text();
            if (!fragment.content.querySelector('.uq-queue')) {
                throw new Error('Inbox response missing');
            }

            if (refresh) {
                if (requestRevision !== revision || busy) return;
                for (const id of ['live-help-stats', 'live-help-queue', 'live-help-status', 'live-help-messages']) {
                    const existing = inbox.querySelector('#' + id);
                    const updated = fragment.content.querySelector('#' + id);
                    if (!existing || !updated || existing.innerHTML === updated.innerHTML) continue;
                    if (id === 'live-help-queue' && existing.contains(document.activeElement)) continue;
                    const nearBottom = existing.scrollHeight - existing.scrollTop - existing.clientHeight < 32;
                    existing.replaceChildren(...updated.childNodes);
                    if (nearBottom && id === 'live-help-messages') existing.scrollTop = existing.scrollHeight;
                }
                if (!fragment.content.querySelector('#live-help-reply')) {
                    inbox.querySelectorAll('#live-help-reply button').forEach(button => { button.disabled = true; });
                }
                return;
            }

            inbox.replaceChildren(fragment.content);
            currentUrl = response.url;
            loaded = true;
            const messages = inbox.querySelector('#live-help-messages');
            if (messages) messages.scrollTop = messages.scrollHeight;
        } catch (error) {
            if (!refresh) {
                const feedback = inbox.querySelector('[data-live-help-feedback]');
                if (feedback) feedback.textContent = error.message || 'Could not load Live Help. Please try again.';
            }
        } finally {
            if (!refresh) busy = false;
        }
    }

    inbox.addEventListener('click', event => {
        const retry = event.target.closest('[data-live-help-retry]');
        if (retry) {
            load(currentUrl);
            return;
        }
        const link = event.target.closest('a');
        if (!link) return;
        event.preventDefault();
        load(link.href);
    });

    inbox.addEventListener('submit', event => {
        event.preventDefault();
        const form = event.target;
        // Buttons named action shadow the browser's form.action property.
        const endpoint = new URL(form.getAttribute('action'), document.baseURI);
        const data = new FormData(form);
        if (form.method === 'get') {
            endpoint.search = new URLSearchParams(data).toString();
            load(endpoint.href);
        } else {
            data.set('action', event.submitter?.value || 'reply');
            load(endpoint.href, new URLSearchParams(data));
        }
    });

    let refreshing = false;
    function activate() {
        if (inbox.classList.contains('active') && !loaded && !busy) load(currentUrl);
    }
    new MutationObserver(activate).observe(inbox, { attributes: true, attributeFilter: ['class'] });
    activate();

    setInterval(async () => {
        if (!loaded || document.hidden || !inbox.classList.contains('active') || busy || refreshing) return;
        refreshing = true;
        try {
            await load(currentUrl, undefined, true);
        } finally {
            refreshing = false;
        }
    }, 5000);
})();
