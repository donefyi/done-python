/* =====================================================================
   STAFF-FACING ADVANCED PROGRAMS — Training / Advanced Programs.
   Level 1: the program titles from Settings > Upload Central > Advanced
   Programs (AdvPrograms). Level 2: that program's real sessions
   (AdvSessions, filtered by s.program), shown with the exact same
   banner + sequential list-row layout as My Learning, so a staff
   member sees the identical pattern in both places. Completion is
   tracked per program, in order, same as My Learning's sequence cards
   — no dedicated session player exists for these yet, so the current
   row's "Start course" marks that step done directly (honest about
   what's wired up, rather than faking a player behind it).
   ===================================================================== */
window.AdvancedProgramsView = (function(){
  const PROGRESS_KEY = 'adv_progress_mark';
  let currentTitle = null;

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
  function todayLabel(){ const d = new Date(); return d.toLocaleDateString('en-US',{month:'short',day:'2-digit',year:'2-digit'}); }

  async function getProgress(){ return (await Store.get(PROGRESS_KEY)) || {}; }
  async function setProgramProgress(title, arr){
    const map = await getProgress();
    map[title] = arr;
    await Store.set(PROGRESS_KEY, map);
  }

  function sessionsFor(title){
    const all = (window.AdvSessions && AdvSessions.allSessions) ? AdvSessions.allSessions() : [];
    return all.filter(s=>s.program===title && s.active);
  }

  async function renderProgramList(){
    document.getElementById('adv-level-programs').style.display = '';
    document.getElementById('adv-level-sessions').style.display = 'none';
    const programs = (window.AdvPrograms && AdvPrograms._all) ? AdvPrograms._all().filter(p=>p.active) : [];
    const progress = await getProgress();
    const listEl = document.getElementById('adv-programs-list');
    if(!programs.length){ listEl.innerHTML = '<p style="color:var(--ink-400); font-size:12.5px;">No advanced programs have been published yet.</p>'; return; }
    listEl.innerHTML = programs.map(pr=>{
      const sessions = sessionsFor(pr.title);
      const done = (progress[pr.title]||[]).filter(Boolean).length;
      const total = sessions.length;
      const pct = total ? Math.round(100*done/total) : 0;
      const statusHtml = total===0 ? '<span class="lr-status" style="color:var(--ink-400);">No sessions yet</span>'
        : pct>=100 ? '<div class="lr-status done">Completed</div>'
        : done>0 ? '<div class="lr-status start">In progress</div>' : '<div class="lr-status start">Start course</div>';
      return `<div class="list-row" style="${total?'cursor:pointer;':''}" ${total?`onclick="AdvancedProgramsView.openProgram(${jsAttrStr(pr.title)})"`:''}>
        <div class="lr-title"><div class="lr-icon">🏅</div><div class="lr-text"><b>${esc(pr.title)}</b><a href="#" onclick="event.preventDefault();">${total} session${total===1?'':'s'}</a></div></div>
        <div class="lr-pct">${pct}%</div><div class="lr-date">—</div>${statusHtml}
      </div>`;
    }).join('');
  }

  function backToPrograms(){ currentTitle = null; renderProgramList(); }

  async function openProgram(title){
    currentTitle = title;
    document.getElementById('adv-level-programs').style.display = 'none';
    document.getElementById('adv-level-sessions').style.display = '';
    await renderSessions();
  }

  async function renderSessions(){
    if(!currentTitle) return;
    const sessions = sessionsFor(currentTitle);
    const progress = await getProgress();
    let done = progress[currentTitle];
    if(!Array.isArray(done) || done.length !== sessions.length){
      done = sessions.map((_,i)=> Array.isArray(done) ? !!done[i] : false);
      await setProgramProgress(currentTitle, done);
    }
    const total = sessions.length;
    const doneCount = done.filter(Boolean).length;
    const pct = total ? Math.round(100*doneCount/total) : 0;
    const firstNotDoneIdx = done.findIndex(d=>!d);
    const allDone = firstNotDoneIdx === -1;

    document.getElementById('adv-banner-title').textContent = currentTitle;
    document.getElementById('adv-banner-sub').textContent = total + ' session' + (total===1?'':'s');
    document.getElementById('adv-sessions-title').textContent = currentTitle + ' sessions';
    document.getElementById('adv-pct').textContent = pct + '%';
    document.getElementById('adv-bar').style.width = pct + '%';

    const rows = sessions.map((s,i)=>{
      const isCurrent = i === firstNotDoneIdx;
      const isDone = !!done[i];
      const icon = isDone
        ? '<svg viewBox="0 0 24 24" fill="none"><path d="M5 13l4 4L19 7" stroke="#E3CFA0" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>'
        : (s.type==='live' ? '🎥' : '▶');
      const statusHtml = isDone ? '<div class="lr-status done">Completed</div>'
        : isCurrent ? `<div class="lr-status start" style="cursor:pointer;" onclick="AdvancedProgramsView.completeSession(${i})">Start course</div>`
        : '<div class="lr-status locked">🔒 Locked</div>';
      const pctCell = isDone ? '100%' : (isCurrent ? '0%' : '—');
      return `<div class="list-row ${isCurrent?'current':''}">
        <div class="lr-title"><div class="lr-icon">${icon}</div><div class="lr-text"><b>${(i+1)}. ${esc(s.name)}</b><a href="#" onclick="event.preventDefault();">${esc(s.time)}</a></div></div>
        <div class="lr-pct">${pctCell}</div><div class="lr-date">${isDone?todayLabel():'—'}</div>${statusHtml}
      </div>`;
    }).join('') || '<p style="color:var(--ink-400); font-size:12.5px;">No sessions in this program yet.</p>';
    document.getElementById('adv-sessions-rows').innerHTML = rows;

    document.getElementById('adv-resume-title').textContent = currentTitle;
    const btn = document.getElementById('adv-resume-btn');
    if(allDone || total===0){
      document.getElementById('adv-resume-sub').textContent = total ? 'All sessions complete' : 'No sessions yet';
      btn.textContent = 'COMPLETE ✓'; btn.disabled = true;
    } else {
      document.getElementById('adv-resume-sub').textContent = sessions[firstNotDoneIdx].name;
      btn.textContent = 'NEXT SESSION'; btn.disabled = false;
    }
  }

  async function completeSession(i){
    if(!currentTitle) return;
    const sessions = sessionsFor(currentTitle);
    const progress = await getProgress();
    const done = (progress[currentTitle]||sessions.map(()=>false)).slice();
    done[i] = true;
    await setProgramProgress(currentTitle, done);
    await renderSessions();
    App.toast('✓ Marked complete — next session unlocked');
  }

  function advanceCurrent(){
    if(!currentTitle) return;
    const sessions = sessionsFor(currentTitle);
    getProgress().then(progress=>{
      const done = progress[currentTitle] || sessions.map(()=>false);
      const idx = done.findIndex(d=>!d);
      if(idx === -1){ App.stub('This program is already complete'); return; }
      completeSession(idx);
    });
  }

  return { renderProgramList, backToPrograms, openProgram, completeSession, advanceCurrent };
})();
AdvancedProgramsView.renderProgramList();

