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
            const queue = fragment.content.querySelector('.uq-queue');
            if (!queue) {
                throw new Error('Inbox response missing');
            }

            if (refresh && (requestRevision !== revision || busy)) return;
            const dashboardCount = document.getElementById('dashboard-live-help-count');
            if (dashboardCount && queue.dataset.unresolvedCount !== undefined) {
                dashboardCount.textContent = queue.dataset.unresolvedCount;
            }

            if (refresh) {
                for (const id of ['live-help-stats', 'live-help-ai-count', 'live-help-queue', 'live-help-status', 'live-help-messages']) {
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

    async function generateSuggestion(button) {
        const card = button.closest('[data-live-help-suggestion]');
        const form = button.closest('form');
        const text = card.querySelector('[data-suggestion-text]');
        const status = card.querySelector('[data-suggestion-status]');
        const use = card.querySelector('[data-use-suggestion]');
        const endpoint = new URL(form.getAttribute('action'), document.baseURI);
        const body = new URLSearchParams({
            action: 'suggest',
            previous: text.textContent,
            csrfmiddlewaretoken: new FormData(form).get('csrfmiddlewaretoken'),
        });

        button.disabled = true;
        status.textContent = 'Generating draft...';
        try {
            const response = await fetch(endpoint, {
                method: 'POST',
                body,
                headers: { 'X-Live-Help': 'dashboard' },
            });
            if (response.redirected || response.status === 403) {
                throw new Error('Live Help access expired or was denied. Reload the dashboard and try again.');
            }
            const result = await response.json();
            if (!response.ok || !result.draft) {
                throw new Error(result.error || 'Could not generate a draft. Please try again.');
            }
            text.textContent = result.draft;
            text.hidden = false;
            use.hidden = false;
            button.textContent = '↻ Regenerate';
            status.textContent = '';
        } catch (error) {
            status.textContent = error instanceof SyntaxError
                ? 'Could not generate a draft. Please try again.'
                : error.message;
        } finally {
            if (!form.querySelector('button[value="reply"]').disabled) button.disabled = false;
        }
    }

    inbox.addEventListener('click', event => {
        const generate = event.target.closest('[data-generate-suggestion]');
        if (generate) {
            generateSuggestion(generate);
            return;
        }
        const use = event.target.closest('[data-use-suggestion]');
        if (use) {
            const form = use.closest('form');
            const reply = form.querySelector('textarea');
            reply.value = form.querySelector('[data-suggestion-text]').textContent;
            reply.focus();
            return;
        }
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
