(() => {
  const settings = document.getElementById('view-settings');
  if (!settings) return;
  let dragging = null;
  let origin = null;
  const rowSelector = '[data-department-session-entry]';
  const sourceSelector = '[data-department-session-source]';
  const containerSelector = '[data-department-session-manager]';

  function refresh(manager) {
    const rows = [...manager.querySelectorAll(rowSelector)];
    const selected = rows.filter(row => row.querySelector('[data-department-session-check]').checked);
    const assigned = new Set(rows.filter(row => row.dataset.departmentSessionEntry === 'session')
      .map(row => row.querySelector('[name="entry_value"]').value));
    manager.querySelector('[data-department-session-count]').textContent = assigned.size;
    manager.querySelector('[data-department-session-selection]').textContent = selected.length + ' selected';
    manager.querySelector('[data-department-session-empty]').hidden = rows.length > 0;
    manager.querySelector('[data-department-session-select-all]').textContent = rows.length && selected.length === rows.length
      ? 'Clear selection' : 'Select all';
    manager.querySelectorAll(sourceSelector).forEach(row => {
      const button = row.querySelector('button');
      const exists = assigned.has(row.dataset.departmentSessionSource);
      button.textContent = exists ? '✓' : '+';
    });
  }

  function add(manager, kind, source, before) {
    const template = manager.querySelector('[data-department-session-template="' + kind + '"]');
    const list = manager.querySelector('[data-department-session-entries]');
    const row = template.content.firstElementChild.cloneNode(true);
    const field = row.querySelector('[name="entry_value"]');
    if (source) {
      if (source.querySelector('button').disabled) return;
      const id = source.dataset.departmentSessionSource;
      const match = [...list.querySelectorAll('[data-department-session-entry="session"] [name="entry_value"]')]
        .find(input => input.value === id);
      if (match) {
        match.closest(rowSelector).querySelector('button').focus();
        return;
      }
      field.value = id;
      row.querySelector('[data-department-session-name]').textContent = 'ID - ' + id + ' | ' + source.dataset.sessionTitle;
    }
    list.insertBefore(row, before || list.querySelector('[data-department-session-empty]'));
    refresh(manager);
    if (!source) field.focus();
  }

  settings.addEventListener('input', event => {
    if (!event.target.matches('[data-department-session-search]')) return;
    const manager = event.target.closest(containerSelector);
    const query = event.target.value.trim().toLowerCase();
    const rows = [...manager.querySelectorAll(sourceSelector)];
    rows.forEach(row => {
      row.hidden = !row.querySelector('.psm-master-name').textContent.toLowerCase().includes(query);
    });
    manager.querySelector('[data-department-session-no-match]').hidden = !rows.length || rows.some(row => !row.hidden);
  });

  settings.addEventListener('change', event => {
    if (event.target.matches('[data-department-session-check]')) refresh(event.target.closest(containerSelector));
  });

  settings.addEventListener('click', event => {
    const button = event.target.closest('[data-department-session-add], [data-department-session-heading], [data-department-session-move], [data-department-session-select-all], [data-department-session-remove]');
    if (!button) return;
    const manager = button.closest(containerSelector);
    if (button.matches('[data-department-session-add]')) {
      add(manager, 'session', button.closest(sourceSelector));
    } else if (button.matches('[data-department-session-heading]')) {
      add(manager, 'heading');
    } else if (button.dataset.departmentSessionMove) {
      const row = button.closest(rowSelector);
      const up = button.dataset.departmentSessionMove === 'up';
      const adjacent = up ? row.previousElementSibling : row.nextElementSibling;
      if (adjacent?.matches(rowSelector)) {
        if (up) adjacent.before(row);
        else adjacent.after(row);
        button.focus();
      }
    } else {
      const boxes = [...manager.querySelectorAll('[data-department-session-check]')];
      if (button.matches('[data-department-session-select-all]')) {
        const select = boxes.some(box => !box.checked);
        boxes.forEach(box => { box.checked = select; });
      } else {
        boxes.filter(box => box.checked).forEach(box => box.closest(rowSelector).remove());
      }
      refresh(manager);
    }
  });

  settings.addEventListener('dragstart', event => {
    const row = event.target.closest(rowSelector + ', ' + sourceSelector);
    if (!row || !row.draggable || event.target.matches('input, button')) return;
    dragging = row;
    origin = row.closest(containerSelector);
    event.dataTransfer.setData('text/plain', row.dataset.departmentSessionSource || row.dataset.departmentSessionEntry);
    event.dataTransfer.effectAllowed = row.matches(sourceSelector) ? 'copy' : 'move';
  });
  settings.addEventListener('dragover', event => {
    if (dragging && event.target.closest('[data-department-session-entries]')?.closest(containerSelector) === origin) event.preventDefault();
  });
  settings.addEventListener('drop', event => {
    const list = event.target.closest('[data-department-session-entries]');
    if (!dragging || !list || list.closest(containerSelector) !== origin) return;
    event.preventDefault();
    const row = event.target.closest(rowSelector);
    let before = row;
    if (row) {
      const rect = row.getBoundingClientRect();
      if (event.clientY > rect.top + rect.height / 2) before = row.nextElementSibling;
    }
    before ||= list.querySelector('[data-department-session-empty]');
    if (dragging.matches(sourceSelector)) add(origin, 'session', dragging, before);
    else if (before !== dragging) list.insertBefore(dragging, before);
    dragging = origin = null;
  });
  settings.addEventListener('dragend', () => { dragging = origin = null; });
})();
