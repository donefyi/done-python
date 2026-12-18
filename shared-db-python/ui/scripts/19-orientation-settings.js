(() => {
  const settings = document.getElementById('view-settings');
  if (!settings) return;

  settings.addEventListener('mousedown', event => {
    if (event.target.closest('[data-session-format]')) event.preventDefault();
  });

  settings.addEventListener('input', event => {
    if (!event.target.matches('[data-session-description]')) return;
    event.target.removeAttribute('aria-invalid');
    document.getElementById(event.target.getAttribute('aria-describedby')).hidden = true;
  });

  settings.addEventListener('paste', event => {
    if (!event.target.closest('[data-session-description]')) return;
    event.preventDefault();
    document.execCommand('insertText', false, event.clipboardData.getData('text/plain'));
  });

  settings.addEventListener('drop', event => {
    if (event.target.closest('[data-session-description]')) event.preventDefault();
  });

  function uploadMedia(url, body, progress) {
    return new Promise((resolve, reject) => {
      const request = new XMLHttpRequest();
      request.open('POST', url);
      request.upload.addEventListener('progress', event => {
        if (event.lengthComputable) progress(Math.min(100, Math.floor(event.loaded * 100 / event.total)));
      });
      request.upload.addEventListener('load', () => progress(100));
      request.addEventListener('load', () => resolve({
        ok: request.status >= 200 && request.status < 300,
        status: request.status,
        redirected: Boolean(request.responseURL && new URL(request.responseURL).pathname !== new URL(url, location.href).pathname),
        headers: { get: name => request.getResponseHeader(name) },
        json: async () => JSON.parse(request.responseText),
        text: async () => request.responseText,
      }));
      for (const event of ['error', 'abort', 'timeout']) {
        request.addEventListener(event, () => reject(new Error('The upload was interrupted. Try saving again.')));
      }
      request.send(body);
    });
  }

  async function checkResponse(response, fallback) {
    if (response.redirected) throw new Error('Your session expired. Sign in again to continue.');
    if (response.ok) return;
    const result = response.headers.get('Content-Type')?.includes('application/json') ? await response.json() : {};
    const message = response.status === 413 ? 'The server rejected the upload size. Try a smaller attachment.' : fallback;
    throw new Error(result.error || message + ' (HTTP ' + response.status + ')');
  }

  async function stageVideo(url, body, video, progress) {
    const requestData = action => {
      const data = new FormData();
      data.set('action', action);
      data.set('selection', body.get('selection'));
      data.set('csrfmiddlewaretoken', body.get('csrfmiddlewaretoken'));
      return data;
    };
    const start = requestData('video_start');
    start.set('size', video.size);
    const response = await fetch(url, { method: 'POST', body: start });
    await checkResponse(response, 'The video upload could not start.');
    const { token, chunk_size: size } = await response.json();
    try {
      for (let offset = 0; offset < video.size; offset += size) {
        const filePart = video.slice(offset, offset + size);
        const part = requestData('video_part');
        part.set('upload_token', token);
        part.set('part_index', offset / size);
        part.set('part', filePart, 'video-part');
        const result = await uploadMedia(url, part, percent => {
          const total = Math.floor((offset + filePart.size * percent / 100) * 100 / video.size);
          progress(Math.min(99, total));
        });
        await checkResponse(result, 'A video upload part could not be saved.');
      }
    } catch (error) {
      const cancel = requestData('video_cancel');
      cancel.set('upload_token', token);
      fetch(url, { method: 'POST', body: cancel }).catch(() => {});
      throw error;
    }
    body.delete('video');
    body.set('staged_video', token);
    progress(100);
    return fetch(url, { method: 'POST', body });
  }

  async function load(panel, url, body, focusTitle = false, upload = null) {
    if (panel.getAttribute('aria-busy') === 'true') return;
    const status = panel.querySelector('[data-orientation-status]');
    const buttons = [...panel.querySelectorAll('button:not([disabled])')];
    panel.setAttribute('aria-busy', 'true');
    buttons.forEach(button => { button.disabled = true; });
    status.hidden = false;
    const names = { 'set-view-onboardingbuilder': 'Onboarding Checklist', 'set-view-orientsessions': 'Orientation Sessions',
      'set-view-programsessions': 'Program Sessions', 'set-view-deptprograms': 'Departments & Programs',
      'set-view-advprograms': 'Advanced Programs', 'set-view-advsessions': 'Advanced Program Sessions',
      'set-view-accreditation': 'Accreditation', 'set-view-accredsessions': 'Accreditation Sessions',
      'set-view-hiwbuilder': 'How It Works Builder', 'set-view-productcentral': 'Products',
      'set-view-menubuilder': 'Menu Builder', 'set-view-menustorage': 'Storage Overview',
      'set-view-checklistsdepts': 'Checklists', 'set-view-checklistsreports': 'Checklist Reports',
      'set-view-bdaytemplates': 'Birthday Card Templates', 'set-view-bdayschedule': 'Send Schedule',
      'set-view-hr': 'Evaluation & HR',
      'set-view-certtemplates': 'Certificate Templates', 'set-view-certfields': 'Custom Fields',
      'set-view-activitylog': 'Activity Log', 'set-view-loginlog': 'Login Log', 'set-view-deleteditems': 'Deleted Items',
      'set-view-reports': 'Reports' };
    const area = names[panel.id] || 'Orientation Programs';
    status.textContent = body ? 'Saving…' : 'Loading…';
    try {
      const progress = percent => {
        upload.querySelector('progress').value = percent;
        const question = Boolean(upload.closest('[data-question-editor]'));
        const product = upload.hasAttribute('data-product-video-progress');
        upload.querySelector('[data-session-upload-status]').textContent = percent === 100
          ? (product ? 'Upload sent. Saving changes…' : question ? 'Upload sent. Saving question…' : 'Upload sent. Saving video…')
          : 'Uploading ' + (question ? 'attachment' : 'video') + '… ' + percent + '%';
      };
      const video = body?.get('video');
      const response = upload && video?.size > 4 * 1024 * 1024
        ? await stageVideo(url, body, video, progress)
        : upload ? await uploadMedia(url, body, progress)
        : await fetch(url, { method: body ? 'POST' : 'GET', body });
      await checkResponse(response, area + ' could not be loaded or saved.');
      const html = new DOMParser().parseFromString(await response.text(), 'text/html');
      const replacement = html.getElementById(panel.id);
      if (!replacement) throw new Error(area + ' could not be refreshed.');
      const active = panel.classList.contains('active');
      replacement.classList.toggle('active', active);
      panel.replaceWith(replacement);
      if (replacement.dataset.reportView) Settings.markReportTab(replacement.dataset.reportView);
      if (replacement.matches('#set-view-checklistsdepts')) window.updateAcademyChecklistBuilder?.(replacement);
      if (active) {
        const questionBuilder = replacement.querySelector('[data-question-editor]');
        const target = questionBuilder ? replacement : replacement.querySelector(focusTitle ? '.orientation-program-form' : '[data-orientation-editor]') || replacement;
        target.scrollIntoView({ block: 'nearest' });
        if (!questionBuilder) target.querySelector('[autofocus], input[name="title"], select')?.focus({ preventScroll: true });
        replacement.querySelector('[data-department-open-dialog]')?.showModal();
      }
    } catch (error) {
      status.textContent = error.message;
      if (upload) upload.querySelector('[data-session-upload-status]').textContent = 'Save failed. ' + error.message;
      const mergeStatus = panel.querySelector('[data-department-dialog][open] [data-department-merge-status], dialog[open] [data-department-job-status]');
      if (mergeStatus) {
        mergeStatus.hidden = false;
        mergeStatus.textContent = error.message;
      }
      const form = panel.querySelector('[data-orientation-editor]');
      if (form) {
        form.prepend(status);
      }
      if (panel.classList.contains('active')) status.scrollIntoView({ block: 'nearest' });
    } finally {
      panel.removeAttribute('aria-busy');
      buttons.forEach(button => { button.disabled = false; });
    }
  }

  settings.addEventListener('click', event => {
    const jump = event.target.closest('[data-product-jump]');
    if (jump) {
      document.getElementById(jump.dataset.productJump)?.scrollIntoView({block: 'start', behavior: 'smooth'});
      return;
    }
    const format = event.target.closest('[data-session-format]');
    if (format) {
      const editor = format.closest('.session-rich-editor').querySelector('[data-session-description]');
      const command = format.dataset.sessionFormat;
      if (command === 'attach') {
        const files = [...format.closest('form').querySelectorAll('input[name="pdf_link"], input[name="pdf_link1"], input[name="pdf_link2"]')];
        (files.find(input => !input.files.length) || files[0]).click();
      } else {
        editor.focus();
        document.execCommand(command);
      }
      return;
    }
    const addSignatory = event.target.closest('[data-certificate-add]');
    if (addSignatory) {
      const slot = addSignatory.form.querySelector('[data-certificate-slot][hidden]');
      if (slot) {
        slot.hidden = false;
        slot.querySelector('[data-certificate-slot-state]').value = '1';
        slot.querySelector('input[type="text"], input:not([type])').focus();
      }
      return;
    }
    const removeSignatory = event.target.closest('[data-certificate-remove]');
    if (removeSignatory) {
      const slot = removeSignatory.closest('[data-certificate-slot]');
      slot.hidden = true;
      slot.querySelector('[data-certificate-slot-state]').value = '0';
      slot.querySelector('[data-certificate-image-state]').value = '1';
      slot.querySelectorAll('input:not([type="hidden"])').forEach(input => {
        if (input.type === 'checkbox') input.checked = false;
        else input.value = '';
      });
      const saved = slot.querySelector('.certificate-signature-preview');
      if (saved) saved.hidden = true;
      removeSignatory.form.querySelector('[data-certificate-add]').focus();
      return;
    }
    const addGroup = event.target.closest('[data-hr-add-group]');
    if (addGroup) {
      const form = addGroup.form;
      const row = form.querySelector('[data-hr-group-template]').content.firstElementChild.cloneNode(true);
      form.querySelector('[data-hr-group-list]').append(row);
      row.querySelector('input').focus();
      return;
    }
    const removeGroup = event.target.closest('[data-hr-remove-group]');
    if (removeGroup) {
      const add = removeGroup.form.querySelector('[data-hr-add-group]');
      removeGroup.closest('tr').remove();
      add.focus();
      return;
    }
    const profile = event.target.closest('[data-management-profile]');
    if (profile) {
      document.getElementById(profile.dataset.managementProfile)?.showModal();
      return;
    }
    const merge = event.target.closest('[data-department-merge]');
    if (merge) {
      const dialog = merge.closest('.set-view').querySelector('[data-department-dialog]');
      dialog.querySelector('[data-department-merge-status]').hidden = true;
      dialog.showModal();
      return;
    }
    const picker = event.target.closest('[data-session-video-picker]');
    if (picker) {
      event.preventDefault();
      picker.form.elements.video.click();
      return;
    }
    const assist = event.target.closest('[data-orientation-session-ai]');
    if (assist) {
      const form = assist.form;
      const choice = form.elements.program?.selectedOptions[0];
      AIAssist.open('orientation', { form, program: choice?.value ? choice.textContent : '' });
      return;
    }
    const link = event.target.closest('[data-orientation-link]');
    if (link && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      const panel = link.closest('.set-view');
      const editor = panel.querySelector('[data-orientation-session-editor]');
      if (link.matches('[data-session-create]') && editor?.elements.action.value === 'create') {
        editor.elements.title.focus();
      } else {
        load(panel, link.href);
      }
      return;
    }

    const control = event.target.closest('[data-orientation-create], [data-orientation-add], [data-orientation-move], [data-orientation-remove]');
    if (!control) return;
    const panel = control.closest('.set-view');
    if (control.matches('[data-orientation-create]')) {
      const editor = panel.querySelector('.orientation-program-form');
      if (editor.querySelector('input[name="action"]').value !== 'create') {
        load(panel, editor.getAttribute('action'), undefined, true);
      } else {
        editor.querySelector('input[name="title"]').focus();
      }
      return;
    }
    const form = control.form;
    const list = form.querySelector('[data-orientation-entries]');
    const row = control.closest('[data-orientation-entry]');
    if (control.matches('[data-orientation-remove]')) {
      const next = row.nextElementSibling || row.previousElementSibling;
      row.remove();
      (next?.querySelector('[data-orientation-remove]') || form.querySelector('[data-orientation-catalog]')).focus();
      return;
    }
    if (control.dataset.orientationMove) {
      const up = control.dataset.orientationMove === 'up';
      const target = up ? row.previousElementSibling : row.nextElementSibling;
      if (target) {
        if (up) target.before(row);
        else target.after(row);
        control.focus();
      }
      return;
    }

    const kind = control.dataset.orientationAdd;
    const select = form.querySelector('[data-orientation-catalog]');
    const template = form.querySelector('[data-orientation-template="' + kind + '"]');
    const entry = template.content.firstElementChild.cloneNode(true);
    if (kind === 'session') {
      if (!select.value) {
        select.focus();
        return;
      }
      const existing = [...list.querySelectorAll('input[type="hidden"][name="entry_value"]')].find(input => input.value === select.value);
      if (existing) {
        existing.closest('li').querySelector('[data-orientation-remove]').focus();
        return;
      }
      entry.querySelector('[name="entry_value"]').value = select.value;
      entry.querySelector('[data-orientation-session-title]').textContent = select.selectedOptions[0].textContent;
      select.value = '';
    }
    list.append(entry);
    entry.querySelector('input:not([type="hidden"]), [data-orientation-move]').focus();
  });

  let birthdayPreviewFile;
  let birthdayPreviewUrl;
  settings.addEventListener('input', event => {
    const field = event.target;
    if (field.matches('[data-certificate-preview]')) {
      const panel = field.closest('.set-view');
      const target = field.dataset.certificatePreview === 'recipient' ? '[data-certificate-recipient]' : '[data-certificate-program]';
      panel.querySelector(target).textContent = field.value.trim() || field.defaultValue;
    }
    const form = event.target.closest('[data-birthday-editor]');
    if (!form) return;
    const {message, background, text_color, font, media_url, media, remove_media} = form.elements;
    const preview = form.querySelector('[data-birthday-preview]');
    preview.style.backgroundColor = background.value;
    preview.style.color = text_color.value;
    preview.style.fontFamily = font.selectedOptions[0].dataset.fontFamily;
    form.querySelector('[data-birthday-message]').textContent = message.value.replaceAll('{name}', 'Sarah');
    const holder = form.querySelector('[data-birthday-media]');
    const file = media.files[0];
    if (file !== birthdayPreviewFile) {
      if (birthdayPreviewUrl) URL.revokeObjectURL(birthdayPreviewUrl);
      birthdayPreviewFile = file;
      birthdayPreviewUrl = file ? URL.createObjectURL(file) : '';
    }
    let entered;
    try { entered = new URL(media_url.value); } catch { entered = null; }
    const external = entered?.protocol === 'https:' && !entered.username ? entered : null;
    const saved = !remove_media?.checked && !external && !file;
    const url = birthdayPreviewUrl || external?.href || (saved ? holder.dataset.savedUrl : '');
    const video = file ? (file.type.startsWith('video/') || /\.(mp4|webm|mov)$/i.test(file.name))
      : external ? /\.(mp4|webm|mov)$/i.test(external.pathname) : holder.dataset.savedVideo === 'true';
    holder.querySelector('span').hidden = Boolean(url);
    for (const element of holder.querySelectorAll('img,video')) {
      const source = (element.tagName === 'VIDEO') === video ? url : '';
      element.hidden = !source;
      if (source && element.getAttribute('src') !== source) element.src = source;
      else if (!source && element.hasAttribute('src')) element.removeAttribute('src');
    }
  });

  settings.addEventListener('input', event => {
    const search = event.target;
    if (!search.matches('[data-report-directory-search]')) return;
    const directory = search.closest('[data-report-directory]');
    const query = search.value.trim().toLowerCase();
    let hasMatches = false;
    directory.querySelectorAll('.rp-dir-col').forEach(group => {
      const categoryMatches = group.querySelector('h3').textContent.toLowerCase().includes(query);
      let hasLinks = false;
      group.querySelectorAll('.rp-dir-link').forEach(link => {
        link.hidden = !categoryMatches && !link.textContent.toLowerCase().includes(query);
        hasLinks ||= !link.hidden;
      });
      group.hidden = !hasLinks;
      hasMatches ||= hasLinks;
    });
    directory.querySelector('[data-report-directory-empty]').hidden = hasMatches;
  });

  settings.addEventListener('submit', event => {
    const form = event.target;
    if (form.matches('[data-department-search]')) {
      event.preventDefault();
      return;
    }
    if (!form.matches('[data-orientation-form]')) return;
    event.preventDefault();
    const confirm = event.submitter?.dataset.orientationConfirm;
    if (confirm && !window.confirm(confirm)) return;
    const panel = form.closest('.set-view');
    const editor = form.querySelector('[data-session-description]');
    if (editor && !editor.textContent.trim()) {
      document.getElementById(editor.getAttribute('aria-describedby')).hidden = false;
      editor.setAttribute('aria-invalid', 'true');
      editor.focus();
      return;
    }
    const data = new FormData(form);
    if (editor) data.set('description_html', editor.innerHTML);
    if (form.matches('[data-session-bulk]')) {
      const selected = [...panel.querySelectorAll('[data-session-select]:checked')].map(input => input.value);
      data.set('selected_sessions', selected.join(','));
    }
    if (event.submitter?.name) data.set(event.submitter.name, event.submitter.value);
    const url = new URL(form.getAttribute('action'), location.href);
    if (form.method === 'get') {
      url.search = new URLSearchParams(data);
      load(panel, url);
    } else {
      if (panel.getAttribute('aria-busy') === 'true') return;
      const file = form.elements.video?.files[0] || form.elements.question_media?.files[0] ||
        (!event.submitter?.formNoValidate && form.elements.walkthrough?.files[0]);
      const upload = file ? form.querySelector('[data-session-upload]') : null;
      if (upload) {
        upload.hidden = false;
        upload.querySelector('progress').removeAttribute('value');
        upload.querySelector('[data-session-upload-status]').textContent = 'Preparing upload…';
      }
      load(panel, url, data, false, upload);
    }
  });

  settings.addEventListener('input', event => {
    if (!event.target.matches('[data-department-search] input')) return;
    const panel = event.target.closest('.set-view');
    const query = event.target.value.trim().toLowerCase();
    const rows = [...panel.querySelectorAll('[data-department-row]')];
    rows.forEach(row => { row.hidden = !row.dataset.departmentRow.toLowerCase().includes(query); });
    panel.querySelector('[data-department-empty]').hidden = rows.some(row => !row.hidden);
  });

  settings.addEventListener('change', event => {
    if (event.target.matches('[data-hr-select-all]')) {
      event.target.form.querySelectorAll('input[name^="enabled_"]:not(:disabled)').forEach(input => {
        input.checked = event.target.checked;
      });
    }
    const weighting = event.target.closest('[data-management-weighting]');
    if (weighting && event.target.name.startsWith('locked_')) {
      weighting.elements.namedItem(event.target.name.replace('locked_', 'weight_')).readOnly = event.target.checked;
    }
    const assignmentTable = event.target.closest('[data-product-assignments]');
    if (assignmentTable) {
      const all = assignmentTable.querySelector('[data-product-select-all]');
      const choices = [...assignmentTable.querySelectorAll('[name="program_assignment"]')];
      if (event.target === all) choices.forEach(choice => { choice.checked = all.checked; });
      const selected = choices.filter(choice => choice.checked).length;
      all.checked = choices.length > 0 && selected === choices.length;
      all.indeterminate = selected > 0 && selected < choices.length;
      return;
    }
    const input = event.target;
    if (input.matches('input[name="walkthrough"]')) {
      const progress = input.form.querySelector('[data-product-video-progress]');
      if (progress) progress.hidden = true;
    }
    if (input.matches('[data-question-editor] input[name="question_media"], [data-question-media]')) {
      input.form.querySelector('[data-session-upload]').hidden = true;
    }
    if (input.matches('[data-session-filter] select')) input.form.requestSubmit();
    if (input.matches('[data-session-select]')) {
      const panel = input.closest('.set-view');
      const count = panel.querySelectorAll('[data-session-select]:checked').length;
      const bulk = panel.querySelector('[data-session-bulk]');
      bulk.querySelector('[data-session-count]').textContent = count + ' selected';
      bulk.querySelectorAll('button').forEach(button => { button.disabled = !count; });
    }
    if (input.matches('[data-orientation-session-editor] input[name="video"]')) {
      const drop = input.form.querySelector('[data-session-video-picker]');
      const file = input.files[0];
      input.form.querySelector('[data-session-upload]').hidden = true;
      drop.classList.toggle('has-file', Boolean(file));
      drop.querySelector('[data-session-video-label]').textContent = file?.name || 'Drop file here or click to upload';
    }
  });

  settings.addEventListener('dragover', event => {
    if (event.target.closest('.orientation-session-drop')) event.preventDefault();
  });
  settings.addEventListener('drop', event => {
    const drop = event.target.closest('.orientation-session-drop');
    if (!drop) return;
    event.preventDefault();
    const file = event.dataTransfer.files[0];
    if (!file) return;
    const transfer = new DataTransfer();
    transfer.items.add(file);
    if (drop.disabled) return;
    const input = drop.form.elements.video;
    input.files = transfer.files;
    input.dispatchEvent(new Event('change', { bubbles: true }));
  });
})();
