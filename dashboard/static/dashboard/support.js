document.addEventListener('submit', event => {
    const form = event.target;
    if (!form.matches('[data-support-message-form]')) return;
    if (form.dataset.submitting) {
        event.preventDefault();
        return;
    }
    form.dataset.submitting = 'true';
    const status = form.querySelector('[data-support-submit-status]');
    if (status) status.textContent = 'Sending your message…';
});

window.addEventListener('pageshow', () => {
    document.querySelectorAll('[data-support-message-form]').forEach(form => {
        delete form.dataset.submitting;
        const status = form.querySelector('[data-support-submit-status]');
        if (status) status.textContent = '';
    });
});

const supportMessages = document.getElementById('support-messages');
if (supportMessages) supportMessages.scrollTop = supportMessages.scrollHeight;

async function refreshSupport() {
    try {
        if (document.hidden) return;
        const response = await fetch(location.href, { cache: 'no-store' });
        if (response.redirected || !response.ok) return;
        const page = new DOMParser().parseFromString(await response.text(), 'text/html');

        for (const id of ['support-queue', 'support-status', 'support-messages']) {
            const current = document.getElementById(id);
            const updated = page.getElementById(id);
            if (!current || !updated || current.innerHTML === updated.innerHTML) continue;
            if (id === 'support-queue' && current.contains(document.activeElement)) continue;
            const followMessages = id === 'support-messages' &&
                current.scrollHeight - current.scrollTop - current.clientHeight < 32;
            current.replaceChildren(...updated.childNodes);
            if (followMessages) current.scrollTop = current.scrollHeight;
        }

        if (page.getElementById('support-status')?.textContent.trim() === 'Resolved') {
            document.querySelectorAll('#support-thread-actions button').forEach(button => {
                button.disabled = true;
            });
        }
    } catch {
        // The next refresh retries transient network failures.
    } finally {
        setTimeout(refreshSupport, 5000);
    }
}

setTimeout(refreshSupport, 5000);
