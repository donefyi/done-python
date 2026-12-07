/* =====================================================================
   BRAND ADMIN module
   ===================================================================== */
window.Brand = (function(){
  function open(){ document.getElementById('bcc-backdrop').classList.add('open'); }
  function close(){ document.getElementById('bcc-backdrop').classList.remove('open'); }
  document.querySelectorAll('#view-brand .bcc-tab').forEach(t=>{
    t.addEventListener('click', ()=>{
      document.querySelectorAll('#view-brand .bcc-tab').forEach(x=>x.classList.remove('active'));
      document.querySelectorAll('#view-brand .bcc-panel').forEach(x=>x.classList.remove('active'));
      t.classList.add('active');
      document.getElementById('panel-'+t.dataset.tab).classList.add('active');
    });
  });
  document.getElementById('bcc-backdrop').addEventListener('click', (e)=>{
    if(e.target.id === 'bcc-backdrop') close();
  });
  return { open, close };
})();

/* =====================================================================
   TRAINING module (top-level My Learning / AI Course Builder switch,
   plus the Orientation landing/session sub-switch)
   ===================================================================== */
/* =====================================================================
   HOW IT WORKS — reference library of step-by-step machine & task guides.
   Built mobile-first: one hand on the phone, one hand doing the task —
   so guides open collapsed by section, tap to expand just the part needed.
   ===================================================================== */
