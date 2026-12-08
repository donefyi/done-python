(() => {
  const reader = document.getElementById('academy-handbook-reader');
  if (!reader) return;
  const handbook = reader.closest('.academy-handbook');
  handbook.classList.add('handbook-interactive');
  const sheet = reader.querySelector('[data-handbook-sheet]');
  if (sheet?.dataset.pdfSource) openHandbookPdf(handbook, sheet);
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

async function openHandbookPdf(handbook, sheet) {
  const footer = sheet.querySelector('[data-pdf-footer]');
  const container = sheet.querySelector('[data-pdf-page]');
  const thumbs = handbook.querySelector('[data-pdf-thumbs]');
  const counter = handbook.querySelector('[data-pdf-counter]');
  const previous = handbook.querySelector('[data-pdf-prev]');
  const next = handbook.querySelector('[data-pdf-next]');
  const progress = handbook.querySelector('[data-pdf-progress]');
  const progressText = handbook.querySelector('[data-pdf-progress-text]');
  let current = 1;
  let task;
  let requestId = 0;
  const viewed = new Set();
  const showError = () => {
    footer.textContent = 'This PDF could not be displayed. Use Download or open it in a new tab.';
    counter.textContent = 'PDF unavailable';
    previous.disabled = next.disabled = true;
    thumbs.hidden = true;
  };
  try {
    const engine = await import(sheet.dataset.pdfLibrary);
    engine.GlobalWorkerOptions.workerSrc = sheet.dataset.pdfWorker;
    const assets = new URL('.', new URL(sheet.dataset.pdfLibrary, location.href));
    const pdf = await engine.getDocument({
      url: sheet.dataset.pdfSource,
      cMapUrl: new URL('cmaps/', assets).href,
      standardFontDataUrl: new URL('standard_fonts/', assets).href,
      wasmUrl: new URL('wasm/', assets).href,
    }).promise;
    if (progress) {
      handbook.querySelector('[data-pdf-total]').textContent = pdf.numPages;
      handbook.querySelector('[data-pdf-facts]').hidden = false;
      handbook.querySelector('[data-pdf-progress-label]').textContent = 'Pages viewed this session';
      progress.max = pdf.numPages;
      progress.setAttribute('aria-label', 'Pages viewed this session');
    }

    async function showPage(number, focusThumbnail = false) {
      if (number < 1 || number > pdf.numPages) return;
      current = number;
      const ticket = ++requestId;
      task?.cancel();
      previous.disabled = number === 1;
      next.disabled = number === pdf.numPages;
      counter.textContent = footer.textContent = 'Page ' + number + ' of ' + pdf.numPages;
      const groupStart = Math.floor((number - 1) / 8) * 8 + 1;
      thumbs.replaceChildren();
      for (let index = groupStart; index <= Math.min(groupStart + 7, pdf.numPages); index++) {
        const button = document.createElement('button');
        button.className = 'thumb' + (index === number ? ' active' : '');
        button.type = 'button';
        button.setAttribute('aria-label', 'Page ' + index);
        if (index === number) button.setAttribute('aria-current', 'page');
        const label = document.createElement('span');
        label.textContent = index;
        button.append(label);
        button.addEventListener('click', () => showPage(index, true));
        thumbs.append(button);
      }
      thumbs.hidden = false;
      if (focusThumbnail) thumbs.querySelector('[aria-current="page"]')?.focus();
      try {
        const page = await pdf.getPage(number);
        if (ticket !== requestId) return;
        const original = page.getViewport({ scale: 1 });
        const viewport = page.getViewport({ scale: 1120 / original.width });
        const canvas = document.createElement('canvas');
        canvas.width = Math.ceil(viewport.width);
        canvas.height = Math.ceil(viewport.height);
        canvas.setAttribute('aria-label', 'PDF page ' + number);
        task = page.render({ canvas, viewport });
        await task.promise;
        if (ticket !== requestId) return;
        container.replaceChildren(canvas);
        viewed.add(number);
        if (progress) {
          progress.value = viewed.size;
          progressText.textContent = viewed.size + ' / ' + pdf.numPages;
        }
      } catch (error) {
        if (ticket === requestId && error.name !== 'RenderingCancelledException') showError();
      }
    }

    previous.addEventListener('click', () => showPage(current - 1));
    next.addEventListener('click', () => showPage(current + 1));
    await showPage(1);
  } catch {
    showError();
  }
}
