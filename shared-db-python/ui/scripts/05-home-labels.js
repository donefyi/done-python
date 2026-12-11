(() => {
  const settings = document.getElementById('view-settings');

  function updatePreview(input) {
    const preview = input.closest('.cd-row').querySelector('[data-label-preview="' + input.name + '"]');
    if (preview) preview.textContent = input.value.trim() || input.placeholder;
  }

  settings.addEventListener('input', event => {
    if (event.target.matches('[data-label-input]')) updatePreview(event.target);
  });

  function updateHome(courses) {
    const home = document.getElementById('view-home');
    if (!home) return;
    home.querySelectorAll('#home-courses-list [data-course-key]').forEach(row => {
      const course = courses[row.dataset.courseKey];
      if (!course) return;
      const title = row.querySelector('[data-editable-course-title]');
      const subtitle = row.querySelector('.c-sub');
      if (title) title.textContent = course.title;
      if (subtitle) subtitle.textContent = course.description;
    });
    const next = home.querySelector('.hero-cta[data-course-key]');
    const course = next && courses[next.dataset.courseKey];
    if (course) {
      const heading = home.querySelector('[data-home-next-title]');
      if (heading) heading.textContent = course.title + ' is next';
      next.textContent = 'Continue ' + course.title + ' →';
    }
  }

  settings.addEventListener('submit', async event => {
    const form = event.target;
    if (!form.matches('[data-home-labels]')) return;
    event.preventDefault();
    if (form.getAttribute('aria-busy') === 'true') return;

    const action = event.submitter?.value || 'save';
    const data = new FormData(form);
    data.set('action', action);
    const status = form.querySelector('[data-label-status]');
    const controls = [...form.querySelectorAll('input[data-label-input], button[type="submit"], button[name="action"]')];
    form.setAttribute('aria-busy', 'true');
    controls.forEach(control => { control.disabled = true; });
    status.textContent = action === 'reset' ? 'Resetting…' : 'Saving…';
    try {
      const response = await fetch(form.getAttribute('action'), { method: 'POST', body: data });
      const result = await response.json();
      if (!response.ok || !result.fields || !result.courses) {
        throw new Error(result.error || 'Could not save the descriptions. Try again.');
      }
      form.querySelectorAll('[data-label-input]').forEach(input => {
        input.value = result.fields[input.name] || '';
        updatePreview(input);
      });
      updateHome(result.courses);
      status.textContent = action === 'reset' ? 'Done defaults restored.' : 'Descriptions saved for this location.';
    } catch (error) {
      status.textContent = error instanceof SyntaxError ? 'Could not save the descriptions. Try again.' : error.message;
    } finally {
      form.removeAttribute('aria-busy');
      controls.forEach(control => { control.disabled = false; });
    }
  });
})();
/* =====================================================================
   LOG GATE — Settings / Log is restricted to the Admin user type only.
   Any other role attempting to open Activity Log, Login Log, or
   Deleted Items is stopped here and must authenticate as Admin first.
   Unlocks once per session; closing the app or reloading re-locks it.
   ===================================================================== */
/* =====================================================================
   PLATFORM AUTH — one Admin username/password for the whole platform.
   LogGate, FranchiseGate, and the front-end Franchise Manuals viewer
   all check against this single pair, so there's exactly one login
   to remember — not a different password per protected area.
   ===================================================================== */
