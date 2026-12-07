/* =====================================================================
   ONBOARDING BUILDER — Settings / Upload Central admin CRUD that feeds
   the front-end Onboarding.renderOverview(). Every add/remove here
   calls straight into the Onboarding module so both stay in sync.
   ===================================================================== */
window.OnboardingBuilder = (function(){
  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  function render(){
    const mount = document.getElementById('onbb-programs-list');
    if(!mount || !window.Onboarding) return;
    const programs = Onboarding.getPrograms();
    mount.innerHTML = programs.map(p => `
      <div class="card" style="padding:20px 22px; margin-bottom:14px;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
          <h4 style="margin:0; font-family:var(--font-display,'Fraunces',serif); font-weight:500; color:var(--navy-950);">${esc(p.title)}</h4>
          <div style="display:flex; gap:8px;">
            <button class="tp-mini-btn" onclick="OnboardingBuilder.toggleAddItem('${p.id}')">+ Add item</button>
            <button class="tp-mini-btn danger" onclick="OnboardingBuilder.removeProgram('${p.id}')">🗑 Remove program</button>
          </div>
        </div>
        <div class="rtable-wrap">
          <table class="rtable">
            <thead><tr><th>Item</th><th>Duration</th><th>Verification</th><th>Complete within</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              ${p.items.map(it => `<tr>
                <td>${esc(it.title)}</td><td>${esc(it.duration)}</td>
                <td>${it.verifyType==='quiz' ? `<span class="si-mq-link" onclick="OnboardingBuilder.manageQuiz('${p.id}','${it.id}')">✎ Quiz</span>` : it.verifyType==='qr' ? `<span title="${esc(it.qrNote||'Scan to verify')}">▦ QR${it.qrNote ? ' — '+esc(it.qrNote) : ''}</span>` : '—'}</td>
                <td>${it.dueDays!=null ? it.dueDays+' day(s) — '+Onboarding.computeDueDate(it.dueDays) : '—'}</td>
                <td><span class="set-status-pill ${it.status==='done'?'ok':it.status==='pending'?'warn':'neutral'}">${it.status}</span></td>
                <td><div class="row-actions"><div class="ra-mini danger" onclick="OnboardingBuilder.removeItem('${p.id}','${it.id}')">🗑</div></div></td>
              </tr>`).join('') || '<tr><td colspan="6" style="text-align:center; color:var(--ink-400); padding:14px;">No items yet.</td></tr>'}
            </tbody>
          </table>
        </div>
        <div class="hb-add-form" id="onbb-add-${p.id}">
          <div style="display:flex; gap:10px; flex-wrap:wrap; align-items:flex-end; margin-top:14px;">
            <div><span class="tp-field-label">Item title</span><input class="tp-field-input" type="text" id="onbb-title-${p.id}" placeholder="e.g. Kitchen safety walkthrough"></div>
            <div><span class="tp-field-label">Duration</span><input class="tp-field-input" type="text" id="onbb-duration-${p.id}" placeholder="e.g. 10 minutes" style="max-width:140px;"></div>
            <div><span class="tp-field-label">Complete within (days)</span><input class="tp-field-input" type="number" min="1" id="onbb-days-${p.id}" placeholder="e.g. 10" style="max-width:150px;"></div>
          </div>
          <div style="margin-top:14px;">
            <span class="tp-field-label" style="display:block; margin-bottom:6px;">Verification</span>
            <div style="display:flex; gap:16px; font-size:12.5px; margin-bottom:10px;">
              <label><input type="radio" name="onbb-verify-${p.id}" value="none" checked onchange="OnboardingBuilder.setVerifyType('${p.id}','none')"> None</label>
              <label><input type="radio" name="onbb-verify-${p.id}" value="quiz" onchange="OnboardingBuilder.setVerifyType('${p.id}','quiz')"> Includes a quiz</label>
              <label><input type="radio" name="onbb-verify-${p.id}" value="qr" onchange="OnboardingBuilder.setVerifyType('${p.id}','qr')"> QR code verification</label>
            </div>
            <div id="onbb-qrnote-wrap-${p.id}" style="display:none; margin-bottom:10px;">
              <span class="tp-field-label">Note (shown when the QR is scanned — e.g. what to record)</span>
              <input class="tp-field-input" type="text" id="onbb-qrnote-${p.id}" placeholder="e.g. Uniform issued — record size &amp; style" style="max-width:360px;">
            </div>
          </div>
          <button class="tp-save-btn" style="width:auto; padding:11px 20px;" onclick="OnboardingBuilder.saveItem('${p.id}')">Save item</button>
        </div>
      </div>`).join('') || '<div class="card" style="padding:24px; text-align:center; color:var(--ink-400); font-size:12.5px;">No programs yet — create your first one above.</div>';
  }

  function setVerifyType(programId, type){
    const wrap = document.getElementById('onbb-qrnote-wrap-'+programId);
    if(wrap) wrap.style.display = type==='qr' ? '' : 'none';
  }

  // Drive-style inline create — no browser prompt() (those are silently
  // blocked in the sandboxed preview, which is why "+ Add program" looked
  // broken before).
  function startNewProgram(){
    const wrap = document.getElementById('onbb-new-program-wrap');
    if(wrap.style.display === 'flex') return;
    wrap.style.display = 'flex';
    const input = document.getElementById('onbb-new-program-input');
    input.value = '';
    input.focus();
  }
  function confirmNewProgram(){
    const input = document.getElementById('onbb-new-program-input');
    const title = input ? input.value.trim() : '';
    if(!title){ App.stub('Give the program a name first'); return; }
    Onboarding.addProgram(title);
    render();
    document.getElementById('onbb-new-program-wrap').style.display = 'none';
    App.stub('"'+title+'" added — now add items to it');
  }
  function cancelNewProgram(){
    document.getElementById('onbb-new-program-wrap').style.display = 'none';
  }

  function removeProgram(id){
    const p = Onboarding.removeProgram(id);
    render();
    if(p) DeleteLog.softDelete('Onboarding Checklist — program', p.title, p.items.length+' item(s)', ()=>{
      Onboarding.getPrograms().push(p); Onboarding.persist(); Onboarding.renderOverview(); render();
    });
  }

  function toggleAddItem(programId){
    const el = document.getElementById('onbb-add-'+programId);
    if(el) el.classList.toggle('open');
  }

  function saveItem(programId){
    const title = document.getElementById('onbb-title-'+programId).value.trim();
    if(!title){ App.stub('Give the item a title first'); return; }
    const duration = document.getElementById('onbb-duration-'+programId).value.trim() || 'Not started';
    const daysRaw = document.getElementById('onbb-days-'+programId).value.trim();
    const dueDays = daysRaw ? parseInt(daysRaw, 10) : null;
    const verifyType = (document.querySelector('input[name="onbb-verify-'+programId+'"]:checked') || {}).value || 'none';
    const qrNote = verifyType==='qr' ? document.getElementById('onbb-qrnote-'+programId).value.trim() : '';
    Onboarding.addItem(programId, { title, duration, dueDays, verifyType, qrNote });
    render();
    App.stub('"'+title+'" added — live in Training now');
  }

  function removeItem(programId, itemId){
    const item = Onboarding.removeItem(programId, itemId);
    render();
    if(item) DeleteLog.softDelete('Onboarding Checklist — item', item.title, item.duration, ()=>{
      const p = Onboarding.getPrograms().find(x=>x.id===programId);
      if(p) p.items.push(item);
      Onboarding.persist(); Onboarding.renderOverview(); render();
    });
  }

  // Same real editor every other session type uses — Question Builder,
  // keyed the same way (session_questions_<name>), so "edit this quiz"
  // means the same thing everywhere on the platform.
  function manageQuiz(programId, itemId){
    const p = Onboarding.getPrograms().find(x=>x.id===programId);
    const it = p ? p.items.find(x=>x.id===itemId) : null;
    if(!it) return;
    const catEl = document.querySelector('#view-settings .cat-item[data-cat="upload"]');
    if(catEl) Settings.selectCategory(catEl, 'upload');
    Settings.switchSub('questionbuilder');
    QuestionBuilder.open('Onboarding — ' + it.title);
  }

  return { render, startNewProgram, confirmNewProgram, cancelNewProgram, removeProgram, toggleAddItem, setVerifyType, saveItem, removeItem, manageQuiz };
})();

