window.OrientSessions = (function(){
  let editingSessionId = null, editingPoolNs = null;
  let uploadedVideoFile = null; // retained in memory so Question Builder's AI can extract frames from it if there's no description text
  const DRAFT_KEY = 'orient_session_draft';
  let draftTimer = null;

  // Autosaves the in-progress form (title + description) a moment after
  // typing stops — protects work that hasn't been explicitly saved yet.
  // Never runs while editing an existing session, so it can't clobber
  // real saved content with a half-finished edit.
  function autosaveDraft(){
    if(editingSessionId) return;
    clearTimeout(draftTimer);
    draftTimer = setTimeout(()=>{
      const title = (document.getElementById('os-title').value || '');
      const desc = (document.getElementById('os-desc').value || '');
      if(!title.trim() && !desc.trim()){ Store.set(DRAFT_KEY, null); return; }
      Store.set(DRAFT_KEY, { title, desc, ts: Date.now() });
    }, 600);
  }

  async function restoreDraftIfAny(){
    if(editingSessionId) return;
    const draft = await Store.get(DRAFT_KEY);
    const titleEl = document.getElementById('os-title'), descEl = document.getElementById('os-desc');
    if(draft && (draft.title || draft.desc) && titleEl && !titleEl.value.trim() && !descEl.value.trim()){
      titleEl.value = draft.title || '';
      descEl.value = draft.desc || '';
      App.stub('Restored your unsaved session draft');
    }
  }

  function fillProgramSelect(){
    const sel = document.getElementById('os-program');
    if(!sel || sel.dataset.filled) return;
    const opts = (window.OrientPrograms && OrientPrograms._programs) ? OrientPrograms._programs() : [];
    sel.innerHTML = opts.map(p=>`<option>${p}</option>`).join('') || '<option>Welcome to Done! Orientation Program</option>';
    sel.dataset.filled = '1';
  }
  fillProgramSelect();
  restoreDraftIfAny();

  function setVideoSource(mode){
    const label = document.getElementById('os-video-drop-label');
    label.textContent = mode === 'record' ? 'Click to start recording' : 'Drop file here or click to upload';
  }

  function handleVideoUpload(evt){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    uploadedVideoFile = file;
    showVideoPreview(file);
  }

  function showVideoPreview(file){
    const drop = document.getElementById('os-video-drop');
    drop.classList.add('has-file');
    document.getElementById('os-video-drop-ic').style.display = 'none';
    document.getElementById('os-video-drop-label').style.display = 'none';
    document.getElementById('os-video-scope-note').style.display = 'block';
    const preview = document.getElementById('os-video-preview');
    const url = URL.createObjectURL(file);
    preview.innerHTML = `
      <div class="ovp-name">✓ ${escName(file.name)}</div>
      <video controls src="${url}" onclick="event.stopPropagation()"></video>
      <span class="ovp-change" onclick="event.stopPropagation(); document.getElementById('os-video-file').click();">Choose a different video</span>`;
    preview.style.display = 'block';
  }

  function clearVideoPreview(){
    const drop = document.getElementById('os-video-drop');
    if(!drop) return;
    drop.classList.remove('has-file');
    document.getElementById('os-video-drop-ic').style.display = '';
    document.getElementById('os-video-drop-label').style.display = '';
    document.getElementById('os-video-scope-note').style.display = 'none';
    document.getElementById('os-video-preview').innerHTML = '';
    document.getElementById('os-video-preview').style.display = 'none';
  }

  function escName(s){ return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  // Clicking the drop zone itself (not the video or its controls) opens
  // the file picker — but only when there's nothing playable there yet.
  function videoDropClick(evt){
    if(document.getElementById('os-video-drop').classList.contains('has-file')) return;
    document.getElementById('os-video-file').click();
  }

  function handleResourceUpload(evt, targetInputId){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    document.getElementById(targetInputId).value = file.name;
  }

  // Opened from any session name anywhere on the platform (session
  // libraries, Program Session Manager) — this one form is the shared
  // editor for every pool, so "edit this session" means the same thing
  // everywhere, and the change is visible instantly wherever that
  // session is referenced, since pools store it by the same object.
  async function openForEdit(sessionId, poolNs){
    const poolObj = window[poolNs];
    const s = poolObj && poolObj.allSessions ? poolObj.allSessions().find(x=>x.id===sessionId) : null;
    if(!s){ App.stub('Session not found'); return; }
    editingSessionId = sessionId;
    editingPoolNs = poolNs;

    const catEl = document.querySelector('#view-settings .cat-item[data-cat="upload"]');
    if(catEl) Settings.selectCategory(catEl, 'upload');
    Settings.switchSub('orientsessions');

    // The lightweight list row never carries the full description or
    // video link — those live in the persisted full-session record,
    // keyed by this session's real id. Fetch that first.
    const full = (poolObj.getFullSession) ? await poolObj.getFullSession(sessionId) : null;

    document.getElementById('os-reference').value = s.ref || '';
    document.getElementById('os-title').value = s.name || '';
    document.getElementById('os-desc').value = (full && full.desc) || '';
    document.getElementById('os-duration').value = s.time || '00 : 05';
    document.getElementById('os-videolink').value = (full && full.videoLink) || '';
    document.getElementById('os-type-quiz').checked = s.type !== 'live';
    document.getElementById('os-type-live').checked = s.type === 'live';

    clearVideoPreview();
    if(SessionVideoRegistry[sessionId]){
      uploadedVideoFile = SessionVideoRegistry[sessionId];
      showVideoPreview(uploadedVideoFile);
    }

    document.getElementById('os-create-anchor').textContent = 'Editing session: ' + s.name;
    const saveBtn = document.getElementById('os-save-btn');
    if(saveBtn) saveBtn.textContent = 'Save changes';
    const progField = document.getElementById('os-program-field');
    if(progField) progField.style.display = poolNs === 'SessionsInventory' ? '' : 'none';

    document.getElementById('os-create-anchor').scrollIntoView({behavior:'smooth', block:'start'});
    setTimeout(()=>document.getElementById('os-title').focus(), 400);
  }

  function save(){
    const title = document.getElementById('os-title').value.trim();
    const desc = document.getElementById('os-desc').value.trim();
    if(!title || !desc){
      App.stub('Session title and Description & Learning Objectives are required');
      return;
    }
    const type = document.getElementById('os-type-live').checked ? 'live' : 'quiz';

    if(editingSessionId){
      const poolObj = window[editingPoolNs];
      const s = poolObj && poolObj.allSessions ? poolObj.allSessions().find(x=>x.id===editingSessionId) : null;
      if(uploadedVideoFile) SessionVideoRegistry[editingSessionId] = uploadedVideoFile;
      const editedSession = {
        reference: document.getElementById('os-reference').value.trim(),
        title, desc, type,
        program: s ? s.program : '',
        duration: document.getElementById('os-duration').value,
        showAnswerOnFail: document.getElementById('os-showanswer').value,
        videoLink: document.getElementById('os-videolink').value.trim(),
        date: new Date().toISOString().slice(0,10)
      };
      if(s){
        s.name = title;
        s.type = type;
        s.time = document.getElementById('os-duration').value;
        s.videoLink = document.getElementById('os-videolink').value.trim();
        s.video = !!editedSession.videoLink || !!SessionVideoRegistry[editingSessionId];
        s.ref = document.getElementById('os-reference').value.trim();
        if(poolObj.render) poolObj.render();
      }
      if(poolObj && poolObj.updateFullSession) poolObj.updateFullSession(editingSessionId, editedSession);
      if(window.ProgramSessionManager) ProgramSessionManager.render();
      App.stub('"' + title + '" updated — reflected everywhere this session is used');
      cancel();
      return;
    }

    const session = {
      reference: document.getElementById('os-reference').value.trim(),
      title, desc, type,
      program: document.getElementById('os-program').value,
      duration: document.getElementById('os-duration').value,
      showAnswerOnFail: document.getElementById('os-showanswer').value,
      videoLink: document.getElementById('os-videolink').value.trim(),
      date: new Date().toISOString().slice(0,10)
    };
    Store.append('orient_sessions_created', session, 50);
    const newId = window.SessionsInventory ? SessionsInventory.addCreatedSession(session) : null;
    const videoForQuiz = uploadedVideoFile; // capture before cancel() clears it below
    if(videoForQuiz && newId){
      SessionVideoRegistry[newId] = videoForQuiz;
      const row = window.SessionsInventory ? SessionsInventory.allSessions().find(x=>x.id===newId) : null;
      if(row){ row.video = true; SessionsInventory.render(); }
    }
    cancel();
    if(type === 'live'){
      App.switchView('verification');
      App.stub('Session "' + title + '" saved — set up Live Verification');
    } else if(videoForQuiz || session.videoLink){
      // Already has a video attached — no need to ask, go straight to the quiz.
      Settings.switchSub('questionbuilder');
      QuestionBuilder.open(title, desc, videoForQuiz, 'SessionsInventory', newId, session.videoLink || '');
      App.stub('Session "' + title + '" saved — add your questions below');
    } else {
      SessionVideoStep.open({ title, desc, videoFile: videoForQuiz, ns:'SessionsInventory', id:newId });
    }
  }

  function cancel(){
    editingSessionId = null;
    editingPoolNs = null;
    uploadedVideoFile = null;
    document.getElementById('os-create-anchor').textContent = 'Create a New Session';
    const saveBtn = document.getElementById('os-save-btn');
    if(saveBtn) saveBtn.textContent = 'Save and Add Questions Now';
    const progField = document.getElementById('os-program-field');
    if(progField) progField.style.display = '';
    ['os-reference','os-title','os-desc','os-duration','os-videolink'].forEach(id=>{
      const el = document.getElementById(id);
      if(el) el.value = id === 'os-duration' ? '00 : 05' : '';
    });
    clearVideoPreview();
    ['os-pdf1-name','os-audio-name','os-slidespdf-name'].forEach(id=>{ const el = document.getElementById(id); if(el) el.value=''; });
    Store.set(DRAFT_KEY, null);
  }

  return { setVideoSource, handleVideoUpload, handleResourceUpload, openForEdit, save, cancel, autosaveDraft, videoDropClick };
})();

