/* =====================================================================
   REPORTS module (Command Center — lives inside Settings / Reports)
   ===================================================================== */
window.Reports = (function(){
  const root = () => document.getElementById('set-view-reports');

  function switchView(el, name){
    root().querySelectorAll('.rp-vtab').forEach(x=>x.classList.remove('active'));
    el.classList.add('active');
    root().querySelectorAll('.rp-view').forEach(x=>x.classList.remove('active'));
    document.getElementById('rp-view-'+name).classList.add('active');
    document.getElementById('app-main').scrollTo({top:0, behavior:'smooth'});
    if(name === 'certification' && window.Departments && Departments.renderJDLog) Departments.renderJDLog();
    if(name === 'certification' && window.MyProgress && MyProgress.renderLearningFlags) MyProgress.renderLearningFlags();
  }

  function buildHeatmap(){
    const heat = document.getElementById('rp-heatgrid');
    if(!heat || heat.childElementCount) return;
    const intensities = ['var(--cream-100)','var(--gold-100)','var(--gold-300)','var(--gold-500)','var(--navy-800)'];
    for(let i=0;i<26*7;i++){
      const sq = document.createElement('div');
      sq.className = 'rp-heat-sq';
      const r = Math.random();
      const level = r < 0.35 ? 0 : r < 0.55 ? 1 : r < 0.75 ? 2 : r < 0.92 ? 3 : 4;
      sq.style.background = intensities[level];
      heat.appendChild(sq);
    }
  }
  function open(name){
    if (document.getElementById('done-logout')?.dataset.settingsUsersUrl) {
      Settings.loadReport(name);
      return;
    }
    Settings.markReportTab(name);
    const btn = root().querySelector('.rp-vtab[data-view="'+name+'"]');
    if(btn) switchView(btn, name);
  }

  // ---------------------------------------------------------------------
  // Instant Quiz Engagement — a real, live metric inside Management
  // Performance: how many quizzes exist, how many times they've been
  // played, average score, and which quizzes are actually being used.
  // Reads straight from Store so it's accurate on load and stays live
  // as InstantQuiz calls this after every create, delete, or completion.
  // ---------------------------------------------------------------------
  async function refreshInstantQuizMetrics(){
    const createdEl = document.getElementById('iqm-created');
    if(!createdEl) return; // Management Performance not in DOM yet — nothing to update
    const created = (await Store.get('instant_quizzes')) || [];
    const completions = (await Store.get('instant_quiz_completions')) || [];

    createdEl.textContent = created.length;
    document.getElementById('iqm-completed').textContent = completions.length;
    const avg = completions.length ? Math.round(completions.reduce((s,c)=>s+c.score,0) / completions.length) : null;
    document.getElementById('iqm-avg').textContent = avg===null ? '—' : avg + '%';
    document.getElementById('iqm-perfect').textContent = completions.filter(c=>c.perfect).length;

    const listEl = document.getElementById('iq-metrics-list');
    if(!listEl) return;
    if(!completions.length){
      listEl.innerHTML = '<div class="iq-metrics-empty">No quizzes played yet — once staff start scanning QR codes, the leaderboard shows here.</div>';
      return;
    }
    const byQuiz = {};
    completions.forEach(c=>{
      if(!byQuiz[c.quizId]) byQuiz[c.quizId] = { title:c.title, plays:0, scoreSum:0 };
      byQuiz[c.quizId].plays++;
      byQuiz[c.quizId].scoreSum += c.score;
    });
    const rows = Object.values(byQuiz).sort((a,b)=>b.plays-a.plays).slice(0,8);
    const esc = s => (s||'').replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;');
    listEl.innerHTML =
      `<div class="iq-metrics-row hd"><div>Quiz</div><div class="val">Plays</div><div class="val">Avg score</div></div>` +
      rows.map(r=>`<div class="iq-metrics-row"><div class="qn">${esc(r.title)}</div><div class="val">${r.plays}</div><div class="val">${Math.round(r.scoreSum/r.plays)}%</div></div>`).join('');
  }

  buildHeatmap();
  refreshInstantQuizMetrics();

  return { switchView, open, refreshInstantQuizMetrics };
})();

