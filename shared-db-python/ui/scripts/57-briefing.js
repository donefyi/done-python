/* =====================================================================
   DAILY BRIEFING module — the interactive parts of the briefing form
   (recording timer UI, dynamic rows, live/schedule toggle). Saving the
   briefing itself is LiveTraining.publishBriefing(), which also feeds
   the real calendar.
   ===================================================================== */
window.Briefing = (function(){
  let recTimer = null;
  let recSeconds = 0;
  let recState = 'idle'; // idle | recording | paused | stopped (stopped = finished, keeps its duration)
  let recorder, recording, audioStream;

  function fmt(sec){
    const m = Math.floor(sec/60), s = sec%60;
    return (m<10?'0':'')+m+':'+(s<10?'0':'')+s;
  }
  function updateStatus(){
    const statusEl = document.getElementById('brief-rec-status');
    const textEl = document.getElementById('brief-rec-text');
    if(statusEl){
      if(recState === 'idle'){
        statusEl.style.display = 'none';
      } else {
        statusEl.style.display = 'flex';
        const label = recState === 'paused' ? 'Paused — ' : recState === 'stopped' ? 'Recorded — ' : 'Recording — ';
        textEl.textContent = label + fmt(recSeconds);
        statusEl.querySelector('.dot').style.background = recState === 'recording' ? 'var(--danger-600)' : 'var(--warning-600, #b8860b)';
      }
    }
    if(window.LiveTraining) LiveTraining.updateBriefingPreview(); // keep the live preview's recording block in sync every tick
  }
  async function record(){
    if(recState === 'recording') return;
    if (window.LiveTraining?.academyApi) {
      try {
        if (recorder?.state === 'paused') {
          recorder.resume();
        } else {
          audioStream = await navigator.mediaDevices.getUserMedia({audio:true});
          recorder = new MediaRecorder(audioStream);
          const chunks = [];
          recording = new Promise((resolve, reject) => {
            recorder.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
            recorder.onstop = () => resolve(new Blob(chunks, {type: chunks[0]?.type}));
            recorder.onerror = () => reject(new Error('Audio recording failed.'));
          });
          recorder.start();
        }
      } catch (error) {
        audioStream?.getTracks().forEach(track => track.stop());
        App.stub(error.message || 'Microphone access is unavailable.');
        return;
      }
    }
    if(recState === 'stopped' || recState === 'idle') recSeconds = 0; // fresh recording — paused resumes instead
    recState = 'recording';
    clearInterval(recTimer);
    recTimer = setInterval(()=>{ recSeconds++; updateStatus(); }, 1000);
    updateStatus();
  }
  function pause(){
    if(recState !== 'recording') return;
    if (recorder?.state === 'recording') recorder.pause();
    recState = 'paused';
    clearInterval(recTimer);
    updateStatus();
  }
  function stop(){
    // Finishes the recording — keeps its duration, rather than discarding it.
    // A fresh call to record() after this starts a genuinely new recording from 0.
    if(recState === 'idle') return;
    if (recorder && recorder.state !== 'inactive') recorder.stop();
    audioStream?.getTracks().forEach(track => track.stop());
    recState = recSeconds > 0 ? 'stopped' : 'idle';
    clearInterval(recTimer);
    updateStatus();
  }
  function getRecordedSeconds(){ return recState === 'idle' ? 0 : recSeconds; }
  function resetRecording(){
    stop();
    recording = null;
    recState = 'idle';
    recSeconds = 0;
    updateStatus();
  }
  async function getAudio(){
    if (recState === 'recording' || recState === 'paused') stop();
    return recording;
  }

  const ROW_TEMPLATES = {
    specials: ()=> `<div class="field-group"><span class="field-label">Select item</span><select class="field-input brf-special-sel" onchange="LiveTraining.updateBriefingPreview()"><option value="">— select item —</option><option>Truffle Fries</option><option>Prawn Cocktail</option></select></div><div class="field-group"><span class="field-label">Any other specials</span><input class="field-input brf-special-txt" type="text" placeholder="Type a special…" oninput="LiveTraining.updateBriefingPreview()"></div>`,
    missing: ()=> `<div class="field-group"><span class="field-label">Missing items</span><select class="field-input brf-missing-sel" onchange="LiveTraining.updateBriefingPreview()"><option value="">— select item —</option></select></div><div class="field-group"><span class="field-label">Or add any other</span><input class="field-input brf-missing-txt" type="text" placeholder="Type an item…" oninput="LiveTraining.updateBriefingPreview()"></div>`,
    vip: ()=> `<div class="vip-row"><input class="field-input vip-name" type="text" placeholder="Name" oninput="LiveTraining.updateBriefingPreview()"><input class="field-input" type="text" placeholder="Special comment"><input class="field-input vip-tno" type="text" placeholder="T. No" oninput="LiveTraining.updateBriefingPreview()"><input class="field-input vip-pax" type="text" placeholder="PAX" oninput="LiveTraining.updateBriefingPreview()"></div>`
  };
  function addRow(kind){
    if(kind === 'vip'){
      document.getElementById('brief-vip-rows').insertAdjacentHTML('beforeend', ROW_TEMPLATES.vip());
      return;
    }
    const gridId = kind === 'specials' ? 'brief-specials-grid' : 'brief-missing-grid';
    const grid = document.getElementById(gridId);
    const wrap = document.createElement('div');
    wrap.className = 'grid2';
    wrap.style.marginTop = '10px';
    wrap.innerHTML = ROW_TEMPLATES[kind]();
    grid.insertAdjacentElement('afterend', wrap);
  }

  function toggleGoLive(){
    const isLive = document.getElementById('brief-golive-yes').checked;
    const btn = document.getElementById('brief-send-btn');
    if(btn) btn.textContent = isLive ? 'SEND' : 'SCHEDULE';
    const dateRow = document.getElementById('brf-date-row');
    if(dateRow) dateRow.style.display = isLive ? 'none' : 'block'; // only need to pick a date when NOT going live right now
  }

  return { record, pause, stop, getRecordedSeconds, getAudio, resetRecording, addRow, toggleGoLive };
})();

