/* =====================================================================
   PLAYER module — generic play/pause + simulated progress for the
   two demo video players (Orientation session, Wiki article)
   ===================================================================== */
window.Player = (function(){
  const timers = {};

  function fmt(sec){
    const m = Math.floor(sec/60), s = Math.floor(sec%60);
    return m+':'+(s<10?'0':'')+s;
  }

  function toggle(playerId){
    const root = document.getElementById(playerId);
    if(!root) return;
    const playBtns = root.querySelectorAll('[data-act="play"]');
    const scrubFill = root.querySelector('.vp-scrub i');
    const isPlaying = root.dataset.playing === 'true';

    if(isPlaying){
      clearInterval(timers[playerId]);
      root.dataset.playing = 'false';
      playBtns.forEach(b=>b.textContent = '▶');
      return;
    }

    root.dataset.playing = 'true';
    playBtns.forEach(b=>b.textContent = '⏸');
    const total = 384; // 6:24 demo runtime
    let elapsed = parseFloat(root.dataset.elapsed || '0');

    timers[playerId] = setInterval(()=>{
      elapsed += 2; // speed up for demo purposes
      if(elapsed >= total){
        elapsed = total;
        clearInterval(timers[playerId]);
        root.dataset.playing = 'false';
        root.dataset.watched = 'true';
        playBtns.forEach(b=>b.textContent = '▶');
        if(window.Quiz) Quiz.onVideoComplete(playerId);
        else App.stub('Video complete');
      }
      root.dataset.elapsed = elapsed;
      if(scrubFill) scrubFill.style.width = (elapsed/total*100)+'%';

      const elapsedEl = root.querySelector('[data-role="elapsed"]');
      const countdownEl = root.querySelector('.vp-time:not([data-role])');
      if(elapsedEl) elapsedEl.textContent = fmt(elapsed);
      if(countdownEl) countdownEl.textContent = '-'+fmt(total-elapsed);
    }, 400);
  }

  function seek(playerId, evt){
    const root = document.getElementById(playerId);
    const scrub = root.querySelector('.vp-scrub');
    if(scrub.dataset.locked === 'true'){
      App.stub("This video can't be skipped ahead — watch it through to unlock the quiz");
      return;
    }
    const rect = scrub.getBoundingClientRect();
    const pct = Math.max(0, Math.min(1, (evt.clientX - rect.left) / rect.width));
    root.dataset.elapsed = Math.round(pct * 384);
    scrub.querySelector('i').style.width = (pct*100)+'%';
    const countdownEl = root.querySelector('.vp-time:not([data-role])');
    if(countdownEl) countdownEl.textContent = '-'+fmt(384 - root.dataset.elapsed);
  }

  document.querySelectorAll('.video-player').forEach(root=>{
    root.querySelectorAll('[data-act="play"]').forEach(btn=>{
      btn.addEventListener('click', ()=> toggle(root.id));
    });
    root.querySelectorAll('[data-act="mute"]').forEach(btn=>{
      btn.addEventListener('click', ()=>{
        const muted = btn.textContent === '🔇';
        btn.textContent = muted ? '🔊' : '🔇';
      });
    });
    root.querySelectorAll('[data-act="loop"], [data-act="full"]').forEach(btn=>{
      btn.addEventListener('click', ()=> App.stub(btn.dataset.act === 'full' ? 'Fullscreen' : 'Loop'));
    });
    const scrub = root.querySelector('.vp-scrub');
    if(scrub) scrub.addEventListener('click', (e)=> seek(root.id, e));
  });

  function hasWatched(playerId){
    const root = document.getElementById(playerId);
    return !!(root && root.dataset.watched === 'true');
  }

  return { toggle, hasWatched };
})();

