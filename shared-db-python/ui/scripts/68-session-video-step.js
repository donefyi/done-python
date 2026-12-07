/* =====================================================================
   SESSION VIDEO STEP — sits between a session's content being written
   and its quiz being generated. Asks whether to make a real video for
   it via HeyGen (already live elsewhere in the platform — this links
   out to it rather than faking an integration this prototype can't
   actually have). Only shown when the session doesn't already have a
   video attached.
   ===================================================================== */
window.SessionVideoStep = (function(){
  const HEYGEN_URL = 'https://done.fyi/app/heygen/dashboard';
  let pendingArgs = null; // { title, desc, videoFile, ns, id }
  let heygenOpened = false;

  function ensureModal(){
    if(document.getElementById('svs-scrim')) return;
    const el = document.createElement('div');
    el.id = 'svs-scrim';
    el.innerHTML = `
      <div class="svs-panel" onclick="event.stopPropagation()">
        <div class="svs-head">
          <b>🎬 Create a video for this session?</b>
          <span>Made with your avatar in HeyGen — already live in DONE</span>
        </div>
        <div class="svs-body">
          <p id="svs-copy">The quiz works best when it tests what's actually said and shown in a real video, not just the written outline — so now, before questions get generated, is the right moment to make one.</p>
          <div class="svs-link-row" id="svs-link-row" style="display:none;">
            <span class="field-label">Once it's ready, paste the video link here so the quiz can be built around it</span>
            <input type="text" id="svs-video-link" placeholder="https://…">
          </div>
        </div>
        <div class="svs-foot">
          <button class="svs-skip" id="svs-skip-btn" onclick="SessionVideoStep.skip()">Skip for now</button>
          <button class="svs-create" id="svs-create-btn" onclick="SessionVideoStep.openHeyGen()">✨ Create video with HeyGen</button>
        </div>
      </div>`;
    document.body.appendChild(el);
  }

  function open(args){
    pendingArgs = args;
    heygenOpened = false;
    ensureModal();
    document.getElementById('svs-copy').textContent = "The quiz works best when it tests what's actually said and shown in a real video, not just the written outline — so now, before questions get generated, is the right moment to make one.";
    document.getElementById('svs-link-row').style.display = 'none';
    document.getElementById('svs-video-link').value = '';
    document.getElementById('svs-skip-btn').textContent = 'Skip for now';
    document.getElementById('svs-create-btn').style.display = '';
    document.getElementById('svs-scrim').classList.add('open');
  }

  function close(){
    const el = document.getElementById('svs-scrim');
    if(el) el.classList.remove('open');
  }

  function openHeyGen(){
    window.open(HEYGEN_URL, '_blank');
    heygenOpened = true;
    document.getElementById('svs-copy').textContent = 'HeyGen is open in a new tab. Once your video is rendered, paste its link below so the quiz gets built around what\'s actually in it — or come back and add it later from the session.';
    document.getElementById('svs-link-row').style.display = 'block';
    document.getElementById('svs-create-btn').style.display = 'none';
    document.getElementById('svs-skip-btn').textContent = 'Continue to Quiz →';
    document.getElementById('svs-video-link').focus();
  }

  async function proceed(videoLink){
    const { title, desc, videoFile, ns, id } = pendingArgs || {};
    if(videoLink && id && window[ns] && window[ns].getFullSession){
      const full = await window[ns].getFullSession(id);
      if(full){ full.videoLink = videoLink; window[ns].updateFullSession(id, full); }
      const row = window[ns].allSessions ? window[ns].allSessions().find(s=>s.id===id) : null;
      if(row) row.video = true;
    }
    close();
    Settings.switchSub('questionbuilder');
    QuestionBuilder.open(title, desc, videoFile, ns, id, videoLink || '');
    App.stub(videoLink ? 'Video linked — the quiz will be built around it' : 'Session saved — add your questions below');
  }

  function skip(){
    if(heygenOpened){
      const link = (document.getElementById('svs-video-link').value || '').trim();
      proceed(link);
    } else {
      proceed('');
    }
  }

  return { open, close, openHeyGen, skip };
})();

/* =====================================================================
   MY PROGRESS — powers the redesigned Certification page. Pulls real
   data everywhere it exists (checklists due, Had a Chat follow-ups
   due, manager verification %) and adds the one piece that didn't
   exist anywhere in the platform before: a per-learner orientation/
   program completion ledger. That ledger is seeded once with a
   realistic starting point tied to real program names and real
   session counts — everything after that is computed live, not
   hardcoded display text.
   ===================================================================== */
