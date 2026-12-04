(() => {
    const article = document.querySelector('#wiki-article');
    const category = document.querySelector('#wiki-category');
    if (!article || !category) return;

    const select = article.elements.category;
    const rows = document.querySelector('#wiki-category-rows');
    const sections = document.querySelector('#wiki-sections');
    const cancel = document.querySelector('#wiki-category-cancel');
    const add = document.querySelector('#wiki-add-section');
    const submitArticle = article.querySelector('[type=submit]');
    const progress = article.querySelector('[data-wiki-progress]');
    const articleStatus = article.querySelector('[data-wiki-status]');
    const categoryStatus = category.querySelector('[data-wiki-status]');
    const date = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' });
    let nextSection = 0;
    let categoryBusy = false;
    let articleBusy = false;
    let activeRecording = false;

    async function fetchWiki(url, body) {
        const response = await fetch(url, {
            method: body ? 'POST' : 'GET', body, headers: { Accept: 'application/json' },
        });
        if (response.redirected) throw new Error('Sign in again to continue.');
        const content = await response.json().catch(() => ({}));
        if (!response.ok) {
            throw new Error(content.error || (response.status === 413 ? 'The attachments exceed the server upload limit.' : 'Could not complete the request. Please try again.'));
        }
        return content;
    }

    function uploadArticle(body) {
        return new Promise((resolve, reject) => {
            const xhr = new XMLHttpRequest();
            xhr.open('POST', article.action);
            xhr.setRequestHeader('Accept', 'application/json');
            xhr.responseType = 'json';
            xhr.upload.addEventListener('progress', event => {
                if (!event.lengthComputable || !event.total) return;
                const percent = Math.min(99, Math.floor(event.loaded * 100 / event.total));
                progress.value = percent;
                articleStatus.textContent = `Uploading attachments… ${percent}%`;
            });
            xhr.upload.addEventListener('load', () => {
                progress.removeAttribute('value');
                articleStatus.textContent = 'Upload received. Saving attachments to DigitalOcean Spaces…';
            });
            xhr.addEventListener('load', () => {
                if (xhr.status === 201 && xhr.response?.id) {
                    resolve(xhr.response);
                } else if (xhr.status === 413) {
                    reject(new Error('The attachments exceed the server upload limit.'));
                } else {
                    reject(new Error(xhr.response?.error || 'Could not save the article. Check your session and try again.'));
                }
            });
            xhr.addEventListener('error', () => reject(new Error('The connection was interrupted. Please try again.')));
            xhr.addEventListener('abort', () => reject(new Error('The upload was interrupted. Please try again.')));
            xhr.send(body);
        });
    }

    function action(label, handler, disabled = false) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'ai-suggest-btn regen';
        button.textContent = label;
        button.disabled = disabled;
        button.addEventListener('click', handler);
        return button;
    }

    function renderCategories(items) {
        const selection = select.value;
        select.replaceChildren(new Option('Select a category', ''), ...items.map(item => new Option(item.title, item.id)));
        if (items.some(item => String(item.id) === selection)) select.value = selection;
        submitArticle.disabled = !items.length || activeRecording || articleBusy;
        if (!items.length) articleStatus.textContent = 'Create a category before saving an article.';
        rows.replaceChildren();
        if (!items.length) {
            const cell = rows.insertRow().insertCell();
            cell.colSpan = 3;
            cell.textContent = 'No categories yet.';
        }
        items.forEach((item, index) => {
            const row = rows.insertRow();
            row.insertCell().textContent = item.title;
            row.insertCell().textContent = date.format(new Date(item.created_at));
            const actions = row.insertCell();
            actions.className = 'wiki-actions-cell';
            actions.append(
                action('Edit', () => {
                    category.elements.id.value = item.id;
                    category.elements.title.value = item.title;
                    document.querySelector('#wiki-category-heading').textContent = 'Edit category';
                    cancel.hidden = false;
                    category.elements.title.focus();
                }),
                action('Move up', () => changeCategory('up', item.id), index === 0),
                action('Move down', () => changeCategory('down', item.id), index === items.length - 1),
                action('Delete', () => {
                    if (window.confirm(`Delete the category "${item.title}"?`)) changeCategory('delete', item.id);
                }),
            );
        });
    }

    function resetCategory() {
        category.reset();
        cancel.hidden = true;
        document.querySelector('#wiki-category-heading').textContent = 'Create category';
    }

    async function changeCategory(operation, id) {
        if (categoryBusy) return;
        categoryBusy = true;
        categoryStatus.textContent = operation ? 'Saving…' : 'Loading categories…';
        try {
            const body = operation ? new FormData(category) : undefined;
            if (body) {
                body.set('operation', operation);
                body.set('id', id);
            }
            const result = await fetchWiki(category.action, body);
            renderCategories(result.categories);
            if (operation === 'create' || operation === 'edit' || (operation === 'delete' && category.elements.id.value === String(id))) resetCategory();
            categoryStatus.textContent = operation ? 'Categories updated.' : '';
            if (result.categories.length && articleStatus.textContent === 'Create a category before saving an article.') articleStatus.textContent = '';
        } catch (error) {
            categoryStatus.textContent = error.message;
            if (select.options.length < 2) articleStatus.textContent = error.message;
        } finally {
            categoryBusy = false;
        }
    }

    function addSection() {
        const fieldset = document.querySelector('#wiki-section-template').content.firstElementChild.cloneNode(true);
        const index = ++nextSection;
        fieldset.querySelector('[data-section-id]').value = index;
        fieldset.querySelectorAll('[data-section-field]').forEach(field => {
            field.name = `section-${index}-${field.dataset.sectionField}`;
        });
        const audio = fieldset.querySelector('[data-section-field=audio]');
        const record = fieldset.querySelector('[data-record]');
        const pause = fieldset.querySelector('[data-pause]');
        const stop = fieldset.querySelector('[data-stop]');
        const remove = fieldset.querySelector('[data-remove]');
        const status = fieldset.querySelector('[data-record-status]');
        let recorder;

        function finish() {
            activeRecording = false;
            record.disabled = remove.disabled = false;
            pause.disabled = stop.disabled = true;
            pause.textContent = 'Pause';
            submitArticle.disabled = select.options.length < 2 || articleBusy;
        }

        record.addEventListener('click', async () => {
            if (activeRecording) return;
            let stream;
            activeRecording = true;
            record.disabled = remove.disabled = submitArticle.disabled = true;
            try {
                stream = await navigator.mediaDevices.getUserMedia({ audio: true });
                recorder = new MediaRecorder(stream);
                const chunks = [];
                recorder.addEventListener('dataavailable', event => chunks.push(event.data));
                recorder.addEventListener('stop', () => {
                    stream.getTracks().forEach(track => track.stop());
                    const type = recorder.mimeType;
                    const extension = type.includes('ogg') ? 'ogg' : type.includes('mp4') ? 'm4a' : 'webm';
                    const file = new File(chunks, `recording.${extension}`, { type });
                    if (file.size && file.size <= 25 * 1024 * 1024) {
                        const transfer = new DataTransfer();
                        transfer.items.add(file);
                        audio.files = transfer.files;
                        status.textContent = 'Recording attached.';
                    } else {
                        status.textContent = 'Record audio up to 25 MB.';
                    }
                    finish();
                });
                recorder.start();
                pause.disabled = stop.disabled = false;
                status.textContent = 'Recording…';
            } catch {
                stream?.getTracks().forEach(track => track.stop());
                status.textContent = 'Microphone unavailable. You can upload an audio file.';
                finish();
            }
        });
        pause.addEventListener('click', () => {
            if (recorder.state === 'paused') {
                recorder.resume();
                pause.textContent = 'Pause';
                status.textContent = 'Recording…';
            } else {
                recorder.pause();
                pause.textContent = 'Resume';
                status.textContent = 'Recording paused.';
            }
        });
        stop.addEventListener('click', () => recorder.stop());
        remove.addEventListener('click', () => {
            fieldset.remove();
            add.disabled = false;
        });
        sections.append(fieldset);
        add.disabled = sections.children.length >= 20;
    }

    const listFilters = document.querySelector('#wiki-list-filters');
    const listRows = document.querySelector('#wiki-list-rows');
    const listStatus = document.querySelector('#wiki-list-status');
    const prevPage = document.querySelector('#wiki-list-prev');
    const nextPage = document.querySelector('#wiki-list-next');
    let listRequest = 0;
    let listPage = 1;
    let listQuery;

    async function loadArticles(page = 1, readFilters = true) {
        const requestId = ++listRequest;
        if (readFilters) listQuery = new URLSearchParams(new FormData(listFilters));
        listQuery.set('page', page);
        listRows.replaceChildren();
        listStatus.textContent = 'Loading articles…';
        prevPage.disabled = nextPage.disabled = true;
        try {
            const url = new URL(listFilters.action);
            url.search = listQuery.toString();
            const result = await fetchWiki(url);
            if (requestId !== listRequest) return;
            const labels = new Map(result.categories.map(item => [item.id, item.title]));
            const filter = listFilters.elements.category;
            const currentFilter = filter.value;
            const options = result.categories.map(item => new Option(item.title, item.id));
            if (currentFilter && !labels.has(Number(currentFilter))) options.push(new Option('Deleted category', currentFilter));
            filter.replaceChildren(new Option('All categories', ''), ...options);
            filter.value = currentFilter;
            for (const entry of result.articles) {
                const row = listRows.insertRow();
                const approval = { PENDING: 'Pending', ACCEPTED: 'Accepted', REJECTED: 'Rejected' };
                const values = [
                    entry.title, labels.get(entry.type) || 'Uncategorized', entry.created_by || '—',
                    approval[entry.approval] || '—', entry.active === 1 ? 'Active' : 'Inactive',
                    entry.created_at ? date.format(new Date(entry.created_at)) : '—',
                ];
                values.forEach(value => { row.insertCell().textContent = value; });
            }
            listPage = result.page;
            prevPage.disabled = result.page <= 1;
            nextPage.disabled = result.page >= result.pages;
            listStatus.textContent = result.total
                ? `${result.total} ${result.total === 1 ? 'article' : 'articles'} · Page ${result.page} of ${result.pages}`
                : 'No articles found.';
        } catch (error) {
            if (requestId === listRequest) listStatus.textContent = error.message;
        }
    }

    document.querySelector('#nav-wiki-list')?.addEventListener('click', () => loadArticles());
    document.querySelector('#wiki-list-create')?.addEventListener('click', () => document.querySelector('#nav-wiki-create').click());
    document.querySelector('#wiki-list-clear').addEventListener('click', () => {
        listFilters.reset();
        loadArticles();
    });
    listFilters.addEventListener('submit', event => {
        event.preventDefault();
        loadArticles();
    });
    prevPage.addEventListener('click', () => loadArticles(listPage - 1, false));
    nextPage.addEventListener('click', () => loadArticles(listPage + 1, false));

    category.addEventListener('submit', event => {
        event.preventDefault();
        const id = category.elements.id.value;
        changeCategory(id ? 'edit' : 'create', id);
    });
    cancel.addEventListener('click', resetCategory);
    ['nav-wiki-create', 'nav-wiki-categories'].forEach(id => {
        document.getElementById(id)?.addEventListener('click', () => changeCategory());
    });
    article.addEventListener('submit', async event => {
        event.preventDefault();
        if (submitArticle.disabled || articleBusy) return;
        articleBusy = true;
        submitArticle.disabled = true;
        const body = new FormData(article);
        const hasAttachments = [...body.values()].some(value => value instanceof File && value.size > 0);
        progress.hidden = !hasAttachments;
        progress.removeAttribute('value');
        articleStatus.textContent = hasAttachments ? 'Uploading attachments…' : 'Saving article…';
        try {
            const result = hasAttachments ? await uploadArticle(body) : await fetchWiki(article.action, body);
            article.reset();
            sections.replaceChildren();
            nextSection = 0;
            addSection();
            articleStatus.textContent = result.message;
        } catch (error) {
            articleStatus.textContent = error.message;
        } finally {
            progress.hidden = true;
            articleBusy = false;
            submitArticle.disabled = select.options.length < 2 || activeRecording;
        }
    });
    add.addEventListener('click', addSection);
    submitArticle.disabled = true;
    addSection();
})();
