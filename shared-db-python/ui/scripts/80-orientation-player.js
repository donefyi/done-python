(function(){
  const form = document.getElementById('academy-watch-gate');
  if(!form) return;

  const status = document.getElementById('academy-watch-status');
  const unlockedAction = document.querySelector('[data-watch-unlock]');
  const retry = document.getElementById('academy-watch-retry');
  let finishedVideo = null;
  let saving = false;

  async function save(){
    if(!finishedVideo || saving || !unlockedAction?.hidden) return;
    saving = true;
    retry.hidden = true;
    const body = new FormData(form);
    body.set('action', 'watch');
    body.set('duration', String(finishedVideo.duration));
    body.set('coverage', String(finishedVideo.coverage));
    try {
      const response = await fetch(form.action, { method: 'POST', body, credentials: 'same-origin' });
      const result = await response.json();
      if(!response.ok || !result.unlocked) throw new Error(result.error);
      unlockedAction.hidden = false;
      status.textContent = form.dataset.completeMessage || 'Video complete. You can now take the quiz.';
    } catch {
      status.textContent = 'Could not unlock the quiz. Try again.';
      retry.hidden = false;
    } finally {
      saving = false;
    }
  }

  function ended(duration, ranges){
    if(!Number.isFinite(duration) || duration <= 0) return;
    const ordered = ranges
      .map(([start, end])=>[Math.max(0, start), Math.min(duration, end)])
      .filter(([start, end])=>end > start)
      .sort(([a], [b])=>a - b);
    let coverage = 0;
    let previousEnd = 0;
    for(const [start, end] of ordered){
      coverage += Math.max(0, end - Math.max(start, previousEnd));
      previousEnd = Math.max(previousEnd, end);
    }
    if(coverage < duration - Math.min(0.75, duration * 0.02)){
      status.textContent = 'Watch the parts you skipped, then finish the video to unlock the quiz.';
      return;
    }
    finishedVideo = {duration, coverage};
    save();
  }

  form.addEventListener('submit', event=>event.preventDefault());
  retry.addEventListener('click', save);
  const video = document.getElementById('academy-native-video');
  if(video){
    video.addEventListener('ended', ()=>{
      const ranges = Array.from({length: video.played.length}, (_, index)=>[
        video.played.start(index), video.played.end(index),
      ]);
      ended(video.duration, ranges);
    });
    return;
  }

  const frame = document.getElementById('academy-youtube-video');
  if(!frame) return;
  let previous = null;
  let timer;
  const ranges = [];

  function sample(player){
    const position = player.getCurrentTime();
    const now = performance.now();
    if(previous){
      const elapsed = (now - previous.time) / 1000;
      const distance = position - previous.position;
      const rate = player.getPlaybackRate() || 1;
      if(distance > 0 && distance <= elapsed * rate + 0.15){
        const last = ranges[ranges.length - 1];
        if(last && last[1] === previous.position) last[1] = position;
        else ranges.push([previous.position, position]);
      }
    }
    previous = {time: now, position};
  }

  function attachPlayer(){
    new window.YT.Player(frame, {events: {
      onStateChange(event){
        clearInterval(timer);
        if(event.data === window.YT.PlayerState.ENDED){
          sample(event.target);
          ended(event.target.getDuration(), ranges);
        }
        previous = null;
        if(event.data === window.YT.PlayerState.PLAYING){
          sample(event.target);
          timer = setInterval(()=>sample(event.target), 200);
        }
      },
      onError(){
        clearInterval(timer);
        status.textContent = 'The embedded video could not load. Try refreshing this page.';
      },
    }});
  }

  if(window.YT?.Player) attachPlayer();
  else {
    const previousReady = window.onYouTubeIframeAPIReady;
    window.onYouTubeIframeAPIReady = ()=>{
      if(typeof previousReady === 'function') previousReady();
      attachPlayer();
    };
    const script = document.createElement('script');
    script.src = 'https://www.youtube.com/iframe_api';
    script.onerror = ()=>{ status.textContent = 'The embedded video could not load. Try refreshing this page.'; };
    document.head.append(script);
  }
})();
