(() => {
  const reader = document.getElementById('academy-handbook-reader');
  if (!reader) return;
  const handbook = reader.closest('.academy-handbook');
  handbook.classList.add('handbook-interactive');
  const sheet = reader.querySelector('[data-handbook-sheet]');
  const scale = handbook.querySelector('[data-handbook-scale]');
  let zoom = 100;
  handbook.querySelectorAll('[data-handbook-zoom]').forEach(button => {
    button.addEventListener('click', () => {
      zoom = Math.min(175, Math.max(60, zoom + Number(button.dataset.handbookZoom)));
      sheet.style.width = (520 * zoom / 100) + 'px';
      sheet.style.maxWidth = (94 * zoom / 100) + '%';
      reader.classList.toggle('handbook-zoomed', zoom > 100);
      scale.value = zoom + '%';
    });
  });
  handbook.querySelectorAll('[data-handbook-fullscreen]').forEach(button => {
    button.addEventListener('click', () => {
      if (document.fullscreenElement === reader) document.exitFullscreen();
      else reader.requestFullscreen?.();
    });
  });
  const trigger = handbook.querySelector('[data-handbook-accept]');
  const confirmations = handbook.querySelector('.handbook-acceptance');
  trigger?.addEventListener('submit', event => {
    event.preventDefault();
    confirmations.open = true;
    confirmations.querySelector('input')?.focus();
  });
})();
