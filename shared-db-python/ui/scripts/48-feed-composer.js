/* =====================================================================
   FEED COMPOSER — DM / News / Photo / Video / Session
   One modal, five bodies. DM stays private (never hits the public feed).
   News/Photo/Video/Session all render as real post cards, persisted via
   Store so they survive reload. Posting a Session also "notifies" every
   user (simulated: a rail badge + a Home message entry) and the posted
   session card itself reuses the platform's real navigation so clicking
   it actually takes you into that session, same as anywhere else.
   ===================================================================== */
window.FeedComposer = (function(){
  const DM_DIRECTORY = ['Sally Rowe','Peter Cowan','Harry Lime','Michale Powers','Nigel Glover','Herman Hodge','Fred Flintstone','Peter Row','Gary Howe'];

  const STATIC_SESSIONS = [
    { id:'lt-new-menu', kind:'live', title:'New Menu Walkthrough', meta:'Live Training · Main Kitchen', location:'Main Kitchen' },
    { id:'lt-wine', kind:'live', title:'Wine Pairing Workshop', meta:'Live Training · Private Dining Room', location:'Private Dining Room' },
    { id:'lt-fire', kind:'live', title:'Fire Safety Refresher', meta:'Live Training · Training Room B', location:'Training Room B' },
    { id:'lt-launch', kind:'live', title:'New Menu Launch Briefing', meta:'Live Training · Main Dining Room', location:'Main Dining Room' },
    { id:'orient-software', kind:'orient', title:'Learning our software Orientation', meta:'My Learning · Orientation session', location:'' },
  ];

  let currentType = null;
  let selectedUsers = [];
  let selectedSession = null;
  let uploadedMedia = null; // { dataUrl, kind }

  function initials(name){ return name.split(' ').map(w=>w[0]).join('').slice(0,2).toUpperCase(); }
  function nowMeta(){ return 'Just now'; }

  async function allSessions(){
    const live = await Store.get('live_sessions');
    const dynamic = (live || []).map((s,i)=>({ id:'live-dyn-'+i, kind:'live', title:s.title, meta:'Live Training · '+(s.location||'TBD'), location:s.location }));
    return [...dynamic, ...STATIC_SESSIONS];
  }

  const TYPE_META = {
    dm:      { icon:'✉', title:'Direct Message', sub:'Only visible to you and who you send it to' },
    news:    { icon:'📰', title:'Post News', sub:'A broadcast — every user on the platform will see this in their feed' },
    photo:   { icon:'🖼', title:'Share a Photo', sub:'Posted to your feed for everyone to see, like Instagram' },
    video:   { icon:'🎬', title:'Share a Video', sub:'Posted to your feed for everyone to see' },
    session: { icon:'●', title:'Share a Session', sub:'Post an existing session — everyone gets notified, and can join straight from the feed' },
  };

  async function open(type){
    currentType = type;
    selectedUsers = [];
    selectedSession = null;
    uploadedMedia = null;
    const meta = TYPE_META[type];
    document.getElementById('fc-icon').textContent = meta.icon;
    document.getElementById('fc-title').textContent = meta.title;
    document.getElementById('fc-subtitle').textContent = meta.sub;
    await renderBody();
    document.getElementById('feed-composer-scrim').classList.add('open');
  }
  function close(){
    document.getElementById('feed-composer-scrim').classList.remove('open');
  }
  document.getElementById('feed-composer-scrim').addEventListener('click', e=>{
    if(e.target.id === 'feed-composer-scrim') close();
  });

  async function renderBody(){
    const body = document.getElementById('fc-body');
    if(currentType === 'dm'){
      body.innerHTML = `
        <span class="gm-field-label">Who's this for?</span>
        <div class="fc-user-grid" id="fc-user-grid">
          ${DM_DIRECTORY.map(name=>`<div class="fc-user-chip" onclick="FeedComposer.toggleUser(this,'${name}')"><span class="a">${initials(name)}</span>${name}</div>`).join('')}
        </div>
        <div class="fc-error" id="fc-error">Pick at least one person and write a message.</div>
        <span class="gm-field-label">Message</span>
        <div class="gm-msg-card"><textarea id="fc-text" placeholder="Write a direct message…"></textarea></div>
        <div class="fc-type-banner"><span class="ic">🔒</span><span>Private — this won't appear on the public feed, only the people you pick will see it.</span></div>
        <div style="display:flex; justify-content:flex-end; margin-top:6px;"><button class="gm-send-btn" onclick="FeedComposer.submit()">Send</button></div>`;
    } else if(currentType === 'news'){
      body.innerHTML = `
        <span class="gm-field-label">Headline</span>
        <input class="fc-input" id="fc-title-input" type="text" placeholder="e.g. New Franchise Manuals module is live" style="width:100%; padding:11px 13px; border-radius:10px; border:1px solid var(--line); font-size:13px; margin-bottom:16px; outline:none;">
        <span class="gm-field-label">Details</span>
        <div class="gm-msg-card"><textarea id="fc-text" placeholder="What's the announcement?"></textarea></div>
        <div class="fc-error" id="fc-error">Add a headline and some details first.</div>
        <div class="fc-type-banner"><span class="ic">📢</span><span>Broadcast — every user on the platform sees this at the top of their feed.</span></div>
        <div style="display:flex; justify-content:flex-end; margin-top:6px;"><button class="gm-send-btn" onclick="FeedComposer.submit()">Post News</button></div>`;
    } else if(currentType === 'photo' || currentType === 'video'){
      const isVideo = currentType === 'video';
      body.innerHTML = `
        <div class="fc-upload-drop" id="fc-drop" onclick="document.getElementById('fc-file').click()">
          <span class="ic">${isVideo?'🎬':'🖼'}</span>
          <div class="lbl">Click to upload a ${isVideo?'video':'photo'}</div>
          <div class="sub">${isVideo?'MP4/MOV under ~2MB for this demo':'JPG/PNG under ~1.5MB'}</div>
        </div>
        <input type="file" id="fc-file" accept="${isVideo?'video/*':'image/*'}" style="display:none;" onchange="FeedComposer.handleUpload(event)">
        <div class="fc-error" id="fc-error">Add a ${isVideo?'video':'photo'} before posting.</div>
        <span class="gm-field-label">Caption</span>
        <div class="gm-msg-card"><textarea id="fc-text" placeholder="Say something about it…"></textarea></div>
        <div class="fc-type-banner"><span class="ic">${isVideo?'🎬':'🖼'}</span><span>Posted publicly to your feed — everyone can like and comment, like Instagram.</span></div>
        <div style="display:flex; justify-content:flex-end; margin-top:6px;"><button class="gm-send-btn" onclick="FeedComposer.submit()">Post</button></div>`;
    } else if(currentType === 'session'){
      const sessions = await allSessions();
      body.innerHTML = `
        <span class="gm-field-label">Pick an existing session</span>
        <div class="fc-session-list" id="fc-session-list">
          ${sessions.map(s=>`<div class="fc-session-row" data-id="${s.id}" onclick="FeedComposer.selectSession('${s.id}')"><div class="ic">${s.kind==='orient'?'🎓':'🎥'}</div><div class="txt"><b>${s.title}</b><span>${s.meta}</span></div></div>`).join('')}
        </div>
        <div class="fc-error" id="fc-error">Pick a session to share first.</div>
        <span class="gm-field-label">Add a note (optional)</span>
        <div class="gm-msg-card"><textarea id="fc-text" placeholder="Why should people join this one?"></textarea></div>
        <div class="fc-notify-note"><span>🔔</span><span>Posting this sends a <b>notification to every user</b> — app, phone, and web — and lets them join straight from the feed.</span></div>
        <div style="display:flex; justify-content:flex-end; margin-top:10px;"><button class="gm-send-btn" onclick="FeedComposer.submit()">Share Session</button></div>`;
      window._fcSessions = sessions;
    }
  }

  function toggleUser(el, name){
    const idx = selectedUsers.indexOf(name);
    if(idx === -1){ selectedUsers.push(name); el.classList.add('active'); }
    else{ selectedUsers.splice(idx,1); el.classList.remove('active'); }
  }

  function selectSession(id){
    selectedSession = id;
    document.querySelectorAll('#fc-session-list .fc-session-row').forEach(r=>{
      r.classList.toggle('active', r.dataset.id === id);
    });
  }

  function handleUpload(evt){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    const isVideo = currentType === 'video';
    const cap = isVideo ? 2000000 : 1500000;
    if(file.size > cap){
      App.stub('That file is a bit large for this demo — try something under ' + (isVideo?'2MB':'1.5MB'));
      return;
    }
    const reader = new FileReader();
    reader.onload = ()=>{
      uploadedMedia = { dataUrl: reader.result, kind: currentType };
      const drop = document.getElementById('fc-drop');
      if(isVideo){
        drop.innerHTML = `<video class="fc-upload-preview" src="${reader.result}" controls></video>`;
      } else {
        drop.innerHTML = `<img class="fc-upload-preview" src="${reader.result}" alt="Upload preview">`;
      }
    };
    reader.readAsDataURL(file);
  }

  function showError(){
    const el = document.getElementById('fc-error');
    if(el) el.classList.add('show');
  }

  function renderPostCard(post){
    const initialsStr = initials(post.author);
    let mediaBlock = '';
    let ctaBlock = '';
    let typeTag = '';
    if(post.kind === 'news'){
      typeTag = '<span class="type-tag news">📢 Announcement</span>';
    } else if(post.kind === 'commendation'){
      typeTag = '<span class="type-tag badge">🏅 Commendation</span>';
    } else if(post.kind === 'photo'){
      mediaBlock = `<div class="post-media-wrap"><img src="${post.media}" style="width:100%; border-radius:12px; display:block;" alt=""></div>`;
    } else if(post.kind === 'video'){
      mediaBlock = `<div class="post-media-wrap"><video src="${post.media}" controls style="width:100%; border-radius:12px; display:block;"></video></div>`;
      typeTag = '<span class="type-tag session">🎬 Video</span>';
    } else if(post.kind === 'session'){
      typeTag = '<span class="type-tag session">🎥 Session</span>';
      ctaBlock = `<div class="post-session-card" onclick="FeedComposer.takeSession('${post.sessionId}')">
        <div class="ic">${post.sessionKind==='orient'?'🎓':'▶'}</div>
        <div class="txt"><b>${post.sessionTitle}</b><span>${post.sessionMeta}</span></div>
        <div class="go">Join →</div>
      </div>`;
    }
    return `<div class="card post">
      <div class="post-head">
        <div class="avatar sm">${initialsStr}</div>
        <div class="post-author"><b>${post.author} ${typeTag}</b><div class="post-meta">${post.role} · ${post.timeLabel}</div></div>
        <div class="post-menu">⋯</div>
      </div>
      ${post.text ? `<div class="post-text">${post.text}</div>` : ''}
      ${ctaBlock}
      ${mediaBlock}
      <div class="react-summary"><div class="hearts"><div class="stack"><span>👍</span></div> 0 reactions</div><div>0 comments</div></div>
      <div class="post-actions"><div class="pa-btn"><span class="ic">🤍</span>Like</div><div class="pa-btn"><span class="ic">💬</span>Comment</div><div class="pa-btn"><span class="ic">↗</span>Share</div></div>
      <div class="comment-row"><div class="avatar sm">MD</div><div class="comment-input">Write a comment…</div><div class="comment-emoji">🙂</div></div>
    </div>`;
  }

  async function notifyEveryone(sessionTitle){
    const badge = document.getElementById('feed-badge');
    if(badge){
      const current = parseInt(badge.textContent) || 0;
      const next = current + 1;
      badge.textContent = next > 9 ? '9+' : next;
      badge.classList.add('show');
    }
    const msgList = document.getElementById('home-msg-list');
    if(msgList){
      const row = `<div class="msg-row unread"><div class="msg-ico session">▶</div><div class="msg-body"><div class="msg-title">New session on My Feed</div><div class="msg-sub">Mark Dickinson shared "${sessionTitle}" — tap to join</div></div><div class="msg-link" onclick="App.switchView('feed')">Read more</div></div>`;
      msgList.insertAdjacentHTML('afterbegin', row);
    }
  }

  async function takeSession(sessionId){
    const sessions = window._fcSessions || await allSessions();
    const s = sessions.find(x=>x.id===sessionId) || STATIC_SESSIONS.find(x=>x.id===sessionId);
    if(!s) return;
    if(s.kind === 'orient'){
      Training.goHome('orient');
      Training.switchOrient(document.getElementById('orient-tab-session'), 'session');
    } else {
      App.switchView('livetraining');
      LiveTraining.preview(s.title, s.location || 'TBD');
    }
  }

  function submit(){
    const textEl = document.getElementById('fc-text');
    const text = textEl ? textEl.value.trim() : '';

    if(currentType === 'dm'){
      if(!selectedUsers.length || !text){ showError(); return; }
      const dm = { to: selectedUsers.slice(), text, date: new Date().toISOString() };
      close();
      App.stub('Sent to ' + selectedUsers.join(', '));
      Store.append('feed_dms', dm, 30);
      return;
    }

    if(currentType === 'news'){
      const titleEl = document.getElementById('fc-title-input');
      const title = titleEl ? titleEl.value.trim() : '';
      if(!title || !text){ showError(); return; }
      const post = { kind:'news', author:'Mark Dickinson', role:'Founder', timeLabel:nowMeta(), text: `<b>${title}</b><br>${text}` };
      document.getElementById('feed-post-list').insertAdjacentHTML('afterbegin', renderPostCard(post));
      close();
      App.stub('Posted to My Feed — everyone will see this');
      Store.append('feed_posts', post, 20);
      return;
    }

    if(currentType === 'photo' || currentType === 'video'){
      if(!uploadedMedia){ showError(); return; }
      const post = { kind: currentType, author:'Mark Dickinson', role:'Founder', timeLabel:nowMeta(), text, media: uploadedMedia.dataUrl };
      document.getElementById('feed-post-list').insertAdjacentHTML('afterbegin', renderPostCard(post));
      close();
      App.stub('Posted to My Feed');
      Store.append('feed_posts', post, 20);
      return;
    }

    if(currentType === 'session'){
      if(!selectedSession){ showError(); return; }
      const sessions = window._fcSessions || [];
      const s = sessions.find(x=>x.id===selectedSession);
      if(!s) return;
      const post = { kind:'session', author:'Mark Dickinson', role:'Founder', timeLabel:nowMeta(), text, sessionId:s.id, sessionTitle:s.title, sessionMeta:s.meta, sessionKind:s.kind };
      document.getElementById('feed-post-list').insertAdjacentHTML('afterbegin', renderPostCard(post));
      close();
      notifyEveryone(s.title);
      App.stub('Shared "' + s.title + '" — notification sent to all users');
      Store.append('feed_posts', post, 20);
      return;
    }
  }

  async function loadPersisted(){
    const posts = await Store.get('feed_posts');
    if(!posts || !posts.length) return;
    const list = document.getElementById('feed-post-list');
    posts.slice().reverse().forEach(p=> list.insertAdjacentHTML('afterbegin', renderPostCard(p)));
  }
  loadPersisted();

  // Public entry point for other modules to post directly to My Feed in
  // real time — same rendering, same persistence, same 20-post cap as
  // everything composed through the Feed composer itself.
  function postToFeed(post){
    const list = document.getElementById('feed-post-list');
    if(list) list.insertAdjacentHTML('afterbegin', renderPostCard(post));
    Store.append('feed_posts', post, 20);
  }

  return { open, close, toggleUser, selectSession, handleUpload, submit, takeSession, postToFeed };
})();

/* =====================================================================
   HAD A CHAT — full follow-up tracking dashboard.
   Own persisted store ('hadachat_records'), own directory, own status
   lifecycle (open → due → overdue → verified/hr), computed live off the
   real current date so nothing here ever shows a stale "today".
   ===================================================================== */
/* =====================================================================
   MESSAGES — unified inbox, opened from the mail icon (✉) in the user
   info panel across every page. Real deep links into the actual features
   (Live Training, Commendations, Had A Chat, My Ideas, Training) rather
   than stubs — including opening one specific, real Had A Chat record.
   ===================================================================== */
/* =====================================================================
   MASTER DASHBOARD — cross-brand control panel, plus account-wide
   Exam Grade settings (passing grades & minimum question counts).
   ===================================================================== */
