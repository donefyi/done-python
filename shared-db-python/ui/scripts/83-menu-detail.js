(() => {
  const dialog = document.getElementById('academy-menu-item');
  if (!dialog?.showModal) return;
  const directLink = dialog.open;
  let pending;
  let opener;
  if (directLink) {
    dialog.removeAttribute('open');
    dialog.showModal();
  }

  function closeProduct() {
    pending?.abort();
    if (directLink) {
      const back = dialog.querySelector('[data-menu-close]');
      if (back) window.location.assign(back.href);
      else window.location.reload();
      return;
    }
    dialog.close();
    dialog.replaceChildren();
    opener?.focus({ preventScroll: true });
  }

  async function showProduct(link) {
    pending?.abort();
    const request = new AbortController();
    pending = request;
    if (!dialog.open) {
      opener = link;
      dialog.innerHTML = '<p class="product-modal-loading" id="academy-menu-item-title" role="status">Loading…</p>';
      dialog.showModal();
    }
    dialog.setAttribute('aria-busy', 'true');
    try {
      const response = await fetch(link.href, { headers: { 'X-Menu-Detail': '1' }, signal: request.signal });
      const html = await response.text();
      if (!response.ok || response.redirected) throw new Error('Product unavailable');
      dialog.innerHTML = html;
      const active = dialog.querySelector('[aria-current="page"]');
      (active || dialog.querySelector('[data-menu-close]'))?.focus({ preventScroll: true });
      active?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    } catch (error) {
      if (error.name !== 'AbortError') window.location.assign(link.href);
    } finally {
      if (pending === request) dialog.removeAttribute('aria-busy');
    }
  }

  document.addEventListener('click', event => {
    const link = event.target.closest('[data-menu-product]');
    if (link && !event.defaultPrevented && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      showProduct(link);
    }
  });
  dialog.addEventListener('cancel', event => {
    event.preventDefault();
    closeProduct();
  });
  dialog.addEventListener('click', event => {
    if (event.target.closest('[data-menu-print]')) window.print();
    if (event.target.closest('[data-menu-close]') || event.target === dialog) {
      event.preventDefault();
      closeProduct();
    }
  });
})();
