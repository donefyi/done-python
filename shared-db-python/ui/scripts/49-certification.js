/* =====================================================================
   CERTIFICATION — controls the "Go to Verification" access gate
   ===================================================================== */
window.Certification = (function(){
  let hasAccess = true; // Supervisor and above — simulated for this demo session

  function setVerificationAccess(val){
    hasAccess = val;
    Store.set('verification_access', val);
    renderCta();
    App.stub(val ? '"Go to Verification" now visible on Certification' : '"Go to Verification" hidden — matches a User / Online User session');
  }
  function renderCta(){
    const cta = document.getElementById('cert-verify-cta');
    if(cta) cta.style.display = hasAccess ? 'block' : 'none';
  }
  async function loadAccess(){
    const saved = await Store.get('verification_access');
    if(saved !== null && saved !== undefined) hasAccess = saved;
    const toggle = document.getElementById('verification-access-toggle');
    if(toggle) toggle.checked = hasAccess;
    renderCta();
  }
  loadAccess();

  // ---------------------------------------------------------------------
  // Instant Quiz → training record. Every finished Instant Quiz attempt
  // shows up here in the "Full process record" exactly like a course or
  // an evaluation — it's a real, dated, scored piece of training history,
  // not a separate disconnected feature.
  // ---------------------------------------------------------------------
  function formatRecordDate(iso){
    const d = new Date(iso);
    return isNaN(d) ? '' : d.toLocaleDateString('en-US', {month:'short', day:'numeric', year:'numeric'});
  }
  function esc(s){ return (s||'').replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;'); }
  function trainingRowHtml(entry){
    const passed = entry.score >= 70; // same default pass bar used across the app's quizzes
    return `<div class="cert-list-row" data-iqc="${entry.id}">
      <div class="lr-title"><div class="lr-icon">⚡</div><div class="lr-text"><b>${esc(entry.title)}</b><span>Instant Quiz</span></div></div>
      <div class="lr-pct">${entry.score}%</div><div class="lr-pct">—</div><div class="lr-date">${formatRecordDate(entry.date)}</div><div class="lr-date">No expiry</div>
      <div><span class="lr-status ${passed?'done':'progress'}"><span class="d"></span>${passed?'Completed':'Needs retake'}</span></div><div class="lr-action">${entry.correctCount}/${entry.total}</div>
    </div>`;
  }
  function addInstantQuizRecord(entry){
    const headerRow = document.querySelector('.cert-list-card .list-headers');
    if(headerRow) headerRow.insertAdjacentHTML('afterend', trainingRowHtml(entry));
  }
  async function loadInstantQuizRecords(){
    const saved = await Store.get('instant_quiz_completions');
    if(saved && saved.length) saved.slice().reverse().forEach(entry=> addInstantQuizRecord(entry));
  }
  loadInstantQuizRecords();

  return { setVerificationAccess, addInstantQuizRecord };
})();

