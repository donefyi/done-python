/* =====================================================================
   MODALS module — Commendation / My Ideas / Had A Chat
   (global scrims, openable from any view via the rail)
   ===================================================================== */
window.Modals = (function(){
  const SCRIM_IDS = { commend:'cm-scrim', ideas:'ideas-scrim', notes:'notes-scrim', handbookaccept:'hb-accept-scrim', loggate:'lg-gate-scrim', franchisegate:'fg-gate-scrim', edituser:'eu-scrim', mergedept:'mergedept-scrim', moveprogram:'moveprogram-scrim' };
  function open(name){
    if(name === 'chat'){ App.switchView('hadachat'); return; }
    if(name === 'commend' && window.AcademyCommendations){ AcademyCommendations.open(); return; }
    if(name === 'ideas' && window.AcademyIdeas){ AcademyIdeas.open(); return; }
    if(name === 'notes' && window.AcademyNotes){ AcademyNotes.open(); return; }
    const id = SCRIM_IDS[name];
    if(id) document.getElementById(id).classList.add('open');
  }
  function close(name){
    const id = SCRIM_IDS[name];
    if(id) document.getElementById(id).classList.remove('open');
  }
  Object.entries(SCRIM_IDS).forEach(([name, id])=>{
    document.getElementById(id).addEventListener('click', (e)=>{
      if(e.target.id === id) close(name);
    });
  });

  // My Ideas category chips (cosmetic selection state)
  document.querySelectorAll('#ideas-scrim .mi-cat-chip').forEach(chip=>{
    chip.addEventListener('click', ()=>{
      document.querySelectorAll('#ideas-scrim .mi-cat-chip').forEach(c=>c.classList.remove('active'));
      chip.classList.add('active');
    });
  });

  function todayIso(){
    const d = new Date();
    return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
  }

  function nowStamp(){
    return new Date().toISOString().slice(0,19).replace('T',' ');
  }
  function today(){
    return new Date().toISOString().slice(0,10);
  }

  async function sendCommendation(){
    const msgEl = document.getElementById('cm-msg');
    const msg = msgEl.value.trim();
    if(!msg){ App.stub('Write a message first'); return; }
    const entry = { to:'Sulith Arachchige', from:'Mark Dickinson', subject:'Commendation', content: msg, date: nowStamp() };
    await Store.append('commendations', entry);
    const row = `<tr><td>*</td><td><div class="cm-log-person"><div class="a">${entry.to.split(' ').map(w=>w[0]).slice(0,2).join('')}</div>${entry.to}</div></td><td>${entry.from}</td><td><span class="cm-log-subject">Commendation</span></td><td class="cm-log-content">${msg.slice(0,40)}${msg.length>40?'…':''}</td><td class="cm-log-date">${entry.date}</td></tr>`;
    document.getElementById('cm-log-body').insertAdjacentHTML('afterbegin', row);
    msgEl.value = '';

    // Post it straight to My Feed too — the moment a commendation is
    // generated, it's live for everyone, not just logged in Settings.
    if(window.FeedComposer){
      FeedComposer.postToFeed({
        kind:'commendation', author: entry.from, role:'Founder', timeLabel:'Just now',
        text: `<b>Commended ${entry.to}</b><br>${msg}`,
      });
    }

    App.stub('Commendation sent to ' + entry.to + ' — now live on My Feed');
  }

  async function sendIdea(){
    const msgEl = document.getElementById('mi-msg');
    const msg = msgEl.value.trim();
    if(!msg){ App.stub('Write your idea first'); return; }
    const cat = document.querySelector('#ideas-scrim .mi-cat-chip.active')?.textContent || 'General';
    const anon = document.getElementById('mi-anon').checked;
    const entry = { text: msg, category: cat, anon, date: today() };
    await Store.append('ideas', entry);
    const row = `<div class="mi-idea-row"><div class="mi-idea-top"><div class="mi-idea-text">${msg}</div><div class="mi-status-pill new"><span class="d"></span>New</div></div><div class="mi-idea-meta"><span class="mi-idea-cat">${cat}</span><span class="mi-idea-date">${entry.date}</span><div class="mi-idea-votes">👍 0</div></div></div>`;
    document.getElementById('mi-idea-list').insertAdjacentHTML('afterbegin', row);
    const countEl = document.getElementById('mi-count');
    const n = document.querySelectorAll('#mi-idea-list .mi-idea-row').length;
    countEl.textContent = n + ' submitted';
    msgEl.value = '';
    App.stub('Idea submitted' + (anon ? ' anonymously' : ''));
  }

  async function loadPersisted(){
    const commends = document.getElementById('cm-scrim').dataset.commendationUrl ? [] : await Store.get('commendations');
    if(commends && commends.length){
      const body = document.getElementById('cm-log-body');
      commends.slice().reverse().forEach(e=>{
        const row = `<tr><td>*</td><td><div class="cm-log-person"><div class="a">${e.to.split(' ').map(w=>w[0]).slice(0,2).join('')}</div>${e.to}</div></td><td>${e.from}</td><td><span class="cm-log-subject">Commendation</span></td><td class="cm-log-content">${e.content.slice(0,40)}${e.content.length>40?'…':''}</td><td class="cm-log-date">${e.date}</td></tr>`;
        body.insertAdjacentHTML('afterbegin', row);
      });
    }
    const ideas = document.getElementById('ideas-scrim').dataset.ideasUrl ? [] : await Store.get('ideas');
    if(ideas && ideas.length){
      const list = document.getElementById('mi-idea-list');
      ideas.slice().reverse().forEach(e=>{
        const row = `<div class="mi-idea-row"><div class="mi-idea-top"><div class="mi-idea-text">${e.text}</div><div class="mi-status-pill new"><span class="d"></span>New</div></div><div class="mi-idea-meta"><span class="mi-idea-cat">${e.category}</span><span class="mi-idea-date">${e.date}</span><div class="mi-idea-votes">👍 0</div></div></div>`;
        list.insertAdjacentHTML('afterbegin', row);
      });
      document.getElementById('mi-count').textContent = document.querySelectorAll('#mi-idea-list .mi-idea-row').length + ' submitted';
    }
  }
  loadPersisted();

  return { open, close, sendCommendation, sendIdea };
})();

