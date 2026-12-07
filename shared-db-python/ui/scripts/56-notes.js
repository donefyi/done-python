/* =====================================================================
   NOTES module — My Notes global modal (list/detail toggle, tabs, tags)
   ===================================================================== */
window.Notes = (function(){
  const root = () => document.getElementById('notes-scrim');

  root().querySelectorAll('.nt-tab').forEach(t=>{
    t.addEventListener('click', ()=>{
      root().querySelectorAll('.nt-tab').forEach(x=>x.classList.remove('active'));
      t.classList.add('active');
      document.getElementById('nt-mine-notes').style.display = t.dataset.tab==='mine' ? 'block' : 'none';
      document.getElementById('nt-shared-notes').style.display = t.dataset.tab==='shared' ? 'block' : 'none';
    });
  });
  root().querySelectorAll('.nt-tag-chip').forEach(c=>{
    c.addEventListener('click', ()=>{
      root().querySelectorAll('.nt-tag-chip').forEach(x=>x.classList.remove('active'));
      c.classList.add('active');
    });
  });

  function openDetail(){
    document.getElementById('nt-list-view').classList.add('hidden');
    document.getElementById('nt-detail-view').classList.add('active');
  }
  function closeDetail(){
    document.getElementById('nt-list-view').classList.remove('hidden');
    document.getElementById('nt-detail-view').classList.remove('active');
  }
  function toggleStar(el){
    const filled = el.textContent.trim() === '★';
    el.textContent = filled ? '☆' : '★';
    el.style.color = filled ? 'var(--ink-400)' : 'var(--gold-300)';
  }
  return { openDetail, closeDetail, toggleStar };
})();

/* =====================================================================
   LIVE TRAINING module
   ===================================================================== */
