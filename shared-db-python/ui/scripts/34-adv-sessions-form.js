window.AdvSessionsForm = (function(){
  function fillProgramSelect(){
    const sel = document.getElementById('acf-program');
    if(!sel || sel.dataset.filled) return;
    const opts = (window.AdvPrograms && AdvPrograms._programs) ? AdvPrograms._programs() : [];
    sel.innerHTML = opts.map(p=>`<option>${p}</option>`).join('') || '<option>Advanced Program Sessions</option>';
    sel.dataset.filled = '1';
  }
  fillProgramSelect();

  function setVideoSource(mode){
    const label = document.getElementById('acf-video-drop-label');
    label.textContent = mode === 'record' ? 'Click to start recording' : 'Drop file here or click to upload';
  }

  function handleVideoUpload(evt){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    const drop = document.getElementById('acf-video-drop');
    drop.classList.add('has-file');
    document.getElementById('acf-video-drop-label').textContent = '✓ ' + file.name;
  }

  function handleResourceUpload(evt, targetInputId){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    document.getElementById(targetInputId).value = file.name;
  }

  function save(){
    const title = document.getElementById('acf-title').value.trim();
    const desc = document.getElementById('acf-desc').value.trim();
    if(!title || !desc){
      App.stub('Session title and Description & Learning Objectives are required');
      return;
    }
    const typeEl = document.querySelector('input[name="os-type"]:checked');
    const type = (typeEl && typeEl.parentElement.textContent.trim() === 'Live verification') ? 'live' : 'quiz';
    const session = {
      reference: document.getElementById('acf-reference').value.trim(),
      title, desc, type,
      program: document.getElementById('acf-program').value,
      duration: document.getElementById('acf-duration').value,
      showAnswerOnFail: document.getElementById('acf-showanswer').value,
      videoLink: document.getElementById('acf-videolink').value.trim(),
      date: new Date().toISOString().slice(0,10)
    };
    Store.append('as_created', session, 50);
    if(window.AdvSessions) AdvSessions.addCreatedSession(session);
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
    ['acf-reference','acf-title','acf-desc','acf-duration','acf-videolink'].forEach(id=>{
      const el = document.getElementById(id);
      if(el) el.value = id === 'acf-duration' ? '00 : 05' : '';
    });
    const drop = document.getElementById('acf-video-drop');
    if(drop){ drop.classList.remove('has-file'); document.getElementById('acf-video-drop-label').textContent = 'Drop file here or click to upload'; }
    ['acf-pdf1-name','acf-audio-name','acf-slidespdf-name'].forEach(id=>{ const el = document.getElementById(id); if(el) el.value=''; });
  }

  return { setVideoSource, handleVideoUpload, handleResourceUpload, save, cancel };
})();

