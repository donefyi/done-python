/* =====================================================================
   LIVE SESSIONS LIST — every scheduled Live Training session, in the
   same searchable-list format as Orientation's Sessions Inventory.
   Flags which ones had any AI involvement (description or quiz).
   ===================================================================== */
window.LiveSessionsList = (function(){
  let sessions = [];
  let quizPool = [];
  let refreshVersion = 0;
  let searchTimer;

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  function quizLabel(refId){
    if(!refId) return null;
    const inPool = quizPool.find(q=>q.id===refId);
    if(inPool) return inPool.name + ' — ' + inPool.questions.length + 'q';
    return refId; // a hardcoded seed option's value is already a readable label, e.g. "Menu Basics — 5 questions"
  }

  function assessmentBadges(s){
    if (s.assessments) return s.assessments.map(label => '<div>' + esc(label) + '</div>').join('') ||
      '<span class="si-meta">Star rating only</span>';
    const parts = [];
    const pre = quizLabel(s.preQuizId); if(pre) parts.push('📥 ' + pre);
    const live = quizLabel(s.liveQuizId); if(live) parts.push('🎯 ' + live);
    const post = quizLabel(s.postQuizId); if(post) parts.push('📤 ' + post);
    return parts.length ? parts.map(p=>`<div style="font-size:11px; color:var(--ink-500,#6b6255);">${esc(p)}</div>`).join('') : '<span style="color:var(--ink-400); font-size:11.5px;">⭐ Star rating only</span>';
  }

  function rowHtml(s){
    const d = new Date(s.date + 'T00:00:00');
    const dateLabel = isNaN(d) ? (s.date||'—') : d.toLocaleDateString('en-US',{month:'short', day:'numeric', year:'numeric'});
    return `<div class="si-row">
      <div>${LiveTraining.academyApi ? '<button type="button" class="si-name" data-live-session="' + Number(s.id) + '">' + esc(s.title) + '</button>' : '<div class="si-name">' + esc(s.title) + '</div>'}<div class="si-meta">${s.time ? esc(s.time)+' · ' : ''}${esc(s.duration||'')}</div></div>
      <div>${esc(dateLabel)}</div>
      <div>${s.locationType==='Virtual' ? '🎥 ' : '📍 '}${esc(s.location)}</div>
      <div>${assessmentBadges(s)}</div>
      <div>${s.aiGenerated ? '<span class="lts-ai-badge">✨ AI-generated</span>' : '<span class="lts-source-badge">Manual</span>'}</div>
    </div>`;
  }

  function filters() {
    return {q: document.getElementById('lts-search').value, filter: document.getElementById('lts-aifilter').value};
  }

  async function refresh(page = 1){
    if (LiveTraining.academyApi) {
      const version = ++refreshVersion;
      const list = document.getElementById('lts-rows');
      const pager = document.getElementById('lts-pages');
      try {
        const result = await LiveTraining.academyApi.request({mode: 'list', page, ...filters()});
        if (version !== refreshVersion) return;
        list.innerHTML = result.rows.map(rowHtml).join('') || '<p>No sessions match.</p>';
        pager.replaceChildren();
        const pageNumber = document.createElement('span');
        pageNumber.textContent = 'Page ' + result.page + ' of ' + result.pages;
        for (const [label, number] of [['Previous', result.page - 1], ['Next', result.page + 1]]) {
          const button = document.createElement('button');
          button.type = 'button';
          button.className = 'tp-mini-btn';
          button.textContent = label;
          button.disabled = number < 1 || number > result.pages;
          button.onclick = () => refresh(number);
          pager.append(button);
        }
        pager.insertBefore(pageNumber, pager.lastChild);
      } catch (error) {
        if (version === refreshVersion) {
          list.textContent = error.message;
          pager.replaceChildren();
        }
      }
      return;
    }
    sessions = (await Store.get('live_sessions')) || [];
    quizPool = (await Store.get('lt_quiz_pool')) || [];
    render();
  }

  function render(){
    if (LiveTraining.academyApi) {
      refreshVersion++;
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => refresh(), 180);
      return;
    }
    const list = document.getElementById('lts-rows');
    if(!list) return;
    const q = (document.getElementById('lts-search').value || '').toLowerCase();
    const aiOnly = document.getElementById('lts-aifilter').value === 'ai';
    const visible = sessions.filter(s=>{
      if(aiOnly && !s.aiGenerated) return false;
      if(q && !(s.title||'').toLowerCase().includes(q) && !(s.location||'').toLowerCase().includes(q)) return false;
      return true;
    });
    list.innerHTML = visible.slice().reverse().map(rowHtml).join('') || '<div style="padding:30px; text-align:center; color:var(--ink-400); font-size:12.5px;">No sessions match.</div>';
  }

  function exportExcel(){
    if (LiveTraining.academyApi) {
      const link = document.createElement('a');
      link.href = LiveTraining.academyApi.apiUrl({mode: 'excel', ...filters()});
      link.download = 'live-training.xlsx';
      link.click();
      return;
    }
    if(!sessions.length){ App.stub('Nothing to export'); return; }
    const headers = ['Title','Date','Time','Location','Pre-course','Live Quiz','Post-course','AI Generated'];
    const rows = sessions.map(s=>[s.title, s.date, s.time||'', s.location, quizLabel(s.preQuizId)||'', quizLabel(s.liveQuizId)||'', quizLabel(s.postQuizId)||'', s.aiGenerated?'Yes':'No']);
    let html = '<table><tr>'+headers.map(h=>'<th>'+h+'</th>').join('')+'</tr>' +
      rows.map(r=>'<tr>'+r.map(c=>'<td>'+esc(c)+'</td>').join('')+'</tr>').join('') + '</table>';
    const blob = new Blob(['\ufeff'+html], { type:'application/vnd.ms-excel' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = 'live_training_sessions.xls';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(()=>URL.revokeObjectURL(url), 2000);
    App.stub('Downloaded live_training_sessions.xls');
  }

  return { refresh, render, exportExcel };
})();

