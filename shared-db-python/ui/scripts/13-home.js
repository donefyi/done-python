/* =====================================================================
   HOME module — message panel + course filtering
   ===================================================================== */
window.Home = (function(){
  function markAllRead(){
    document.querySelectorAll('#home-msg-list .msg-row').forEach(r=>r.classList.remove('unread'));
  }
  function filterCourses(status){
    document.querySelectorAll('#home-filter-pills button').forEach(pill=>{
      const selected = pill.dataset.filter === status;
      pill.classList.toggle('active', selected);
      pill.setAttribute('aria-pressed', String(selected));
    });
    let visible = 0;
    document.querySelectorAll('#home-courses-list .course-row').forEach(row=>{
      row.hidden = status !== 'all' && row.dataset.status !== status;
      if(!row.hidden) visible++;
    });
    document.getElementById('home-empty').hidden = visible > 0;
  }

  function openCourse(button){
    const {view, tab, courseKey} = button.dataset;
    if(button.dataset.flagUrl){
      window.location.assign(button.dataset.flagUrl);
      return;
    }
    if(courseKey === 'job'){
      window.location.assign(document.getElementById('done-logout').dataset.jobUrl);
      return;
    }
    if(courseKey === 'handbook'){
      window.location.assign(document.getElementById('done-logout').dataset.handbookUrl);
      return;
    }
    if(courseKey === 'mvv'){
      window.location.assign(document.getElementById('done-logout').dataset.mvvUrl);
      return;
    }
    if(courseKey === 'franchise'){
      window.location.assign(document.getElementById('done-logout').dataset.manualsUrl);
      return;
    }
    if(courseKey === 'accreditation'){
      window.location.assign(document.getElementById('done-logout').dataset.accreditationUrl);
      return;
    }
    if(courseKey === 'advance'){
      window.location.assign(document.getElementById('done-logout').dataset.advancedUrl);
      return;
    }
    if(courseKey === 'product'){
      window.location.assign(document.getElementById('done-logout').dataset.menuUrl);
      return;
    }
    if(['orientation', 'program', 'onboarding'].includes(courseKey)){
      const url = document.getElementById('done-logout').dataset.orientationUrl;
      window.location.assign(url + '?track=' + courseKey);
      return;
    }
    if(tab) Training.goHome(tab);
    else App.switchView(view);
  }

  return { markAllRead, filterCourses, openCourse };
})();

/* =====================================================================
   SETTINGS module
   ===================================================================== */
