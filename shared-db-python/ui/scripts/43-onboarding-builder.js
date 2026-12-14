(() => {
  const settings = document.getElementById('view-settings');
  if (!settings) return;
  settings.addEventListener('change', event => {
    const radio = event.target;
    if (!radio.matches('.onboarding-item-form input[name="verification"]')) return;
    const note = radio.form.querySelector('[data-onboarding-note]');
    note.hidden = radio.value === 'none' && !note.querySelector('textarea').value.trim();
  });
  settings.addEventListener('click', event => {
    const toggle = event.target.closest('[data-onboarding-toggle]');
    if (!toggle) return;
    const section = document.getElementById(toggle.dataset.onboardingToggle);
    section.hidden = !section.hidden;
    toggle.setAttribute('aria-expanded', String(!section.hidden));
    if (!section.hidden) section.querySelector('input:not([type="hidden"]), textarea')?.focus();
  });
})();
