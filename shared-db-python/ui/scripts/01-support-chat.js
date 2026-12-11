/* =====================================================================
   SUPPORT CHAT — the real "Chat with support" widget. AI answers first
   (mirroring the description on the Live Help admin panel exactly);
   escalates to a live agent when it hits a known bug pattern, runs out
   of ideas, or the person just asks for a human. Persists through
   Store under 'support_conversations' — the same key and shape the
   Master Admin's Live Help panel reads from, so a real conversation
   here is structurally ready to show up there.
   ===================================================================== */
window.SupportChat = (function(){
  const STORE_KEY = 'support_conversations';
  const ME = { name:'Mark Dickinson', initials:'MD', context:'Done Team — The Way We Work' };

  const TOPIC_REPLIES = {
    quiz: "The quiz unlocks once the video has played all the way through without skipping ahead. Have you tried watching it start to finish without fast-forwarding?",
    certificate: "That's usually a browser-specific PDF issue — it's most common on Safari. Chrome or Firefox should work as a quick fix in the meantime. I've flagged this as a known bug pattern and brought in the team.",
    language: "Yes — DONE supports Arabic alongside English and other languages. It's set per account under Settings, and switches the whole learner experience, not just labels.",
  };
  const WIKI_KEYWORDS = [
    { re:/checklist/i, id:'checklists', title:'Filling in a checklist' },
    { re:/live training|schedule.*session/i, id:'live-training', title:'Scheduling a Live Training session' },
    { re:/briefing/i, id:'daily-briefing', title:"Recording today's Daily Briefing" },
    { re:/had a chat|coaching/i, id:'had-a-chat-log', title:'Logging a Had a Chat conversation' },
    { re:/department|program/i, id:'dept-programs', title:'How to create departments and programs' },
    { re:/orientation/i, id:'orientation-setup', title:'Setting up your first Orientation program' },
    { re:/verif/i, id:'live-verification', title:'How QR live verification actually works' },
    { re:/\bflag/i, id:'flag-session', title:'When and how to flag a session' },
    { re:/\bfeed\b|\bpost\b/i, id:'my-feed', title:'Posting an update to My Feed' },
    { re:/brand/i, id:'brand-admin', title:"Opening a brand's control center" },
  ];

  let convo = null;

  function sleep(ms){ return new Promise(r=>setTimeout(r, ms)); }
  function nowTime(){
    const d = new Date();
    let h = d.getHours(), m = d.getMinutes();
    const ampm = h >= 12 ? 'PM' : 'AM';
    h = h % 12 || 12;
    return h + ':' + (m<10?'0':'') + m + ' ' + ampm;
  }
  function newId(){ return 'sc-' + Date.now().toString(36) + Math.random().toString(36).slice(2,7); }

  function classify(text){
    const t = text.toLowerCase();
    if(/\b(human|agent|real person|someone|talk to)\b/.test(t)) return 'human';
    if(/\bquiz\b|unlock/.test(t)) return 'quiz';
    if(/\bcertificate\b|\bpdf\b|\bdownload\b/.test(t)) return 'certificate';
    if(/\barabic\b|\blanguage\b|translat/.test(t)) return 'language';
    if(/\bstill\b|not work|didn'?t work|doesn'?t work/.test(t)) return 'negative';
    return null;
  }
  function findWikiMatch(text){ return WIKI_KEYWORDS.find(k=>k.re.test(text)) || null; }

  async function saveConvo(c){
    c.updatedAt = Date.now();
    const list = (await Store.get(STORE_KEY, true)) || [];
    const idx = list.findIndex(x=>x.id===c.id);
    if(idx>=0) list[idx] = c; else list.unshift(c);
    await Store.set(STORE_KEY, list, true);
    await Store.set('my_support_convo', c);
  }

  async function getOrCreateConvo(){
    if(convo) return convo;
    const mine = await Store.get('my_support_convo');
    if(mine && mine.status !== 'resolved'){ convo = mine; return convo; }
    convo = {
      id: newId(), name: ME.name, initials: ME.initials, context: ME.context,
      origin: 'app', status: 'ai', category: 'General', unmatched: 0,
      messages: [{ from:'ai', text:"Hi! I'm the DONE assistant — ask me anything and I'll do my best to help. If I can't, I'll bring in a real person from the team.", time: nowTime() }],
    };
    await saveConvo(convo);
    return convo;
  }

  function statusLabel(){
    if(convo.status === 'escalated') return { cls:'escalated', text:'🙋 A live agent has been looped in — they\'ll reply here' };
    if(convo.status === 'resolved') return { cls:'resolved', text:'✅ Marked resolved' };
    return { cls:'ai', text:'🤖 AI Assistant is answering' };
  }

  function renderThread(){
    const body = document.getElementById('sc-thread');
    if(!body) return;
    body.innerHTML = convo.messages.map(m=>{
      if(m.from === 'event') return `<div class="sc-event">${m.text}</div>`;
      const who = m.from === 'user' ? ME.name : (m.from === 'agent' ? 'A teammate' : '🤖 AI Assistant');
      return `<div class="sc-row ${m.from}"><div class="sc-sender">${who}</div><div class="sc-bubble">${m.text}</div></div>`;
    }).join('');
    if(convo._wikiSuggestion){
      body.insertAdjacentHTML('beforeend', `<div class="sc-row ai"><div class="sc-wiki-link" onclick="SupportChat.openWikiSuggestion()">📖 Open in Wiki</div></div>`);
    }
    const status = statusLabel();
    const statusEl = document.getElementById('sc-status');
    if(statusEl){ statusEl.className = 'sc-status ' + status.cls; statusEl.textContent = status.text; }
    body.scrollTop = body.scrollHeight;
  }

  function showTyping(){
    const body = document.getElementById('sc-thread');
    if(!body) return;
    body.insertAdjacentHTML('beforeend', `<div class="sc-typing" id="sc-typing-row"><span></span><span></span><span></span></div>`);
    body.scrollTop = body.scrollHeight;
  }
  function hideTyping(){ const t = document.getElementById('sc-typing-row'); if(t) t.remove(); }

  async function handleUserMessage(text){
    if(!convo) await getOrCreateConvo();
    convo._wikiSuggestion = null;
    convo.messages.push({ from:'user', text, time: nowTime() });
    renderThread();
    showTyping();
    await sleep(650 + Math.random()*450);
    hideTyping();

    const cls = classify(text);
    let reply, escalate = false;

    if(cls === 'human'){
      reply = "Of course — bringing in someone from the team now. They'll pick this up right here.";
      escalate = true;
    } else if(cls === 'certificate'){
      reply = TOPIC_REPLIES.certificate;
      convo.category = 'Bug Report';
      escalate = true;
    } else if(cls === 'quiz'){
      reply = TOPIC_REPLIES.quiz;
      convo.category = 'Quiz';
      convo.lastTopic = 'quiz';
    } else if(cls === 'language'){
      reply = TOPIC_REPLIES.language;
      convo.category = 'General';
    } else if(cls === 'negative' && convo.lastTopic){
      reply = "I'm sorry that didn't fix it! Let me bring in a live agent who can check your account directly.";
      escalate = true;
    } else {
      const match = findWikiMatch(text);
      if(match){
        reply = `Good news — there's a full walkthrough for that. Want me to open "${match.title}" in the Wiki?`;
        convo._wikiSuggestion = match.id;
      } else {
        reply = "Got it — let me look into that. Could you tell me a bit more about what you're seeing?";
      }
      convo.unmatched = (convo.unmatched||0) + 1;
      if(convo.unmatched >= 2){
        reply = "I'm not confident I can solve this one on my own — let me bring in someone from the team.";
        escalate = true;
      }
    }

    convo.messages.push({ from:'ai', text: reply, time: nowTime() });
    if(escalate){
      convo.status = 'escalated';
      convo.messages.push({ from:'event', text:'🙋 Escalated to Live Agent', time: nowTime() });
    }
    renderThread();
    await saveConvo(convo);
  }

  async function send(){
    const input = document.getElementById('sc-input');
    const text = (input.value || '').trim();
    if(!text) return;
    input.value = '';
    input.style.height = 'auto';
    document.getElementById('sc-send-btn').disabled = true;
    await handleUserMessage(text);
    document.getElementById('sc-send-btn').disabled = false;
    input.focus();
  }

  function onInputKey(e){
    if(e.key === 'Enter' && !e.shiftKey){ e.preventDefault(); send(); }
  }

  function openWikiSuggestion(){
    const id = convo && convo._wikiSuggestion;
    if(!id) return;
    close();
    if(window.Wiki) Wiki.openArticle(id);
    else App.switchView('wiki');
  }

  function ensurePanel(){
    if(document.getElementById('sc-scrim')) return;
    const el = document.createElement('div');
    el.id = 'sc-scrim';
    el.innerHTML = `
      <div class="sc-panel" onclick="event.stopPropagation()">
        <div class="sc-head">
          <div class="sc-head-txt"><b>Chat with support</b><span>Usually replies in under 10 seconds</span></div>
          <button class="sc-close" onclick="SupportChat.close()">✕</button>
        </div>
        <div class="sc-status ai" id="sc-status"></div>
        <div class="sc-thread" id="sc-thread"></div>
        <div class="sc-foot">
          <textarea class="sc-input" id="sc-input" rows="1" placeholder="Type a message…" onkeydown="SupportChat.onInputKey(event)" oninput="this.style.height='auto'; this.style.height=this.scrollHeight+'px';"></textarea>
          <button class="sc-send" id="sc-send-btn" onclick="SupportChat.send()">➤</button>
        </div>
      </div>`;
    el.addEventListener('click', close);
    document.body.appendChild(el);
  }

  async function open(){
    ensurePanel();
    document.getElementById('sc-scrim').classList.add('open');
    await getOrCreateConvo();
    renderThread();
    setTimeout(()=> document.getElementById('sc-input').focus(), 100);
  }
  function close(){
    const el = document.getElementById('sc-scrim');
    if(el) el.classList.remove('open');
  }

  return { open, close, send, onInputKey, openWikiSuggestion };
})();

