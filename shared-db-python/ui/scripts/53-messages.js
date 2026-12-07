window.Messages = (function(){
  const MESSAGES = [
    { id:'event1', cat:'schedule', dateGroup:'Today', who:'Session Schedule', time:'3:58 PM', icon:'calendar', iconTxt:'📅',
      subject:"Wine Pairing Workshop — you're invited", preview:'Private Dining Room · Aug 21, 6:00 PM · tap to RSVP', unread:true,
      detailType:'event', event:{ mon:'AUG', day:'21', title:'Wine Pairing Workshop', sub:"You've been invited to a live session",
        location:'Private Dining Room', when:'August 21, 2026 · 6:00 PM', host:'Live Training' },
      sourceTag:{ icon:'📅', label:'Schedule', action:()=>{ App.switchView('livetraining'); LiveTraining.preview('Wine Pairing Workshop','Private Dining Room'); } } },

    { id:'commend1', cat:'recognition', dateGroup:'Today', who:'Peter Cowan', time:'7:13 AM', icon:'avatar', iconTxt:'PC',
      subject:"You've been commended 🏅", preview:'Dear Mark, I wanted to recognize…', unread:true,
      detailType:'quote', intro:"Great news — a teammate just recognized you. Commendations show up on your profile and in My Feed automatically.",
      quoteLabel:'The commendation', quote:'"Dear Mark, I wanted to recognize how you handled the walk-in party of fourteen last Friday — you kept the whole floor calm and every guest left happy."', quoteFrom:'— Peter Cowan',
      sourceTag:{ icon:'🏅', label:'Commendations', action:()=>Modals.open('commend') } },

    { id:'chat1', cat:'chat', dateGroup:'Yesterday', who:'Sally Rowe', time:'9:27 AM', icon:'avatar', iconTxt:'SR',
      subject:'Had a Chat logged 💬', preview:'Punctuality & morning huddle attendance…', unread:true,
      detailType:'quote', intro:'A private coaching note was logged after your conversation. Only you and Sally can see the full record.',
      quoteLabel:'What it was about', quote:'"Punctuality & morning huddle attendance — this check-in is overdue, so it needs a response."', quoteFrom:'— Logged by Mark Dickinson',
      sourceTag:{ icon:'💬', label:'Had A Chat', action:()=> HadAChat.openDetailPopup('sally') } },

    { id:'birthday1', cat:'system', dateGroup:'Yesterday', who:'Celebrations', time:'3:00 AM', icon:'birthday', iconTxt:'🎂',
      subject:'3 birthdays coming up', preview:"Here's who's celebrating in the next 45 days…", unread:true,
      detailType:'plain', intro:"A birthday post goes out to My Feed automatically on the day — but a personal note always means more.",
      extra:'Gary Howe — Aug 24 · Herman Hodge — Sep 3 · Nigel Glover — Sep 19' },

    { id:'session1', cat:'system', dateGroup:'Earlier', who:'Training Update', time:'Aug 12', icon:'system', iconTxt:'🆕',
      subject:'New session added to your program', preview:'A new module was just published to Menu / Product…', unread:true,
      detailType:'plain', intro:"A new session has just been published to your program. It's ready whenever you are — no need to wait for your next scheduled block.",
      sourceTag:{ icon:'🎓', label:'Training', action:()=> Training.goHome('menu') } },

    { id:'idea1', cat:'ideas', dateGroup:'Earlier', who:'Herman Hodge', time:'Aug 9', icon:'idea', iconTxt:'💡',
      subject:'Your idea got a response', preview:'Faster onboarding checklist — now In Review…', unread:true,
      detailType:'quote', intro:'Herman replied to your idea. Status has moved from "New" to "In Review" — you\'ll be notified again once it\'s actioned.',
      quoteLabel:'Faster onboarding checklist', quote:'"Really like this — let\'s pilot the QR-first version with the next cohort and compare completion time."', quoteFrom:'— Herman Hodge',
      sourceTag:{ icon:'💡', label:'My Ideas', action:()=>Modals.open('ideas') } },

    { id:'broadcast1', cat:'system', dateGroup:'Earlier', who:'Admin Broadcast', time:'Aug 5', icon:'broadcast', iconTxt:'📢',
      subject:'On hospitality standards', preview:'Sent to everyone at Done Team…', unread:false,
      detailType:'plain', intro:"Please review the updated hospitality standards ahead of next week's audit. The refreshed handbook section covers guest recovery, table-side etiquette, and the new complaint-escalation path.",
      metaOnly:'Sent to everyone at Done Team — The Way We Work' },

    { id:'session2', cat:'system', dateGroup:'Earlier', who:'Training Update', time:'Jul 30', icon:'system', iconTxt:'🆕',
      subject:'New session added to your program', preview:'A new module was just published to My Learning…', unread:false,
      detailType:'plain', intro:'A new session has just been published to your program.',
      sourceTag:{ icon:'🎓', label:'Training', action:()=> Training.goHome('orient') } },
  ];

  let activeId = null;
  let filter = 'all';
  let readState = {};

  function initials(name){ return name.split(' ').map(w=>w[0]).join('').slice(0,2).toUpperCase(); }

  function isUnread(m){
    if(readState[m.id] !== undefined) return !readState[m.id];
    return m.unread;
  }

  async function loadReadState(){
    const saved = await Store.get('messages_read_state');
    if(saved) readState = saved;
    renderAll();
  }

  function renderStream(){
    const el = document.getElementById('msg-stream');
    if(!el) return;
    const q = (document.getElementById('msg-search').value || '').toLowerCase().trim();
    const visible = MESSAGES.filter(m=>{
      if(filter === 'unread' && !isUnread(m)) return false;
      if(filter !== 'all' && filter !== 'unread' && m.cat !== filter) return false;
      if(q && !(m.subject.toLowerCase().includes(q) || m.who.toLowerCase().includes(q) || m.preview.toLowerCase().includes(q))) return false;
      return true;
    });
    let lastGroup = null, html = '';
    visible.forEach(m=>{
      if(m.dateGroup !== lastGroup){ html += `<div class="date-hdr">${m.dateGroup}</div>`; lastGroup = m.dateGroup; }
      const unread = isUnread(m);
      html += `<div class="msg-row ${unread?'unread':'read'} ${m.id===activeId?'selected':''}" onclick="Messages.openMessage('${m.id}')">
        <div class="row-ic ${m.icon}">${m.iconTxt}</div>
        <div class="row-main">
          <div class="row-top"><span class="who">${m.who}</span><span class="row-time">${m.time}</span></div>
          <div class="row-subj">${m.subject}</div>
          <div class="row-preview">${m.preview}</div>
        </div>
      </div>`;
    });
    el.innerHTML = html || '<div style="padding:30px 22px; color:var(--ink-400); font-size:12.5px;">Nothing matches here.</div>';
  }

  function renderCounts(){
    const badge = document.getElementById('msg-unread-badge');
    const unreadCount = MESSAGES.filter(isUnread).length;
    if(badge) badge.textContent = unreadCount + (unreadCount===1?' new':' new');
    document.querySelectorAll('#msg-pill-row .fpill').forEach(p=>{
      const f = p.dataset.f;
      if(f === 'all' || f === 'unread') return;
      const n = MESSAGES.filter(m=>m.cat===f).length;
      const existing = p.querySelector('.n');
      if(existing) existing.remove();
      p.insertAdjacentHTML('beforeend', ` <span class="n">${n}</span>`);
    });
    const allPill = document.querySelector('#msg-pill-row .fpill[data-f="all"] .n');
    if(allPill) allPill.textContent = MESSAGES.length;
  }

  function renderReaderContent(m){
    let body = '';
    if(m.detailType === 'event'){
      body = `<div class="event-block">
        <div class="event-top">
          <div class="event-date"><div class="mon">${m.event.mon}</div><div class="day">${m.event.day}</div></div>
          <div class="event-top-txt"><h3>${m.event.title}</h3><span>${m.event.sub}</span></div>
        </div>
        <div class="event-bottom">
          <div class="event-line"><span class="ic">📍</span>${m.event.location}</div>
          <div class="event-line"><span class="ic">🕘</span>${m.event.when}</div>
          <div class="event-line"><span class="ic">👤</span>Hosted by ${m.event.host}</div>
          <div class="rsvp-row" id="rsvp-${m.id}">
            <div class="rsvp-btn attending" onclick="Messages.rsvp('${m.id}',this)">✓ Attending</div>
            <div class="rsvp-btn" onclick="Messages.rsvp('${m.id}',this)">Maybe</div>
            <div class="rsvp-btn" onclick="Messages.rsvp('${m.id}',this)">Can't go</div>
          </div>
          <div class="cal-links"><div class="cal-link" onclick="App.stub('Add to Google Calendar')">📆 Add to Google Calendar</div><div class="cal-link" onclick="App.stub('Add to Apple Calendar')">🍎 Add to Apple Calendar</div></div>
        </div>
      </div>`;
    } else if(m.detailType === 'quote'){
      body = `<p>${m.intro}</p>
        <div class="quote-block"><div class="lbl">${m.quoteLabel}</div><p>${m.quote}</p><div class="from">${m.quoteFrom}</div></div>`;
    } else if(m.detailType === 'plain'){
      body = `<p>${m.intro}</p>${m.extra ? `<div class="quote-block"><div class="lbl">Upcoming</div><p style="font-style:normal;">${m.extra}</p></div>` : ''}`;
    }
    const replyBar = `<div class="reply-bar"><button class="reply-btn primary" onclick="App.stub('Reply')">↩ Reply</button><button class="reply-btn ghost" onclick="App.stub('Forward')">↪ Forward</button></div>`;

    const sourceTagHtml = m.sourceTag
      ? `<button class="source-tag" onclick="Messages.followSource('${m.id}')">${m.sourceTag.icon} ${m.sourceTag.label} →</button>`
      : '';
    const metaLine = m.metaOnly || (m.dateGroup + ' · ' + m.time);

    return `<div class="reader-wrap active" id="msg-reader-${m.id}">
      <div class="reader-top"><h1>${m.subject}</h1><div class="reader-actions"><div class="ra-btn" onclick="App.stub('Reply')">↩</div><div class="ra-btn" onclick="App.stub('Forward')">↪</div><div class="ra-btn" onclick="DeleteLog.softDelete('Messages', ${jsAttrStr(m.subject)}, 'From: '+${jsAttrStr(m.from||'')}); App.stub('Moved to the Log')">🗑</div></div></div>
      <div class="reader-meta">${sourceTagHtml}<span>${metaLine}</span></div>
      <div class="reader-body">${body}${replyBar}</div>
    </div>`;
  }

  function openMessage(id){
    const m = MESSAGES.find(x=>x.id===id);
    if(!m) return;
    activeId = id;
    if(isUnread(m)){
      readState[id] = true;
      Store.set('messages_read_state', readState);
    }
    document.getElementById('msg-reader-empty').style.display = 'none';
    document.getElementById('msg-reader-mount').innerHTML = renderReaderContent(m);
    renderStream();
    renderCounts();
  }

  function followSource(id){
    const m = MESSAGES.find(x=>x.id===id);
    if(m && m.sourceTag) m.sourceTag.action();
  }

  function rsvp(id, el){
    el.parentElement.querySelectorAll('.rsvp-btn').forEach(b=>b.classList.remove('attending'));
    el.classList.add('attending');
    App.stub('RSVP updated');
  }

  function setFilter(el, name){
    document.querySelectorAll('#msg-pill-row .fpill').forEach(p=>p.classList.remove('active'));
    el.classList.add('active');
    filter = name;
    renderStream();
  }

  function renderAll(){
    renderStream();
    renderCounts();
    if(activeId){
      document.getElementById('msg-reader-empty').style.display = 'none';
      document.getElementById('msg-reader-mount').innerHTML = renderReaderContent(MESSAGES.find(x=>x.id===activeId));
    } else {
      document.getElementById('msg-reader-empty').style.display = 'flex';
      document.getElementById('msg-reader-mount').innerHTML = '';
    }
  }

  document.getElementById('msg-search').addEventListener('input', renderStream);

  // ---- Compose ----
  let composeIsBroadcast = false;
  function openCompose(){
    composeIsBroadcast = false;
    document.getElementById('msg-type-dm').classList.add('active');
    document.getElementById('msg-type-broadcast').classList.remove('active');
    document.getElementById('msg-compose-to-label').textContent = 'To';
    document.getElementById('msg-compose-to').value = '';
    document.getElementById('msg-compose-subject').value = '';
    document.getElementById('msg-compose-body').value = '';
    document.getElementById('msg-compose-error').classList.remove('show');
    document.getElementById('msg-modal-backdrop').classList.add('open');
  }
  function closeCompose(){ document.getElementById('msg-modal-backdrop').classList.remove('open'); }
  document.getElementById('msg-modal-backdrop').addEventListener('click', e=>{
    if(e.target.id === 'msg-modal-backdrop') closeCompose();
  });
  function setComposeType(isBroadcast){
    composeIsBroadcast = isBroadcast;
    document.getElementById('msg-type-dm').classList.toggle('active', !isBroadcast);
    document.getElementById('msg-type-broadcast').classList.toggle('active', isBroadcast);
    document.getElementById('msg-compose-to-label').textContent = isBroadcast ? 'Send to (department / location)' : 'To';
  }
  function send(){
    const to = document.getElementById('msg-compose-to').value;
    const subject = document.getElementById('msg-compose-subject').value.trim();
    const body = document.getElementById('msg-compose-body').value.trim();
    if(!to || !subject || !body){
      document.getElementById('msg-compose-error').classList.add('show');
      return;
    }
    closeCompose();
    App.stub((composeIsBroadcast ? 'Broadcast' : 'Message') + ' sent to ' + to);
    Store.append('messages_sent', { to, subject, body, broadcast:composeIsBroadcast, date:new Date().toISOString() }, 30);
  }

  loadReadState();

  return { openMessage, followSource, rsvp, setFilter, openCompose, closeCompose, setComposeType, send };
})();

