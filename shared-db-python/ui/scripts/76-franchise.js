/* =====================================================================
   FRANCHISE MANUALS module
   ===================================================================== */
window.Franchise = (function(){
  // Front-end access uses the same one Admin password as the rest of
  // the platform (PlatformAuth) — not a separate franchise-only secret.
  // Whether this person can see the viewer at all is decided by
  // FranchiseSettings' Access & Permissions list; this password step
  // is just the re-confirm before opening sensitive documents.
  const gateBody = document.querySelector('#fm-view-gate .gate-body');
  const originalGateBodyHtml = gateBody ? gateBody.innerHTML : '';

  function renderGateState(){
    if(!gateBody || !window.FranchiseSettings) return;
    if(FranchiseSettings.hasAccess()){
      if(!document.getElementById('fm-pass')) gateBody.innerHTML = originalGateBodyHtml;
      const passInput = document.getElementById('fm-pass');
      if(passInput && !passInput._wired){
        passInput._wired = true;
        passInput.addEventListener('keydown', e=>{ if(e.key === 'Enter') unlock(); });
      }
    } else {
      gateBody.innerHTML = `<div class="gate-note" style="background:var(--danger-100); color:var(--danger-600);"><span class="ic">🔒</span><span>You don't currently have access to the Franchise Manuals. Contact your administrator to be granted access.</span></div>`;
    }
  }

  function unlock(){
    if(window.FranchiseSettings && !FranchiseSettings.hasAccess()) return;
    const input = document.getElementById('fm-pass').value;
    const errEl = document.getElementById('fm-pass-error');
    if(input !== PlatformAuth.PASS){
      if(errEl) errEl.style.display = 'block';
      return;
    }
    if(errEl) errEl.style.display = 'none';
    document.getElementById('fm-view-gate').classList.remove('active');
    document.getElementById('fm-view-browser').classList.add('active');
  }
  renderGateState();

  document.querySelectorAll('#train-franchise .tree-row').forEach(row=>{
    row.addEventListener('click', (e)=>{
      e.stopPropagation();
      document.querySelectorAll('#train-franchise .tree-row').forEach(r=>r.classList.remove('current'));
      row.classList.add('current');
      const chev = row.querySelector('.chev');
      const children = row.nextElementSibling;
      if(children && children.classList.contains('tree-children')){
        const collapsed = children.style.display === 'none';
        children.style.display = collapsed ? 'block' : 'none';
        if(chev) chev.textContent = collapsed ? '▾' : '▸';
      }
    });
  });

  document.querySelectorAll('#train-franchise .folder-card').forEach(card=>{
    card.addEventListener('click', ()=>{
      App.stub('Opening folder: ' + card.querySelector('span').textContent);
    });
  });

  document.querySelectorAll('#train-franchise .bulk-btn').forEach(btn=>{
    btn.addEventListener('click', ()=>{
      const checks = document.querySelectorAll('#train-franchise .file-check');
      const label = btn.textContent.trim();
      if(label === 'Select all'){
        const allChecked = [...checks].every(c=>c.checked);
        checks.forEach(c=> c.checked = !allChecked);
      } else {
        const selected = [...checks].filter(c=>c.checked).length;
        if(!selected){ App.stub('Select at least one file first'); return; }
        App.stub(label + ' — ' + selected + ' file' + (selected>1?'s':''));
      }
    });
  });

  return { unlock, renderGateState };
})();

