/* =====================================================================
   HOME module — message panel + course filtering
   ===================================================================== */
window.Home = (function(){
  function markAllRead(){
    document.querySelectorAll('#home-msg-list .msg-row').forEach(r=>r.classList.remove('unread'));
  }
  function filterCourses(status, pillEl){
    if(pillEl){
      document.querySelectorAll('#home-filter-pills .fpill').forEach(p=>p.classList.remove('active'));
      pillEl.classList.add('active');
    } else {
      // triggered from a stat card — sync the matching pill's active state
      const map = { all:0, overdue:1, progress:2, done:3 };
      const pills = document.querySelectorAll('#home-filter-pills .fpill');
      document.querySelectorAll('#home-filter-pills .fpill').forEach(p=>p.classList.remove('active'));
      if(pills[map[status]]) pills[map[status]].classList.add('active');
    }
    document.querySelectorAll('#view-home .courses-card .course-row').forEach(row=>{
      const chip = row.querySelector('.status-chip');
      const rowStatus = chip ? [...chip.classList].find(c=>c!=='status-chip') : null;
      row.style.display = (status === 'all' || rowStatus === status) ? 'flex' : 'none';
    });
  }
  return { markAllRead, filterCourses };
})();

/* =====================================================================
   SETTINGS module
   ===================================================================== */
