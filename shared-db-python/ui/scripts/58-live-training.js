window.LiveTraining = (function(){
  const root = () => document.getElementById('view-livetraining');
  const academySession = document.getElementById('done-logout');
  const endpoint = academySession?.dataset.liveTrainingUrl;
  const apiUrl = params => Object.assign(new URL(endpoint, location.href), {search: new URLSearchParams(params).toString()});
  async function request(params, body) {
    const response = await fetch(apiUrl(params), body ? {
      method: 'POST', body, headers: {'X-CSRFToken': academySession.elements.csrfmiddlewaretoken.value},
    } : {});
    if (response.redirected) throw new Error('Refresh the Academy page to sign in again.');
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Live Training is unavailable.');
    return data;
  }
  let locationDate = '';
  let agendaMode = false;
  let catalogue;
  let recordingSession;
  const assessmentSlots = ['pre', 'live', 'post'];

  function fillSelect(select, choices, placeholder) {
    const options = choices.map(([id, label]) => new Option(label, id));
    select.replaceChildren(...(placeholder ? [new Option(placeholder, '')] : []), ...options);
  }

  function showAudience() {
    const choice = root().querySelector('.invite-chip.active')?.dataset.invite;
    root().querySelectorAll('[data-live-audience]').forEach(label => {
      label.hidden = label.dataset.liveAudience !== choice;
    });
  }

  async function loadCatalogue() {
    if (catalogue) return;
    const result = await request({mode: 'catalogue'});
    if (!result.canSchedule) throw new Error('You do not have permission to schedule sessions.');
    catalogue = result;
    fillSelect(root().querySelector('#lt-source-picker'), result.sources, 'Start blank');
    for (const key of assessmentSlots) {
      const select = root().querySelector('#' + key + '-quiz-select');
      fillSelect(select, result.assessmentSources[key], 'Select a live training...');
    }
    for (const [mode, field] of [['Department', 'departments'], ['Group', 'groups'], ['Individual', 'people']]) {
      fillSelect(root().querySelector('[data-live-audience="' + mode + '"] select'), result[field],
        mode === 'Individual' ? '' : 'Select…');
    }
    showAudience();
    fillSelect(root().querySelector('[data-live-group-members]'), result.people);
  }

  async function saveGroup(button) {
    const panel = button.closest('details');
    const body = new FormData();
    body.set('action', 'group');
    body.set('name', panel.querySelector('[data-live-group-name]').value);
    for (const option of panel.querySelector('[data-live-group-members]').selectedOptions) {
      body.append('individual', option.value);
    }
    button.disabled = true;
    try {
      const result = await request({}, body);
      const refreshed = await request({mode: 'catalogue'});
      const select = root().querySelector('[data-live-audience="Group"] select');
      fillSelect(select, refreshed.groups, 'Select a group');
      select.value = result.id;
      panel.querySelector('[data-live-group-name]').value = '';
      panel.querySelector('[data-live-group-members]').selectedIndex = -1;
      panel.open = false;
    } catch (error) {
      App.stub(error.message);
    } finally {
      button.disabled = false;
    }
  }

  let detailsRequest = 0;
  function switchView(el, name){
    detailsRequest++;
    root().querySelectorAll('.lt-tab').forEach(x=>x.classList.remove('active'));
    el.classList.add('active');
    root().querySelectorAll('.lt-view').forEach(x=>x.classList.remove('active'));
    document.getElementById('lt-view-'+name).classList.add('active');
    if(name === 'sessionslist' && window.LiveSessionsList) LiveSessionsList.refresh();
    if(name === 'calendar') renderCalendar();
    if(name === 'briefing') renderBriefingList().catch(error => App.stub(error.message));
    if(name === 'instantquiz' && endpoint && window.InstantQuiz) InstantQuiz.loadLibrary();
    if(name === 'create' && endpoint) loadCatalogue().catch(error => App.stub(error.message));
  }

  root().querySelectorAll('.loc-chip').forEach(c=>{
    c.addEventListener('click', ()=>{
      root().querySelectorAll('.loc-chip').forEach(x=>x.classList.remove('active'));
      c.classList.add('active');
      const isVirtual = c.dataset.loc === 'Virtual';
      root().querySelector('#in-location').placeholder = isVirtual ? 'Meeting link' : 'Room, address, or meeting link';
    });
  });
  root().querySelectorAll('.invite-chip').forEach(c=>{
    c.addEventListener('click', ()=>{
      root().querySelectorAll('.invite-chip').forEach(x=>x.classList.remove('active'));
      c.classList.add('active');
      if (endpoint) showAudience();
    });
  });

  function renderPreviewAssessments(){
    const pre = root().querySelector('#tog-pre').checked;
    const live = root().querySelector('#tog-live').checked;
    const post = root().querySelector('#tog-post').checked;
    let html = '';
    if(pre) html += '<span class="ib-tag">📥 Pre-course assessment</span>';
    if(live) html += '<span class="ib-tag">🎯 Live quiz</span>';
    html += post ? '<span class="ib-tag">📤 Post-course assessment</span>' : '<span class="ib-tag star">⭐ Star rating &amp; comment</span>';
    root().querySelector('#pv-assess').innerHTML = html;
  }
  function updatePostFallback(){
    const on = root().querySelector('#tog-post').checked;
    root().querySelector('#post-select').style.display = on ? 'block' : 'none';
    root().querySelector('#post-fallback').style.display = on ? 'none' : 'flex';
    renderPreviewAssessments();
  }
  root().querySelector('#tog-post').addEventListener('change', updatePostFallback);
  root().querySelector('#tog-pre').addEventListener('change', renderPreviewAssessments);
  root().querySelector('#tog-live').addEventListener('change', renderPreviewAssessments);

  root().querySelector('#in-title').addEventListener('input', e=>{
    root().querySelector('#pv-title').textContent = e.target.value || 'Untitled session';
  });
  root().querySelector('#in-location').addEventListener('input', e=>{
    root().querySelector('#pv-loc').textContent = e.target.value || '—';
  });
  root().querySelector('#in-duration').addEventListener('change', e=>{
    const time = root().querySelector('#in-time').value || '5:30 PM';
    root().querySelector('#pv-time').textContent = time + ' · ' + e.target.value;
  });
  root().querySelector('#tog-signout').addEventListener('change', e=>{
    root().querySelector('#pv-signout-box').style.display = e.target.checked ? 'block' : 'none';
  });

  renderPreviewAssessments();

  function open(name){
    const btn = root().querySelector('.lt-tab[data-tab="'+name+'"]');
    if(btn) switchView(btn, name);
  }
  function preview(title, location){
    open('create');
    const titleInput = root().querySelector('#in-title');
    const locInput = root().querySelector('#in-location');
    titleInput.value = title;
    locInput.value = location;
    titleInput.dispatchEvent(new Event('input', {bubbles:true}));
    locInput.dispatchEvent(new Event('input', {bubbles:true}));
    document.getElementById('app-main').scrollTo({top:0, behavior:'smooth'});
  }

  // Cross-pool "start from an existing session" picker — Live Training's
  // own sessions plus Orientation, Program, and Advanced Sessions (all
  // real title+description content), and Checklists (title only — a
  // checklist has no free-text description to reuse, just structured
  // items, so faking one would be misleading).
  let sourcePickerFilled = false;
  async function populateSourcePicker(){
    if(endpoint) return loadCatalogue().catch(error => App.stub(error.message));
    if(sourcePickerFilled) return;
    sourcePickerFilled = true;
    const sel = document.getElementById('lt-source-picker');
    const groups = [];

    const liveSessions = (await Store.get('live_sessions')) || [];
    if(liveSessions.length){
      groups.push({ label:'Live Training', opts: liveSessions.map(s=>({ value:'live:'+s.id, text:s.title })) });
    }
    if(window.SessionsInventory){
      const list = SessionsInventory.allSessions();
      if(list.length) groups.push({ label:'Orientation', opts: list.map(s=>({ value:'orient:'+s.id, text:s.name })) });
    }
    if(window.ProgramSessions){
      const list = ProgramSessions.allSessions();
      if(list.length) groups.push({ label:'Program Sessions', opts: list.map(s=>({ value:'program:'+s.id, text:s.name })) });
    }
    if(window.AdvSessions){
      const list = AdvSessions.allSessions();
      if(list.length) groups.push({ label:'Advanced Sessions', opts: list.map(s=>({ value:'advanced:'+s.id, text:s.name })) });
    }
    if(window.Checklists && Checklists.getTemplates){
      const list = Checklists.getTemplates();
      if(list.length) groups.push({ label:'Checklists (title only)', opts: list.map(t=>({ value:'checklist:'+t.id, text:t.name })) });
    }

    sel.innerHTML = '<option value="">Start blank</option>' + groups.map(g=>
      `<optgroup label="${g.label}">${g.opts.map(o=>`<option value="${o.value}">${o.text.replace(/</g,'&lt;')}</option>`).join('')}</optgroup>`
    ).join('');
  }

  async function applySourcePick(value){
    if(!value) return;
    if (endpoint) {
      const source = catalogue?.sources.find(row => row[0] === value);
      if (!source) return;
      root().querySelector('#in-title').value = source[1];
      root().querySelector('#in-title').dispatchEvent(new Event('input'));
      root().querySelector('#in-desc').value = source[2];
      return;
    }
    const [pool, id] = value.split(':');
    const titleInput = root().querySelector('#in-title');
    const descInput = root().querySelector('#in-desc');

    if(pool === 'live'){
      const sessions = (await Store.get('live_sessions')) || [];
      const s = sessions.find(x=>x.id===id);
      if(!s) return;
      titleInput.value = s.title + ' (copy)';
      descInput.value = s.desc || '';
      root().querySelector('#in-location').value = s.location || '';
      root().querySelector('#in-duration').value = s.duration || '45 minutes';
      App.stub('Loaded "' + s.title + '" — adjust date and time for the new session');
    } else if(pool === 'orient' || pool === 'program' || pool === 'advanced'){
      const ns = pool === 'orient' ? 'SessionsInventory' : pool === 'program' ? 'ProgramSessions' : 'AdvSessions';
      const poolObj = window[ns];
      const row = poolObj.allSessions().find(x=>x.id===id);
      const full = poolObj.getFullSession ? await poolObj.getFullSession(id) : null;
      if(!row) return;
      titleInput.value = row.name;
      descInput.value = (full && full.desc) || '';
      App.stub('Loaded "' + row.name + '" from ' + ns.replace(/([A-Z])/g,' $1').trim());
    } else if(pool === 'checklist'){
      const list = Checklists.getTemplates ? Checklists.getTemplates() : [];
      const t = list.find(x=>x.id===id);
      if(!t) return;
      titleInput.value = t.name;
      const itemCount = (t.items||[]).length;
      descInput.value = `Walkthrough of the ${t.name} — covers ${itemCount} step${itemCount===1?'':'s'}${t.department ? ' for the ' + t.department + ' team' : ''}. Add specifics here, or use AI Assist once this is filled in.`;
      App.stub('Loaded "' + t.name + '" — checklists have no description to reuse, so this is just a starting point');
    }
    titleInput.dispatchEvent(new Event('input', {bubbles:true}));
  }

  function renderAgendaItem(s){
    const d = new Date(s.date + 'T00:00:00');
    const month = isNaN(d) ? '—' : d.toLocaleString('en-US', {month:'short'});
    const day = isNaN(d) ? '—' : d.getDate();
    return `<div class="agenda-item" onclick="LiveTraining.preview('${s.title.replace(/'/g,"\\'")}','${s.location.replace(/'/g,"\\'")}')">
      <div class="agenda-date-chip"><span class="m">${month}</span><span class="d">${day}</span></div>
      <div class="agenda-body"><b>${s.title}</b><span>${s.time || ''} · ${s.location}</span><div class="agenda-stats"><span class="agenda-stat qr">QR ready</span></div></div>
    </div>`;
  }

  async function scheduleSession(){
    const title = root().querySelector('#in-title').value.trim();
    const desc = root().querySelector('#in-desc').value.trim();
    const date = root().querySelector('#in-date').value;
    const time = root().querySelector('#in-time').value;
    const duration = root().querySelector('#in-duration').value;
    const locType = root().querySelector('.loc-chip.active')?.dataset.loc || 'In person';
    const location = root().querySelector('#in-location').value.trim();
    const status = root().querySelector('[data-schedule-status]');
    if(!title || !date || !time){ status.textContent = 'Enter a title, date and start time.'; return; }
    if(endpoint){
      const button = root().querySelector('.schedule-btn');
      if (button.disabled) return;
      button.disabled = true;
      const body = new FormData();
      for (const [key, value] of Object.entries({title, description:desc, date, time, duration, location, location_type:locType,
        recording: root().querySelector('#tog-record').checked ? createRecordMode : 'off',
        audience: root().querySelector('.invite-chip.active')?.dataset.invite || 'Everyone'})) body.set(key, value);
      body.set('ai_generated', root().querySelector('#in-ai-used').value || '0');
      if (root().querySelector('#tog-signout').checked) body.set('signout', '1');
      for (const key of assessmentSlots) {
        if (!root().querySelector('#tog-' + key).checked) continue;
        const select = root().querySelector('#' + key + '-quiz-select');
        const quiz = select.parentElement.querySelector('[data-generated-quiz]')?.dataset.generatedQuiz || select.value;
        if (!quiz) {
          button.disabled = false;
          status.textContent = 'Select a live training or use AI Assist for each enabled assessment.';
          return;
        }
        body.set(key, quiz);
      }
      for (const [mode, field] of [['Department', 'department'], ['Group', 'group'], ['Individual', 'individual']]) {
        if (body.get('audience') !== mode) continue;
        for (const option of root().querySelector('[data-live-audience="' + mode + '"] select').selectedOptions) {
          if (option.value) body.append(field, option.value);
        }
      }
      for (const input of root().querySelectorAll('[data-live-pdf]')) {
        if (input.files[0]) body.append('attachment', input.files[0]);
      }
      try {
        status.textContent = 'Scheduling session…';
        const saved = await request({}, body);
        status.textContent = 'The session will appear on the calendar for invited users.';
        root().querySelectorAll('[data-generated-quiz]').forEach(button => button.click());
        catalogue = null;
        year = Number(date.slice(0, 4));
        monthIdx = Number(date.slice(5, 7)) - 1;
        root().querySelector('#in-ai-used').value = '0';
        open('calendar');
        App.toast(saved.warning ? esc(saved.warning) : 'Session scheduled: ' + esc(title));
      } catch (error) {
        status.textContent = error.message;
      } finally {
        button.disabled = false;
      }
      return;
    }

    const aiFlag = document.getElementById('in-ai-used');
    const entry = {
      id: 'lts-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2,6),
      title, desc, date, time, duration, locationType: locType, location: location || 'TBD',
      preQuizId: root().querySelector('#tog-pre').checked ? root().querySelector('#pre-quiz-select').value : null,
      liveQuizId: root().querySelector('#tog-live').checked ? root().querySelector('#live-quiz-select').value : null,
      postQuizId: root().querySelector('#tog-post').checked ? root().querySelector('#post-quiz-select').value : null,
      aiGenerated: !!(aiFlag && aiFlag.value === '1'),
      scheduledAt: Date.now(),
    };
    await Store.append('live_sessions', entry);
    document.getElementById('lt-agenda-list').insertAdjacentHTML('afterbegin', renderAgendaItem(entry));
    if(aiFlag) aiFlag.value = '0';
    if(window.LiveSessionsList) LiveSessionsList.refresh();
    App.stub('Session scheduled: ' + title);
    open('calendar');
  }

  async function loadPersistedAgenda(){
    if(endpoint) return;
    const sessions = await Store.get('live_sessions');
    if(!sessions || !sessions.length) return;
    const list = document.getElementById('lt-agenda-list');
    sessions.slice().reverse().forEach(s=> list.insertAdjacentHTML('afterbegin', renderAgendaItem(s)));
  }
  loadPersistedAgenda();

  /* =========================================================
     RECORDING — real getUserMedia + MediaRecorder capture.
     Requires a secure context (HTTPS or localhost); browsers
     block camera/mic on pages opened directly from disk.
     ========================================================= */
  let createRecordMode = 'video';
  function toggleRecordOption(){
    const on = document.getElementById('tog-record').checked;
    document.getElementById('rec-mode-select').style.display = on ? 'block' : 'none';
  }
  function setRecordMode(el, mode){
    document.querySelectorAll('#rec-mode-select .rec-chip').forEach(c=>c.classList.remove('active'));
    el.classList.add('active');
    createRecordMode = mode;
  }

  let roomMode = 'video';
  let mediaStream = null;
  let recorders = [];
  let recordedChunks = {};
  let recordedBlobs = {};
  let timerInterval = null;
  let recordSeconds = 0;
  let stoppedCount = 0;

  function isRecordingSupported(){
    return !!(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
  }
  function modeLabel(m){ return m==='audio' ? 'Audio only' : m==='both' ? 'Audio + Video (2 files)' : 'Video'; }
  function fmtDuration(s){ const m=Math.floor(s/60), r=s%60; return String(m).padStart(2,'0')+':'+String(r).padStart(2,'0'); }
  function fmtSize(bytes){ if(!bytes) return '0 KB'; if(bytes<1024*1024) return Math.round(bytes/1024)+' KB'; return (bytes/1024/1024).toFixed(1)+' MB'; }
  function pickMime(kind){
    const candidates = kind==='video' ? ['video/webm;codecs=vp9,opus','video/webm'] : ['audio/webm;codecs=opus','audio/webm'];
    for(const c of candidates){ if(window.MediaRecorder && MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(c)) return c; }
    return undefined;
  }

  function openRoom(mode = createRecordMode){
    document.querySelectorAll('#view-livetraining .lt-view').forEach(v=>v.classList.remove('active'));
    document.getElementById('lt-view-room').classList.add('active');
    roomMode = mode;
    document.querySelectorAll('#room-mode-row .rec-chip').forEach(c=> c.classList.toggle('active', c.dataset.mode===roomMode));
    document.getElementById('rec-status-mode').textContent = modeLabel(roomMode);
    document.getElementById('rec-status').innerHTML = 'Ready to record · mode: <span id="rec-status-mode">'+modeLabel(roomMode)+'</span>';
    document.getElementById('rec-results').style.display = 'none';
    recordedBlobs = {}; recordedChunks = {};
    const supported = isRecordingSupported();
    document.getElementById('rec-unavailable').style.display = supported ? 'none' : 'block';
    document.getElementById('rec-btn').disabled = !supported;
  }
  function closeRoom(){
    if(mediaStream){ stopRecording(); }
    document.getElementById('lt-view-room').classList.remove('active');
    document.getElementById('lt-view-calendar').classList.add('active');
  }
  function setRoomMode(el, mode){
    if(document.getElementById('rec-btn').classList.contains('recording')) return; // can't switch mid-recording
    document.querySelectorAll('#room-mode-row .rec-chip').forEach(c=>c.classList.remove('active'));
    el.classList.add('active');
    roomMode = mode;
    document.getElementById('rec-status').innerHTML = 'Ready to record · mode: <span id="rec-status-mode">'+modeLabel(roomMode)+'</span>';
  }

  async function toggleRecording(){
    if(document.getElementById('rec-btn').classList.contains('recording')) stopRecording();
    else await startRecording();
  }

  async function startRecording(){
    if(!isRecordingSupported()){
      document.getElementById('rec-unavailable').style.display = 'block';
      return;
    }
    try{
      mediaStream = await navigator.mediaDevices.getUserMedia({ audio:true, video: roomMode!=='audio' });
    } catch(err){
      document.getElementById('rec-status').textContent = 'Camera/mic permission was not granted — nothing recorded.';
      return;
    }
    recordedChunks = {}; recordedBlobs = {}; recorders = []; stoppedCount = 0;

    const videoEl = document.getElementById('rec-live-video');
    const placeholder = document.getElementById('rec-placeholder');
    if(roomMode !== 'audio'){
      videoEl.srcObject = mediaStream;
      videoEl.style.display = 'block';
      placeholder.style.display = 'none';
    } else {
      placeholder.querySelector('span:last-child').textContent = 'Recording audio…';
      placeholder.style.display = 'flex';
    }

    if(roomMode === 'video' || roomMode === 'both'){
      recordedChunks.video = [];
      const vr = new MediaRecorder(mediaStream, { mimeType: pickMime('video') });
      vr.ondataavailable = e=>{ if(e.data && e.data.size>0) recordedChunks.video.push(e.data); };
      vr.onstop = ()=>{ recordedBlobs.video = new Blob(recordedChunks.video, { type: vr.mimeType || 'video/webm' }); onRecorderStopped(); };
      recorders.push(vr);
    }
    if(roomMode === 'audio' || roomMode === 'both'){
      recordedChunks.audio = [];
      const audioStream = roomMode === 'both' ? new MediaStream(mediaStream.getAudioTracks()) : mediaStream;
      const ar = new MediaRecorder(audioStream, { mimeType: pickMime('audio') });
      ar.ondataavailable = e=>{ if(e.data && e.data.size>0) recordedChunks.audio.push(e.data); };
      ar.onstop = ()=>{ recordedBlobs.audio = new Blob(recordedChunks.audio, { type: ar.mimeType || 'audio/webm' }); onRecorderStopped(); };
      recorders.push(ar);
    }
    recorders.forEach(r=> r.start());

    recordSeconds = 0;
    document.getElementById('rec-timer-text').textContent = fmtDuration(0);
    timerInterval = setInterval(()=>{ recordSeconds++; document.getElementById('rec-timer-text').textContent = fmtDuration(recordSeconds); }, 1000);
    document.getElementById('rec-timer').classList.add('show');
    document.getElementById('rec-btn').classList.add('recording');
    document.getElementById('rec-btn').textContent = '⏹';
    document.getElementById('rec-status').textContent = 'Recording…';
    document.getElementById('room-mode-row').style.pointerEvents = 'none';
    document.getElementById('room-mode-row').style.opacity = '0.5';
  }

  function stopRecording(){
    clearInterval(timerInterval);
    document.getElementById('rec-timer').classList.remove('show');
    recorders.forEach(r=>{ if(r.state !== 'inactive') r.stop(); });
    if(mediaStream){ mediaStream.getTracks().forEach(t=>t.stop()); mediaStream = null; }
    document.getElementById('rec-btn').classList.remove('recording');
    document.getElementById('rec-btn').textContent = '⏺';
    document.getElementById('rec-status').textContent = recorders.length ? 'Processing…' : 'Ready to record · mode: '+modeLabel(roomMode);
    document.getElementById('rec-live-video').style.display = 'none';
    document.getElementById('rec-live-video').srcObject = null;
    document.getElementById('rec-placeholder').style.display = 'flex';
    document.getElementById('rec-placeholder').querySelector('span:last-child').textContent = 'Press record to start capturing this session';
  }

  function onRecorderStopped(){
    stoppedCount++;
    if(stoppedCount >= recorders.length) showResults();
  }
  function showResults(){
    let html = '';
    if(recordedBlobs.video){
      const url = URL.createObjectURL(recordedBlobs.video);
      html += '<div class="rec-result-item"><span class="ic">🎥</span><div class="info"><b>Video recording</b><span>'+fmtDuration(recordSeconds)+' · '+fmtSize(recordedBlobs.video.size)+'</span></div><video class="rec-playback" src="'+url+'" controls></video></div>';
    }
    if(recordedBlobs.audio){
      const url = URL.createObjectURL(recordedBlobs.audio);
      html += '<div class="rec-result-item"><span class="ic">🎤</span><div class="info"><b>Audio recording</b><span>'+fmtDuration(recordSeconds)+' · '+fmtSize(recordedBlobs.audio.size)+'</span></div><audio src="'+url+'" controls></audio></div>';
    }
    document.getElementById('rec-results-list').innerHTML = html;
    document.getElementById('rec-results').style.display = 'block';
    document.getElementById('rec-status').textContent = 'Recording complete';
    document.getElementById('room-mode-row').style.pointerEvents = '';
    document.getElementById('room-mode-row').style.opacity = '';
  }
  function discardRecording(){
    recordedBlobs = {}; recordedChunks = {};
    document.getElementById('rec-results').style.display = 'none';
    document.getElementById('rec-status').textContent = 'Ready to record · mode: '+modeLabel(roomMode);
  }
  async function saveRecording(){
    if (endpoint) {
      const button = root().querySelector('[data-live-record-action]');
      const status = root().querySelector('#rec-status');
      const body = new FormData();
      body.set('action', 'recording');
      body.set('session', recordingSession);
      for (const [kind, blob] of Object.entries(recordedBlobs)) {
        if (!blob?.size) continue;
        body.append(kind, blob, kind + (blob.type.includes('mp4') ? '.mp4' : '.webm'));
      }
      button.disabled = true;
      status.textContent = 'Uploading recording…';
      try {
        await request({}, body);
        discardRecording();
        status.textContent = 'Recording saved to this session.';
      } catch (error) {
        status.textContent = error.message;
      } finally {
        button.disabled = false;
      }
      return;
    }
    const entry = {
      id: 'rec-'+Date.now(),
      sessionTitle: document.getElementById('room-title').textContent,
      mode: roomMode,
      durationSec: recordSeconds,
      savedAt: new Date().toISOString(),
      hasVideo: !!recordedBlobs.video,
      hasAudio: !!recordedBlobs.audio,
      videoBytes: recordedBlobs.video ? recordedBlobs.video.size : 0,
      audioBytes: recordedBlobs.audio ? recordedBlobs.audio.size : 0
    };
    if(window.Store && Store.append) await Store.append('session_recordings', entry, 50);
    App.stub('Recording saved to this session\u2019s record');
    discardRecording();
  }

  const MONTHS = ['January','February','March','April','May','June','July','August','September','October','November','December'];
  const _now = new Date();
  let monthIdx = _now.getMonth();
  let year = _now.getFullYear();

  function esc(s){ return String(s==null?'':s).replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
  function todayIso(){ return new Date().toISOString().slice(0,10); }

  // Pulls real events from all three real sources — no more static, hand-picked dates.
  async function getCalendarEvents(){
    const sessions = (await Store.get('live_sessions')) || [];
    const briefings = (await Store.get('daily_briefings')) || [];
    const quizzes = (await Store.get('lt_quiz_pool')) || [];
    const events = [];
    sessions.forEach(s => { if(s.date) events.push({ date:s.date, title:s.title, type:'session', time:s.time, location:s.location }); });
    briefings.forEach(b => { if(b.date) events.push({ date:b.date, title:b.title || 'Daily Briefing', type:'briefing' }); });
    quizzes.forEach(q => { if(q.createdDate) events.push({ date:q.createdDate, title:q.name || q.title || 'Instant Quiz', type:'quiz' }); });
    return events;
  }

  function daysInMonth(y,m){ return new Date(y, m+1, 0).getDate(); }
  function firstDowMon(y,m){ return (new Date(y,m,1).getDay() + 6) % 7; } // 0=Monday, matching the Mon-first header

  function drawMonth(events, today) {
    document.getElementById('lt-cal-month').textContent = MONTHS[monthIdx] + ' ' + year;
    const numDays = daysInMonth(year, monthIdx);
    const firstDow = firstDowMon(year, monthIdx);
    const prevM = monthIdx === 0 ? 11 : monthIdx-1, prevY = monthIdx === 0 ? year-1 : year;
    const prevDays = daysInMonth(prevY, prevM);

    let html = '';
    for(let i=firstDow-1; i>=0; i--) html += `<div class="cal-day muted"><span class="dn">${prevDays-i}</span></div>`;
    for(let d=1; d<=numDays; d++){
      const iso = year+'-'+String(monthIdx+1).padStart(2,'0')+'-'+String(d).padStart(2,'0');
      const isToday = iso === today;
      const dayEvents = events.filter(e=>e.date===iso);
      const visible = dayEvents.filter(e=>e.type!=='birthday').slice(0,3);
      visible.push(...dayEvents.filter(e=>e.type==='birthday'));
      const evtHtml = visible.map(e=>{
        const statusCls = e.type==='session' ? (iso<today?'done':(isToday?'live':'upcoming')) : '';
        return e.id ? `<button type="button" class="cal-evt ${statusCls}" data-live-session="${Number(e.id)}"><span class="cal-dot session"></span>${esc(e.title)}</button>`
          : `<span class="cal-evt ${e.type}"><span class="cal-dot ${e.type}"></span>${esc(e.title)}</span>`;
      }).join('');
      html += `<div class="cal-day${isToday?' today':''}"><span class="dn">${d}</span>${evtHtml}</div>`;
    }
    const trailing = (7 - ((firstDow+numDays) % 7)) % 7;
    for(let d=1; d<=trailing; d++) html += `<div class="cal-day muted"><span class="dn">${d}</span></div>`;
    document.getElementById('lt-cal-days').innerHTML = html;
  }

  let calendarRequest = 0;
  async function renderCalendar(explicitMonth = false){
    const sequence = ++calendarRequest;
    let live;
    if(endpoint) {
      drawMonth([], locationDate || todayIso());
      const agenda = document.getElementById('lt-month-agenda');
      const sidebar = document.getElementById('lt-agenda-list');
      agenda.textContent = sidebar.textContent = 'Loading sessions…';
      document.getElementById('lt-calendar-warning').textContent = '';
      const month = () => year + '-' + String(monthIdx + 1).padStart(2, '0');
      const requested = month();
      try {
        live = await request({month: locationDate || explicitMonth ? requested : ''});
      } catch (error) {
        if (sequence === calendarRequest) agenda.textContent = sidebar.textContent = error.message;
        return;
      }
      if (sequence !== calendarRequest) return;
      if (!locationDate && !explicitMonth) {
        year = Number(live.today.slice(0,4));
        monthIdx = Number(live.today.slice(5,7)) - 1;
      } else if (requested !== month()) {
        return;
      }
      locationDate = live.today;
      root().querySelector('.lt-tab[data-tab="create"]').hidden = !live.canSchedule;
      root().querySelector('.cal-head .new-session-btn').hidden = !live.canSchedule;
      const dateInput = root().querySelector('#in-date');
      dateInput.value ||= locationDate;
      updateSessionPreview();
    }
    const events = live ? live.events : await getCalendarEvents();
    const today = live ? live.today : todayIso();
    drawMonth(events, today);

    if (live) {
      const monthAgenda = document.getElementById('lt-month-agenda');
      monthAgenda.hidden = !agendaMode;
      renderLiveAgenda(monthAgenda, [...events].sort((a,b) => a.date.localeCompare(b.date)), 'Nothing scheduled this month.');
      const recent = !live.upcoming.length && live.recent?.length;
      document.getElementById('lt-agenda-heading').textContent = recent ? 'Recent sessions' : 'Upcoming sessions';
      renderLiveAgenda(document.getElementById('lt-agenda-list'), recent ? live.recent : live.upcoming, 'Nothing scheduled yet.');
      if (live.unavailable?.length) {
        document.getElementById('lt-calendar-warning').textContent = 'Unavailable: ' + live.unavailable.join(', ');
      }
      return;
    }
    // Real agenda — every real, real-dated event from today onward, soonest first.
    const upcoming = events.filter(e=>e.date>=today).sort((a,b)=>a.date.localeCompare(b.date)).slice(0,8);
    document.getElementById('lt-agenda-list').innerHTML = upcoming.length
      ? upcoming.map(e=>{
          const d = new Date(e.date+'T00:00:00');
          const m = d.toLocaleString('en-US',{month:'short'});
          const label = e.type==='session' ? `${e.time||''} · ${e.location||''}` : (e.type==='briefing' ? 'Daily Briefing' : 'Instant Quiz');
          return `<div class="agenda-item"><div class="agenda-date-chip"><span class="m">${m}</span><span class="d">${d.getDate()}</span></div><div class="agenda-body"><b><span class="cal-dot ${e.type}" style="margin-right:6px;"></span>${esc(e.title)}</b><span>${esc(label)}</span></div></div>`;
        }).join('')
      : '<div style="padding:16px; color:var(--ink-400); font-size:12.5px;">Nothing scheduled yet.</div>';
  }

  function navMonth(dir){
    monthIdx += dir;
    if(monthIdx > 11){ monthIdx = 0; year++; }
    if(monthIdx < 0){ monthIdx = 11; year--; }
    renderCalendar(true);
  }
  function toggleCalView(el, mode){
    root().querySelectorAll('.cvt-btn').forEach(b=>b.classList.remove('active'));
    el.classList.add('active');
    const gridCard = document.getElementById('lt-cal-grid-card');
    gridCard.style.display = mode === 'agenda' ? 'none' : 'block';
    agendaMode = mode === 'agenda';
    if(endpoint) document.getElementById('lt-month-agenda').hidden = !agendaMode;
  }

  function renderLiveAgenda(container, entries, empty) {
    container.replaceChildren();
    for (const event of entries) {
      const item = document.createElement(event.id ? 'button' : 'div');
      if (event.id) { item.type = 'button'; item.dataset.liveSession = event.id; }
      item.className = 'agenda-item';
      const day = document.createElement('span');
      day.className = 'agenda-date-chip';
      const date = new Date(event.date + 'T00:00:00');
      day.textContent = date.toLocaleDateString(undefined, {month: 'short', day:'numeric', year:'numeric'});
      const body = document.createElement('span');
      body.className = 'agenda-body';
      const title = document.createElement('b');
      title.textContent = event.title;
      const meta = document.createElement('span');
      meta.textContent = [event.time, event.location].filter(Boolean).join(' · ');
      body.append(title, meta);
      item.append(day, body);
      container.append(item);
    }
    if (!entries.length) container.textContent = empty;
  }

  function updateSessionPreview() {
    const day = root().querySelector('#in-date').value;
    const clock = root().querySelector('#in-time').value;
    root().querySelector('#pv-date').textContent = day ? new Date(day + 'T00:00:00').toLocaleDateString() : '—';
    root().querySelector('#pv-time').textContent = [clock, root().querySelector('#in-duration').value].filter(Boolean).join(' · ');
  }

  function attendedTime(seconds) {
    if (seconds == null) return '—';
    return [Math.floor(seconds/3600), Math.floor(seconds/60)%60, seconds%60]
      .map(value => String(value).padStart(2, '0')).join(':');
  }

  function assessmentCell(cell, person, session, kind, label) {
    const attempts = (person.history || []).filter(item => item.kind === kind);
    const score = (kind === 1 ? person.quizScore : null) ?? attempts[0]?.score;
    const result = score != null ? score + '%' : attempts[0]?.status ||
      (session.assessments.includes(label) ? 'Not taken' : 'No quiz');
    if (!attempts.length) {
      cell.textContent = result;
      return;
    }
    const history = document.createElement('details');
    const summary = document.createElement('summary');
    summary.textContent = result + ' · History';
    history.append(summary);
    for (const attempt of attempts) {
      const line = document.createElement('p');
      line.textContent = [attempt.date, attempt.type, attempt.status, attempt.score != null && attempt.score + '%'].filter(Boolean).join(' · ');
      history.append(line);
      for (const item of attempt.answers || []) {
        const answer = document.createElement('small');
        answer.textContent = item.question + ' — ' + (item.answer || 'Unanswered');
        history.append(answer);
      }
    }
    cell.append(history);
  }

  function showManagement(page, session) {
    const panel = page.querySelector('[data-live-management]');
    panel.hidden = !session.participants;
    if (panel.hidden) return;
    panel.querySelector('[data-live-summary]').textContent = [
      session.trainer && 'Trainer: ' + session.trainer, session.active ? 'Active' : 'Archived',
      session.trainingType, session.locationType, session.duration && 'Duration: ' + session.duration,
      session.group, session.passingGrade != null && 'Passing grade: ' + session.passingGrade + '%'
    ].filter(Boolean).join(' · ');
    panel.querySelector('[data-live-edit-ci]').href = session.editUrl;
    const revision = session.revision;
    panel.querySelector('[data-live-revision]').textContent = revision ? [
      'Document ' + revision.code, revision.number && 'Revision ' + revision.number,
      revision.date, revision.author && 'Revised by ' + revision.author
    ].filter(Boolean).join(' · ') : '';
    const invitations = panel.querySelector('[data-live-invitations]');
    invitations.replaceChildren();
    panel.querySelector('.lt-invitations').hidden = session.unavailable?.includes('Attendance') || false;
    for (const group of ['Staff', 'Guests']) {
      const people = session.participants.filter(p => (p.role === 'Guest') === (group === 'Guests'));
      const invited = people.filter(p => p.invited);
      const row = invitations.insertRow();
      const counts = ['Pending', 'Declined', 'Accepted'].map(status => invited.filter(p => p.response === status).length);
      for (const value of [group, invited.length, ...counts, people.filter(p => p.arrival).length]) {
        row.insertCell().textContent = value;
      }
    }
    const roster = panel.querySelector('[data-live-roster]');
    roster.replaceChildren();
    const attended = session.participants.filter(person => person.arrival).length;
    panel.querySelector('[data-live-count]').textContent = session.unavailable?.includes('Attendance')
      ? 'Unavailable' : session.participants.length
      ? attended + ' attended · ' + session.participants.length + ' listed · Total time ' +
        attendedTime(session.participants.reduce((sum, p) => sum + (p.seconds || 0), 0)) : 'No participants recorded';
    for (const person of session.participants) {
      const row = roster.insertRow();
      const feedback = person.feedback;
      const identity = row.insertCell();
      identity.textContent = person.name;
      const contact = document.createElement('small');
      contact.textContent = [person.role, person.email !== person.name && person.email].filter(Boolean).join(' · ');
      identity.append(contact);
      for (const value of [person.response, person.arrival, person.departure, attendedTime(person.seconds)]) {
        row.insertCell().textContent = value || '—';
      }
      assessmentCell(row.insertCell(), person, session, 2, 'Pre-course assessment');
      assessmentCell(row.insertCell(), person, session, 1, 'Live quiz');
      assessmentCell(row.insertCell(), person, session, 3, 'Post-course assessment');
      row.insertCell().textContent = feedback ? feedback.rating + '/5' : '—';
      row.insertCell().textContent = feedback?.comment || '—';
    }
    const form = panel.querySelector('[data-live-edit]');
    const report = panel.querySelector('[data-live-pdf-report]');
    report.hidden = session.active;
    form.hidden = !session.active;
    if (!session.active) {
      report.href = apiUrl({mode: 'archive_pdf', session: session.id});
      form.onsubmit = null;
      return;
    }
    for (const key of ['location', 'date', 'time', 'duration', 'description']) {
      form.elements.namedItem(key).value = session[key] || '';
    }
    form.elements.namedItem('title').value = session.editTitle;
    const status = form.querySelector('[data-live-save-status]');
    const submit = form.querySelector('[type=submit]');
    status.textContent = '';
    submit.disabled = false;
    form.onsubmit = async event => {
      event.preventDefault();
      const body = new FormData(form);
      if (body.get('description') === session.description) body.delete('description');
      body.set('session', session.id);
      body.set('action', 'edit_session');
      submit.disabled = true;
      status.textContent = 'Saving…';
      try {
        await request({}, body);
        catalogue = null;
        if (page.dataset.session !== String(session.id)) return;
        for (const key of ['title', 'location', 'date', 'time', 'description']) {
          if (body.has(key)) session[key] = body.get(key).trim();
        }
        page.querySelector('h2').textContent = session.title;
        page.querySelector('[data-live-detail-meta]').textContent = [session.date, session.time, session.location, ...session.assessments].filter(Boolean).join(' · ');
        page.querySelector('[data-live-detail-description]').textContent = session.description;
        updateMeeting(page, session);
        status.textContent = 'Changes saved.';
      } catch (error) {
        status.textContent = error.message;
      } finally {
        submit.disabled = false;
      }
    };
  }

  function updateMeeting(page, session) {
    const meeting = page.querySelector('[data-live-meeting]');
    meeting.hidden = session.active === false || session.locationType !== 'Virtual' || !/^https?:\/\/[^\s]+$/i.test(session.location || '');
    if (!meeting.hidden) meeting.href = session.location;
  }

  async function openDetails(id) {
    const sequence = ++detailsRequest;
    const previous = root().querySelector('.lt-tab.active')?.dataset.tab || 'calendar';
    const dialog = root().querySelector('#lt-session-detail');
    dialog.querySelector('[data-live-back]').onclick = () => open(previous);
    const status = dialog.querySelector('[data-live-load-status]');
    const retry = dialog.querySelector('[data-live-retry]');
    const content = dialog.querySelector('[data-live-content]');
    content.hidden = retry.hidden = true;
    status.textContent = 'Loading session…';
    root().querySelectorAll('.lt-view.active').forEach(view => view.classList.remove('active'));
    dialog.classList.add('active');
    dialog.scrollIntoView({block: 'start'});
    retry.onclick = () => openDetails(id);
    try {
      const session = await request({mode: 'details', session: id});
      if (sequence !== detailsRequest) return;
      renderDetails(dialog, session);
      content.hidden = false;
      const missing = session.unavailable || [];
      status.textContent = missing.length ? 'Unavailable: ' + missing.join(', ') : '';
      retry.hidden = !missing.length;
      dialog.querySelector('h2').focus({preventScroll:true});
    } catch (error) {
      if (sequence !== detailsRequest) return;
      status.textContent = 'Unable to open this session. ' + error.message;
      retry.hidden = false;
    }
  }

  function renderDetails(dialog, session) {
    dialog.dataset.session = String(session.id);
    showManagement(dialog, session);
    dialog.querySelector('h2').textContent = session.title;
    dialog.querySelector('[data-live-detail-meta]').textContent = [session.date, session.time, session.location, ...session.assessments].filter(Boolean).join(' · ');
    dialog.querySelector('[data-live-detail-description]').textContent = session.description;
    const list = dialog.querySelector('[data-live-detail-files]');
    list.replaceChildren();
    for (const [index, url] of session.attachments.entries()) {
      const row = document.createElement('li');
      const link = document.createElement('a');
      link.textContent = 'Attachment ' + (index + 1);
      link.href = url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      row.append(link);
      list.append(row);
    }
    const legacy = dialog.querySelector('[data-live-detail-legacy]');
    updateMeeting(dialog, session);
    const assessments = dialog.querySelector('[data-live-assessments]');
    assessments.replaceChildren();
    for (const assessment of session.assessmentLinks) {
      const row = document.createElement('li');
      const link = document.createElement('a');
      link.href = assessment.url;
      link.textContent = assessment.label;
      row.append(link);
      assessments.append(row);
    }
    legacy.hidden = !session.legacyUrl;
    if (session.legacyUrl) legacy.href = session.legacyUrl;
    const record = dialog.querySelector('[data-live-detail-record]');
    dialog.querySelector('[data-live-attendance-status]').textContent = session.attendanceStatus;
    const rsvp = dialog.querySelector('[data-live-rsvp]');
    const responseStatus = rsvp.querySelector('[data-live-response-status]');
    rsvp.hidden = !session.canRespond;
    responseStatus.textContent = ({1: 'Accepted', 2: 'Declined'})[session.rsvp] || '';
    rsvp.querySelectorAll('button').forEach(button => {
      button.onclick = async () => {
        const body = new FormData();
        body.set('action', 'rsvp');
        body.set('session', session.id);
        body.set('response', button.dataset.liveResponse);
        button.disabled = true;
        try {
          await request({}, body);
          responseStatus.textContent = button.dataset.liveResponse === '1' ? 'Accepted' : 'Declined';
        } catch (error) {
          responseStatus.textContent = error.message;
        } finally {
          button.disabled = false;
        }
      };
    });
    const feedback = dialog.querySelector('[data-live-feedback]');
    const feedbackStatus = feedback.querySelector('[data-live-feedback-status]');
    feedback.hidden = !session.canLeaveFeedback;
    feedback.reset();
    feedbackStatus.textContent = '';
    feedback.onsubmit = async event => {
      event.preventDefault();
      const body = new FormData(feedback);
      body.set('action', 'feedback');
      body.set('session', session.id);
      event.submitter.disabled = true;
      try {
        await request({}, body);
        feedbackStatus.textContent = 'Feedback saved.';
      } catch (error) {
        feedbackStatus.textContent = error.message;
      } finally {
        event.submitter.disabled = false;
      }
    };
    const codes = dialog.querySelector('[data-live-attendance-codes]');
    codes.replaceChildren();
    for (const code of session.attendanceCodes) {
      const link = document.createElement('a');
      const image = document.createElement('img');
      const label = code.phase === 'in' ? 'Check-in QR code' : 'Check-out QR code';
      link.href = code.url;
      link.target = '_blank';
      link.rel = 'noopener';
      image.src = code.url + '?qr=1';
      image.alt = label;
      image.width = image.height = 140;
      link.append(image, document.createTextNode(label));
      link.style.display = 'inline-grid';
      link.style.margin = '8px';
      codes.append(link);
    }
    const recordings = dialog.querySelector('[data-live-recordings]');
    recordings.replaceChildren();
    for (const entry of session.recordings) {
      const media = document.createElement(entry.kind === 'audio' ? 'audio' : 'video');
      media.src = entry.url;
      media.controls = true;
      media.preload = 'none';
      media.style.maxWidth = '100%';
      recordings.append(media);
    }
    record.hidden = !session.canRecord;
    record.onclick = () => {
      recordingSession = session.id;
      dialog.classList.remove('active');
      root().querySelector('#room-title').textContent = session.title;
      root().querySelector('#room-meta').textContent = [session.location, session.date, session.time].filter(Boolean).join(' · ');
      openRoom(session.recording);
    };
  }

  function setupAcademy() {
    if (!endpoint) return;
    root().classList.add('academy-live-training');
    for (const id of ['in-title', 'in-desc', 'in-location']) root().querySelector('#' + id).value = '';
    for (const key of assessmentSlots) root().querySelector('#tog-' + key).checked = false;
    root().querySelector('#tog-record').checked = false;
    toggleRecordOption();
    updatePostFallback();
    for (const id of ['pv-title', 'pv-loc', 'pv-date']) root().querySelector('#' + id).textContent = '—';
    root().querySelectorAll('[data-live-demo]').forEach(el => { el.hidden = true; });
    for (const key of ['pre', 'live']) {
      const toggle = root().querySelector('#tog-' + key);
      const select = root().querySelector('#' + key + '-select');
      select.hidden = !toggle.checked;
      toggle.addEventListener('change', () => { select.hidden = !toggle.checked; });
    }
    root().querySelector('[data-live-record-action]').textContent = 'Save recording to session';
    root().querySelector('[data-live-save-group]').onclick = event => saveGroup(event.currentTarget);
    root().querySelectorAll('.invite-chip').forEach(chip => chip.classList.toggle('active', chip.dataset.invite === 'Everyone'));
    showAudience();
    for (const id of ['in-date', 'in-time', 'in-duration']) root().querySelector('#' + id).addEventListener('change', updateSessionPreview);
    root().addEventListener('click', event => {
      const entry = event.target.closest('[data-live-session]');
      if (entry) openDetails(entry.dataset.liveSession);
    });
    root().querySelector('[data-live-briefing-audience]').hidden = false;
    root().querySelector('#brf-attachment').onchange = event => {
      root().querySelector('#brf-file-name').value = event.target.files[0]?.name || '';
      updateBriefingPreview();
    };
  }

  async function publishBriefing(){
    const isLive = document.getElementById('brief-golive-yes').checked;
    const date = isLive ? todayIso() : (document.getElementById('brf-date').value || todayIso());
    const notes = document.getElementById('brf-notes').value.trim();
    const bookings = document.getElementById('brf-bookings').value.trim();
    const star = document.getElementById('brf-star').value;
    const specials = Array.from(document.querySelectorAll('.brf-special-sel, .brf-special-txt')).map(el=>el.value.trim()).filter(Boolean);
    const missing = Array.from(document.querySelectorAll('.brf-missing-sel, .brf-missing-txt')).map(el=>el.value.trim()).filter(Boolean);
    const vips = Array.from(document.querySelectorAll('#brief-vip-rows .vip-row')).map(row => ({
      name: row.querySelector('.vip-name')?.value.trim() || '',
      tno: row.querySelector('.vip-tno')?.value.trim() || '',
      pax: row.querySelector('.vip-pax')?.value.trim() || '',
      comment: row.querySelector('input[placeholder="Special comment"]')?.value.trim() || '',
    })).filter(v => v.name);
    const fileNote = document.getElementById('brf-file-note').value.trim();
    const fileName = document.getElementById('brf-file-name').value.trim();

    const entry = { id:'brf-'+Date.now().toString(36), date, title:'Daily Briefing', notes, bookings, star, specials, missing, vips, fileNote, fileName, recordedSeconds: (window.Briefing ? Briefing.getRecordedSeconds() : 0), live:isLive, publishedAt:Date.now() };
    if (endpoint) {
      const button = root().querySelector('#brief-send-btn');
      const body = new FormData();
      body.set('action', 'briefing');
      if (!isLive) {
        const scheduled = root().querySelector('#brf-date').value;
        if (!scheduled) return App.stub('Choose a date for the briefing.');
        body.set('date', scheduled);
      }
      body.set('notes', notes);
      body.set('bookings', bookings);
      body.set('star', star);
      body.set('vips', JSON.stringify(vips));
      body.set('file_note', fileNote);
      for (const option of root().querySelector('[data-live-briefing-users]').selectedOptions) body.append('individual', option.value);
      specials.forEach(value => body.append('special', value));
      missing.forEach(value => body.append('missing', value));
      const file = root().querySelector('#brf-attachment').files[0];
      if (file) body.set('attachment', file);
      button.disabled = true;
      try {
        const audio = window.Briefing ? await Briefing.getAudio() : null;
        if (audio?.size) body.set('audio', audio, 'briefing-audio');
        await request({}, body);
        root().querySelector('#brf-attachment').value = '';
      } catch (error) {
        App.stub(error.message);
        return;
      } finally {
        button.disabled = false;
      }
    } else {
      await Store.append('daily_briefings', entry);
    }

    // Reset the form for the next briefing
    document.getElementById('brf-notes').value = '';
    document.getElementById('brf-bookings').value = '';
    document.getElementById('brf-star').value = '';
    document.getElementById('brief-specials-grid').querySelectorAll('.brf-special-sel').forEach(el=>el.value='');
    document.getElementById('brief-specials-grid').querySelectorAll('.brf-special-txt').forEach(el=>el.value='');
    document.getElementById('brief-missing-grid').querySelectorAll('.brf-missing-sel').forEach(el=>el.value='');
    document.getElementById('brief-missing-grid').querySelectorAll('.brf-missing-txt').forEach(el=>el.value='');
    document.getElementById('brief-vip-rows').innerHTML = '<div class="vip-row"><input class="field-input vip-name" type="text" placeholder="Name" oninput="LiveTraining.updateBriefingPreview()"><input class="field-input" type="text" placeholder="Special comment"><input class="field-input vip-tno" type="text" placeholder="T. No" oninput="LiveTraining.updateBriefingPreview()"><input class="field-input vip-pax" type="text" placeholder="PAX" oninput="LiveTraining.updateBriefingPreview()"></div>';
    document.getElementById('brf-file-note').value = '';
    document.getElementById('brf-file-name').value = '';
    if(window.Briefing) Briefing.resetRecording();
    updateBriefingPreview();

    App.toast(isLive ? '☀️ Daily briefing sent to the team' : '☀️ Daily briefing scheduled for ' + date);
    renderBriefingList().catch(error => App.stub(error.message));
  }

  function updateBriefingPreview(){
    const notesEl = document.getElementById('brf-notes');
    if(!notesEl) return; // preview isn't on screen right now
    const notes = notesEl.value.trim();
    document.getElementById('brfprev-note-block').style.display = notes ? 'block' : 'none';
    document.getElementById('brfprev-note').textContent = notes;
    const bookings = document.getElementById('brf-bookings').value.trim();
    document.getElementById('brfprev-bookings-block').style.display = bookings ? 'flex' : 'none';
    document.getElementById('brfprev-bookings').textContent = bookings;
    document.getElementById('brfprev-time').textContent = new Date().toLocaleString('en-US',{hour:'numeric',minute:'2-digit',hour12:true}) + ' · ' + new Date().toLocaleDateString('en-US',{day:'numeric',month:'short',year:'numeric'});

    const starSelect = document.getElementById('brf-star');
    const star = starSelect.value ? starSelect.selectedOptions[0]?.textContent : '';
    document.getElementById('brfprev-star-block').style.display = star ? 'block' : 'none';
    if(star){
      document.getElementById('brfprev-star-name').textContent = star;
      document.getElementById('brfprev-star-initials').textContent = star.split(' ').map(w=>w[0]).join('').slice(0,2).toUpperCase();
    }

    const specials = Array.from(document.querySelectorAll('.brf-special-sel, .brf-special-txt')).map(el=>el.value.trim()).filter(Boolean);
    document.getElementById('brfprev-specials-block').style.display = specials.length ? 'block' : 'none';
    document.getElementById('brfprev-specials').innerHTML = specials.map(s=>`<span class="pb-tag">${esc(s)}</span>`).join('');

    const missing = Array.from(document.querySelectorAll('.brf-missing-sel, .brf-missing-txt')).map(el=>el.value.trim()).filter(Boolean);
    document.getElementById('brfprev-missing-block').style.display = missing.length ? 'block' : 'none';
    document.getElementById('brfprev-missing').innerHTML = missing.map(m=>`<span class="pb-tag warn">${esc(m)}</span>`).join('');

    const vips = Array.from(document.querySelectorAll('#brief-vip-rows .vip-row')).map(row => ({
      name: row.querySelector('.vip-name')?.value.trim() || '',
      tno: row.querySelector('.vip-tno')?.value.trim() || '',
      pax: row.querySelector('.vip-pax')?.value.trim() || '',
    })).filter(v => v.name);
    document.getElementById('brfprev-vips-block').style.display = vips.length ? 'block' : 'none';
    document.getElementById('brfprev-vips').innerHTML = '<tr><th>Name</th><th>T.No</th><th>PAX</th></tr>' + vips.map(v=>`<tr><td>${esc(v.name)}</td><td>${esc(v.tno)}</td><td>${esc(v.pax)}</td></tr>`).join('');

    const recSecs = window.Briefing ? Briefing.getRecordedSeconds() : 0;
    document.getElementById('brfprev-audio-block').style.display = recSecs > 0 ? 'block' : 'none';
    if(recSecs > 0){
      const m = Math.floor(recSecs/60), s = recSecs%60;
      document.getElementById('brfprev-audio-time').textContent = m+':'+(s<10?'0':'')+s;
      document.getElementById('brfprev-audio-fill').style.width = Math.min(100, recSecs) + '%';
    }

    const fileNote = document.getElementById('brf-file-note').value.trim();
    const fileName = document.getElementById('brf-file-name').value.trim();
    const fileLabel = fileName || fileNote;
    document.getElementById('brfprev-file-block').style.display = fileLabel ? 'block' : 'none';
    document.getElementById('brfprev-file-name').textContent = fileLabel;
  }

  async function renderBriefingList(){
    if (endpoint) {
      const result = await request({mode: 'briefing'});
      const form = root().querySelector('[data-live-briefing-form]');
      form.style.display = result.canSchedule ? 'grid' : 'none';
      if (result.canSchedule) {
        form.querySelector('[data-live-briefing-author]').textContent = 'From ' + result.author;
        for (const [selector, placeholder] of [['#brf-star', 'Select a team member'], ['[data-live-briefing-users]', '']]) {
          const select = form.querySelector(selector);
          const selected = Array.from(select.selectedOptions, option => option.value);
          fillSelect(select, result.people, placeholder);
          for (const option of select.options) if (selected.includes(option.value)) option.selected = true;
        }
        const audience = form.querySelector('[data-live-briefing-users]');
        const updateCount = () => {
          const total = audience.selectedOptions.length || result.people.length;
          form.querySelector('[data-live-briefing-count]').textContent = total + (total === 1 ? ' recipient' : ' recipients');
        };
        audience.onchange = updateCount;
        updateCount();
      }
      const list = root().querySelector('#lt-briefing-list');
      list.replaceChildren();
      for (const entry of result.briefings) {
        const item = document.createElement('article');
        item.className = 'agenda-item';
        const content = document.createElement('div');
        const title = document.createElement('b');
        const notes = document.createElement('p');
        title.textContent = entry.date + (entry.scheduled ? ' · Scheduled' : ' · Daily Briefing');
        notes.textContent = entry.notes;
        content.append(title, notes);
        for (const detail of entry.details) {
          const line = document.createElement('p');
          line.textContent = detail;
          content.append(line);
        }
        if (entry.attachment) {
          const link = document.createElement('a');
          link.href = entry.attachment;
          link.target = '_blank';
          link.rel = 'noopener';
          link.textContent = 'Open PDF';
          content.append(link);
        }
        if (entry.audio) {
          const audio = document.createElement('audio');
          audio.controls = true;
          audio.preload = 'none';
          audio.src = entry.audio;
          content.append(audio);
        }
        item.append(content);
        list.append(item);
      }
      if (!result.briefings.length) list.textContent = 'Nothing published yet.';
      return;
    }
    const list = (await Store.get('daily_briefings')) || [];
    const el = document.getElementById('lt-briefing-list');
    if(!list.length){ el.textContent = 'Nothing published yet.'; return; }
    el.innerHTML = list.slice(0,10).map(b=>{
      const d = new Date(b.date+'T00:00:00');
      const label = isNaN(d) ? b.date : d.toLocaleDateString('en-US',{month:'short',day:'numeric'});
      return `<div class="agenda-item"><div class="agenda-date-chip"><span class="m">${isNaN(d)?'':d.toLocaleString('en-US',{month:'short'})}</span><span class="d">${isNaN(d)?'':d.getDate()}</span></div><div class="agenda-body"><b><span class="cal-dot briefing" style="margin-right:6px;"></span>${esc(b.title)}</b><span>${esc(b.notes||'')}</span></div></div>`;
    }).join('');
  }

  setupAcademy();
  return { switchView, open, preview, scheduleSession, navMonth, toggleCalView, publishBriefing, updateBriefingPreview, renderCalendar, renderBriefingList, toggleRecordOption, setRecordMode, openRoom, closeRoom, setRoomMode, toggleRecording, discardRecording, saveRecording, populateSourcePicker, applySourcePick, refreshCatalogue: () => { catalogue = null; }, academyApi: endpoint ? {request, apiUrl} : null };
})();

