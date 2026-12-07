/* =====================================================================
   FLAG SESSION module
   ===================================================================== */
window.Flag = (function(){
  const root = () => document.getElementById('view-flag');
  root().querySelectorAll('.flag-type-chip').forEach(chip=>{
    chip.addEventListener('click', ()=>{
      root().querySelectorAll('.flag-type-chip').forEach(c=>c.classList.remove('active'));
      chip.classList.add('active');
      root().querySelector('#pv-type').textContent = chip.dataset.type;
    });
  });
  root().querySelector('#f-session').addEventListener('change', e=>{
    if(e.target.value) root().querySelector('#pv-session').textContent = e.target.value;
  });
  root().querySelector('#f-message').addEventListener('input', e=>{
    const el = root().querySelector('#pv-message');
    const text = e.target.value || "Let's redo this together — I'll walk you through the steps you missed.";
    el.innerHTML = text + '<span class="fb-from">— Mark Dickinson</span>';
  });
  root().querySelector('#f-remind').addEventListener('change', e=>{
    root().querySelector('#pv-remind').textContent = e.target.value || '—';
  });

  async function raiseFlag(){
    const user = root().querySelector('#f-user').value;
    if(!user || user.startsWith('—')){ App.stub('Pick a user first'); return; }
    const type = root().querySelector('.flag-type-chip.active')?.dataset.type || 'Missed steps';
    const session = root().querySelector('#f-session').value;
    const comment = root().querySelector('#f-comment').value.trim();
    const entry = { user, type, session, comment, date: new Date().toISOString().slice(0,10) };
    await Store.append('flags', entry);
    App.stub('Flag raised for ' + user + ' — access paused until redo');
  }

  return { raiseFlag };
})();

