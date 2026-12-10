/* Flag Session */
window.Flag = (() => {
  const root = document.getElementById('view-flag');
  const form = root?.querySelector('[data-flag-form]');
  if (!form) return {};
  const fields = form.elements;
  const result = root.querySelector('[data-flag-result]');
  const sessionStatus = root.querySelector('[data-flag-sessions-status]');
  const groupField = root.querySelector('[data-flag-group]');
  const search = root.querySelector('[data-flag-user-search]');
  let sessions = [];
  let requestId = 0;

  function preview() {
    form.querySelector('[data-flag-additional]').hidden = !fields.session.value;
    root.querySelector('[data-preview-session]').textContent = fields.session.value
      ? fields.session.selectedOptions[0].textContent : 'Select a session';
    root.querySelector('[data-preview-reason]').textContent = fields.reason.value;
    root.querySelector('[data-preview-note]').textContent =
      fields.message.value.trim() || fields.comment.value.trim() || 'Your comment will appear here.';
    root.querySelector('[data-preview-reminder]').textContent = fields.remind_date.value || '\u2014';
  }

  function renderGroups() {
    const track = fields.track.value;
    const groups = new Map(sessions.filter(session => session.track === track && session.group)
      .map(session => [session.group_token, session.group]));
    const label = track === 'advanced' ? 'Program' : 'Menu';
    groupField.querySelector('[data-flag-group-label]').textContent = label;
    groupField.hidden = !groups.size;
    fields.session_group.disabled = !groups.size;
    fields.session_group.replaceChildren(new Option('Select ' + label.toLowerCase(), ''));
    for (const [token, title] of groups) fields.session_group.add(new Option(title, token));
    renderSessions();
  }

  function renderSessions() {
    const matching = sessions.filter(session => session.track === fields.track.value &&
      (fields.session_group.disabled || session.group_token === fields.session_group.value));
    const waitingForGroup = !fields.session_group.disabled && !fields.session_group.value;
    fields.session.replaceChildren(new Option(fields.track.value && !matching.length && !waitingForGroup
      ? 'No sessions for this training type' : '\u2014 Select session \u2014', ''));
    for (const session of matching) fields.session.add(new Option(session.title, session.token));
    fields.session.disabled = !matching.length || waitingForGroup;
    for (const option of form.querySelectorAll('[name="additional"]')) {
      option.checked = false;
      option.disabled = option.value === fields.learner.value;
      option.closest('label').hidden = option.disabled;
    }
    sessionStatus.textContent = !sessions.length ? 'This user has no assigned sessions available to flag.' :
      matching.length || !fields.track.value || waitingForGroup ? '' : 'This user has no available sessions for this training type.';
    sessionStatus.hidden = !sessionStatus.textContent;
    preview();
  }

  async function loadSessions() {
    const current = ++requestId;
    sessions = [];
    renderGroups();
    if (!fields.learner.value || !fields.track.value) {
      sessionStatus.hidden = true;
      return;
    }
    sessionStatus.textContent = 'Loading sessions...';
    sessionStatus.hidden = false;
    const url = new URL(form.action);
    url.searchParams.set('learner', fields.learner.value);
    url.searchParams.set('track', fields.track.value);
    try {
      const response = await fetch(url);
      if (!response.ok) throw new Error();
      const data = await response.json();
      if (current !== requestId) return;
      sessions = data.sessions;
      renderGroups();
    } catch {
      if (current === requestId) sessionStatus.textContent = 'Could not load sessions. Select the flag type again.';
    }
  }

  function changeLearner() {
    fields.track.disabled = !fields.learner.value;
    loadSessions();
  }
  fields.learner.addEventListener('change', changeLearner);
  search.addEventListener('input', () => {
    const query = search.value.trim().toLocaleLowerCase();
    for (const option of fields.learner.options) {
      option.hidden = Boolean(option.value) && !option.selected && !option.text.toLocaleLowerCase().includes(query);
    }
  });
  fields.track.addEventListener('change', loadSessions);
  fields.session_group.addEventListener('change', renderSessions);
  form.addEventListener('input', preview);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (!fields.session.value) {
      result.textContent = 'Choose a session first.';
      return;
    }
    const button = event.submitter;
    if (button.disabled) return;
    button.disabled = true;
    result.textContent = 'Saving...';
    try {
      const response = await fetch(form.action, { method: 'POST', body: new FormData(form) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Could not save the flag.');
      form.reset();
      search.dispatchEvent(new Event('input'));
      changeLearner();
      result.textContent = data.count === 1 ? 'Session flagged.' : 'Session flagged for ' + data.count + ' users.';
    } catch (error) {
      result.textContent = error.message || 'Could not save the flag.';
    } finally {
      button.disabled = false;
    }
  });
  changeLearner();
  return {};
})();
