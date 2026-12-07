window.AccredSessionsForm = (function(){
  function fillProgramSelect(){
    const sel = document.getElementById('accf-program');
    if(!sel || sel.dataset.filled) return;
    const opts = ['Accreditation Exam'];
    sel.innerHTML = opts.map(p=>`<option>${p}</option>`).join('') || '<option>Accreditation Sessions</option>';
    sel.dataset.filled = '1';
  }
  fillProgramSelect();

  function setVideoSource(mode){
    const label = document.getElementById('accf-video-drop-label');
    label.textContent = mode === 'record' ? 'Click to start recording' : 'Drop file here or click to upload';
  }

  function handleVideoUpload(evt){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    const drop = document.getElementById('accf-video-drop');
    drop.classList.add('has-file');
    document.getElementById('accf-video-drop-label').textContent = '✓ ' + file.name;
  }

  function handleResourceUpload(evt, targetInputId){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    document.getElementById(targetInputId).value = file.name;
  }

  function save(){
    const title = document.getElementById('accf-title').value.trim();
    const desc = document.getElementById('accf-desc').value.trim();
    if(!title || !desc){
      App.stub('Session title and Description & Learning Objectives are required');
      return;
    }
    const typeEl = document.querySelector('input[name="os-type"]:checked');
    const type = (typeEl && typeEl.parentElement.textContent.trim() === 'Live verification') ? 'live' : 'quiz';
    const session = {
      reference: document.getElementById('accf-reference').value.trim(),
      title, desc, type,
      program: document.getElementById('accf-program').value,
      duration: document.getElementById('accf-duration').value,
      showAnswerOnFail: document.getElementById('accf-showanswer').value,
      videoLink: document.getElementById('accf-videolink').value.trim(),
      date: new Date().toISOString().slice(0,10)
    };
    Store.append('acs_created', session, 50);
    if(window.AccredSessions) AccredSessions.addCreatedSession(session);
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
    ['accf-reference','accf-title','accf-desc','accf-duration','accf-videolink'].forEach(id=>{
      const el = document.getElementById(id);
      if(el) el.value = id === 'accf-duration' ? '00 : 05' : '';
    });
    const drop = document.getElementById('accf-video-drop');
    if(drop){ drop.classList.remove('has-file'); document.getElementById('accf-video-drop-label').textContent = 'Drop file here or click to upload'; }
    ['accf-pdf1-name','accf-audio-name','accf-slidespdf-name'].forEach(id=>{ const el = document.getElementById(id); if(el) el.value=''; });
  }

  return { setVideoSource, handleVideoUpload, handleResourceUpload, save, cancel };
})();