/* =====================================================================
   DELETE LOG — nothing in the platform is ever hard-deleted from the
   UI directly. Every delete action across every module routes through
   DeleteLog.softDelete(), which records it here first. The item only
   truly disappears when an Admin purges it from this log. Restore is
   available wherever the calling module supplied a restore closure.
   ===================================================================== */
/* =====================================================================
   LOGIN HISTORY POPOVER — hover the clock icon on any user row to see
   their recent logins, duration, and IP. Single shared popover element
   positioned via JS (fixed) so it never clips inside a scrolling table.
   ===================================================================== */
(function(){
  function ensurePopover(){
    let el = document.getElementById('login-history-popover');
    if(!el){
      el = document.createElement('div');
      el.id = 'login-history-popover';
      el.className = 'login-popover';
      el.innerHTML = `<h5>User logins</h5><table><thead><tr><th>Logins</th><th>Duration</th><th>IP Address</th></tr></thead><tbody>
        <tr><td>2026-08-29 20:39:51</td><td>00:00:02</td><td>66.249.80.196</td></tr>
        <tr><td>2026-08-29 20:37:16</td><td>00:00:03</td><td>66.249.80.196</td></tr>
        <tr><td>2026-08-29 08:57:00</td><td>26:52:36</td><td>80.227.117.130</td></tr>
        <tr><td>2026-08-28 11:34:19</td><td>00:03:52</td><td>74.125.210.64</td></tr>
      </tbody></table>`;
      document.body.appendChild(el);
    }
    return el;
  }
  document.addEventListener('mouseover', e=>{
    const icon = e.target.closest && e.target.closest('.login-hover');
    if(!icon) return;
    const el = ensurePopover();
    const r = icon.getBoundingClientRect();
    el.style.display = 'block';
    const left = Math.min(r.left, window.innerWidth - 360);
    el.style.left = Math.max(8, left) + 'px';
    el.style.top = (r.bottom + 6) + 'px';
  });
  document.addEventListener('mouseout', e=>{
    const icon = e.target.closest && e.target.closest('.login-hover');
    if(!icon) return;
    const el = document.getElementById('login-history-popover');
    if(el) el.style.display = 'none';
  });
})();

