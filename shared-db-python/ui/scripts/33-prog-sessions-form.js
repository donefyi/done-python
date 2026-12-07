window.ProgSessionsForm = (function(){
  function fillProgramSelect(){
    const sel = document.getElementById('pcf-program');
    if(!sel || sel.dataset.filled) return;
    const opts = ['Front of House','Kitchen & BOH','Administration','Human Resources','Business Development'];
    sel.innerHTML = opts.map(p=>`<option>${p}</option>`).join('') || '<option>Program Sessions</option>';
    sel.dataset.filled = '1';
  }
  fillProgramSelect();

  function setVideoSource(mode){
    const label = document.getElementById('pcf-video-drop-label');
    label.textContent = mode === 'record' ? 'Click to start recording' : 'Drop file here or click to upload';
  }

  function handleVideoUpload(evt){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    const drop = document.getElementById('pcf-video-drop');
    drop.classList.add('has-file');
    document.getElementById('pcf-video-drop-label').textContent = '✓ ' + file.name;
  }

  function handleResourceUpload(evt, targetInputId){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    document.getElementById(targetInputId).value = file.name;
  }

  function save(){
    const title = document.getElementById('pcf-title').value.trim();
    const desc = document.getElementById('pcf-desc').value.trim();
    if(!title || !desc){
      App.stub('Session title and Description & Learning Objectives are required');
      return;
    }
    const typeEl = document.querySelector('input[name="os-type"]:checked');
    const type = (typeEl && typeEl.parentElement.textContent.trim() === 'Live verification') ? 'live' : 'quiz';
    const session = {
      reference: document.getElementById('pcf-reference').value.trim(),
      title, desc, type,
      program: document.getElementById('pcf-program').value,
      duration: document.getElementById('pcf-duration').value,
      showAnswerOnFail: document.getElementById('pcf-showanswer').value,
      videoLink: document.getElementById('pcf-videolink').value.trim(),
      date: new Date().toISOString().slice(0,10)
    };
    Store.append('ps_created', session, 50);
    if(window.ProgramSessions) ProgramSessions.addCreatedSession(session);
    cancel();
    if(type === 'live'){
      App.switchView('verification');
      App.stub('Session "' + title + '" saved — set up Live Verification');
    } else {
      Settings.switchSub('questionbuilder');
      QuestionBuilder.open(title);
      App.stub('Session "' + title + '" saved — add your questions below');
    }
  }

  function cancel(){
    ['pcf-reference','pcf-title','pcf-desc','pcf-duration','pcf-videolink'].forEach(id=>{
      const el = document.getElementById(id);
      if(el) el.value = id === 'pcf-duration' ? '00 : 05' : '';
    });
    const drop = document.getElementById('pcf-video-drop');
    if(drop){ drop.classList.remove('has-file'); document.getElementById('pcf-video-drop-label').textContent = 'Drop file here or click to upload'; }
    ['pcf-pdf1-name','pcf-audio-name','pcf-slidespdf-name'].forEach(id=>{ const el = document.getElementById(id); if(el) el.value=''; });
  }

  return { setVideoSource, handleVideoUpload, handleResourceUpload, save, cancel };
})();

