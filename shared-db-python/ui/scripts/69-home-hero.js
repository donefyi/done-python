/* =====================================================================
   HOME HERO — the "Your training, this week" card on My Feed. Entirely
   driven by the same real computation Certification uses (MyProgress.
   compute()), so there is exactly one source of truth for "what's next"
   across the platform. The headline/body copy itself is AI-generated
   from those real facts each time the underlying state actually
   changes; if the AI call fails for any reason, the fallback text is
   still built from the same real numbers, just not AI-phrased.
   ===================================================================== */
window.HomeHero = (function(){
  let lastSignature = null;
  let renderGen = 0; // bumped at the start of every render — lets a stale, in-flight background callback recognize it's been superseded
  let currentAction = null;

  function esc(s){ return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  function buildPrompt(ctx){
    return `You are writing a short homepage message for a hospitality training platform called DONE. Tone: direct but warm and encouraging — like a good manager who believes in you. Not corporate, not robotic, no generic filler like "keep up the great work."

Real facts about this learner right now:
- Overall progress: ${ctx.overallPercent}% complete across everything assigned to them
- Their next actionable item is: "${ctx.nextLabel}"${ctx.nextSubtitle ? ' (' + ctx.nextSubtitle + ')' : ''}
${ctx.overdueCount > 0 ? `- They have ${ctx.overdueCount} genuinely overdue item(s) waiting` : '- Nothing is currently overdue'}

Write exactly three things:
1. HEADLINE — under 12 words. Name what's actually true (mention if something's overdue; otherwise just name the next step plainly).
2. BODY — one sentence. States the real percentage and tells them exactly what to do next, by name.
3. CTA — 3-5 words, a button label starting with an action verb, naming the exact next step.

Respond ONLY with valid JSON, no markdown fences, no other text: {"headline":"...","body":"...","cta":"..."}`;
  }

  async function callAI(prompt){
    const controller = new AbortController();
    const timeoutId = setTimeout(()=>controller.abort(), 7000); // hard ceiling — a hanging call must not leave the card stuck on "Loading" forever
    try{
      const response = await fetch('https://api.anthropic.com/v1/messages', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model:'claude-sonnet-4-6', max_tokens:300, messages:[{ role:'user', content:prompt }] }),
        signal: controller.signal,
      });
      if(!response.ok) throw new Error('API request failed (' + response.status + ')');
      const data = await response.json();
      const textBlock = (data.content||[]).find(b=>b.type==='text');
      if(!textBlock) throw new Error('No text in the response');
      let raw = textBlock.text.trim().replace(/^```json\s*/,'').replace(/```\s*$/,'');
      const parsed = JSON.parse(raw);
      if(!parsed.headline || !parsed.body || !parsed.cta) throw new Error('Response was missing a required part');
      return parsed;
    } finally {
      clearTimeout(timeoutId);
    }
  }

  async function getStreak(){
    const today = new Date().toISOString().slice(0,10);
    const rec = await Store.get('login_streak');
    if(!rec){
      const fresh = { lastVisitDate: today, currentStreak: 1 };
      await Store.set('login_streak', fresh);
      return fresh.currentStreak;
    }
    if(rec.lastVisitDate === today) return rec.currentStreak; // already recorded today — no change
    const yesterday = new Date(Date.now() - 86400000).toISOString().slice(0,10);
    const newStreak = rec.lastVisitDate === yesterday ? rec.currentStreak + 1 : 1; // consecutive day extends it, any gap resets it
    await Store.set('login_streak', { lastVisitDate: today, currentStreak: newStreak });
    return newStreak;
  }

  function updateRing(pct){
    const circ = 2 * Math.PI * 54;
    const fill = document.getElementById('hh-ring-fill');
    if(fill){
      fill.setAttribute('stroke-dasharray', circ.toFixed(1));
      fill.setAttribute('stroke-dashoffset', (circ - circ*(pct/100)).toFixed(1));
    }
    const pctEl = document.getElementById('hh-ring-pct');
    if(pctEl) pctEl.textContent = pct + '%';
  }

  function applyResult(result, action, overallPercent){
    document.getElementById('hh-headline').textContent = result.headline;
    document.getElementById('hh-body').textContent = result.body;
    const cta = document.getElementById('hh-cta');
    cta.style.display = '';
    cta.textContent = result.cta + ' →';
    currentAction = action;
    updateRing(overallPercent);
  }

  async function renderInner(){
    const myGen = ++renderGen; // this render's own identity — a later render bumps this, invalidating any callback still in flight from this one
    document.getElementById('hh-headline').textContent = 'Loading your next step…';
    document.getElementById('hh-body').textContent = '';
    document.getElementById('hh-cta').style.display = 'none';

    getStreak().then(n => { const el = document.getElementById('hh-streak'); if(el) el.textContent = n; }).catch(()=>{});

    // This whole block only ever needs Store, never the network — so
    // real, correct content appears as soon as this resolves, full stop.
    // The AI call happens entirely separately below, as a pure
    // background upgrade to nicer phrasing. It can succeed, fail, or
    // take forever and the visible card is never affected either way.
    try{
      const data = await MyProgress.compute();
      const next = data.currentNode;
      renderCourses(data.nodes);

      if(!next){
        document.getElementById('hh-headline').textContent = "You're fully caught up 🎉";
        document.getElementById('hh-body').textContent = 'Every assigned item is complete. Nice work.';
        document.getElementById('hh-cta').style.display = 'none';
        updateRing(data.overallPercent);
        return;
      }

      // Real content, shown immediately — this is the actual answer,
      // just not AI-phrased yet. Never a loading state waiting on AI.
      const honestFallback = {
        headline: next.label + ' is next',
        body: `You're ${data.overallPercent}% through your assigned training — continue with ${next.label}.`,
        cta: 'Continue ' + next.label,
      };
      if(myGen === renderGen) applyResult(honestFallback, next.action, data.overallPercent);

      const ctx = {
        overallPercent: data.overallPercent,
        nextLabel: next.label,
        nextSubtitle: next.subtitle || '',
        overdueCount: data.checklistsDue.length + data.followUps.length,
      };
      const signature = JSON.stringify(ctx);

      if(signature === lastSignature && window.__hhLastResult){
        // Already have a good AI version for this exact real state — use it right away, no network wait at all.
        if(myGen === renderGen) applyResult(window.__hhLastResult, next.action, data.overallPercent);
      } else {
        // Fire-and-forget upgrade. Deliberately not awaited — whatever
        // happens here, the honest fallback above is already on screen.
        // Guarded on myGen === renderGen: if a newer render has started
        // since this one kicked off, this result is stale and must never
        // overwrite whatever that newer render correctly set — this is
        // exactly what let a delayed callback silently point the button
        // at an old, wrong destination.
        callAI(buildPrompt(ctx)).then(result => {
          lastSignature = signature; window.__hhLastResult = result;
          if(myGen === renderGen) applyResult(result, next.action, data.overallPercent);
        }).catch(()=>{ /* real content is already showing — nothing more to do */ });
      }
    } catch(outerErr){
      // Something failed before we even had real data to work with — still
      // never leave the card on "Loading" forever.
      document.getElementById('hh-headline').textContent = 'Continue your training';
      document.getElementById('hh-body').textContent = "Head to My Learning to pick up where you left off.";
      const cta = document.getElementById('hh-cta');
      cta.style.display = '';
      cta.textContent = 'Go to My Learning →';
      currentAction = () => App.switchView('training');
    }
  }

  // Absolute backstop above everything else. If renderInner somehow never
  // settles at all — not a thrown error, just silence, from any cause —
  // this guarantees the card still shows something real within a fixed
  // window rather than sitting on "Loading" indefinitely.
  async function render(){
    let settled = false;
    const hardStop = new Promise(resolve => setTimeout(resolve, 15000));
    await Promise.race([
      renderInner().then(()=>{ settled = true; }).catch(()=>{ settled = true; }),
      hardStop,
    ]);
    if(!settled){
      document.getElementById('hh-headline').textContent = 'Continue your training';
      document.getElementById('hh-body').textContent = "Head to My Learning to pick up where you left off.";
      const cta = document.getElementById('hh-cta');
      cta.style.display = '';
      cta.textContent = 'Go to My Learning →';
      currentAction = () => App.switchView('training');
    }
  }

  function runCta(){ if(window.MyProgress && MyProgress.setCameFromCert) MyProgress.setCameFromCert(false); if(currentAction) currentAction(); }

  let coursesNodes = [];
  function courseRowHtml(n){
    const pct = n.total ? Math.round(100*n.completed/n.total) : 0;
    const status = n.completed>=n.total ? 'done' : (n.overdue ? 'overdue' : 'progress');
    const statusLabel = status==='done' ? 'Complete' : (status==='overdue' ? 'Overdue' : (n.completed>0 ? 'In progress' : 'Not started'));
    const barColor = status==='done' ? 'green' : (status==='overdue' ? 'red' : 'amber');
    return `<div class="course-row" onclick="HomeHero.runCourseAction('${n.key}')" style="cursor:pointer;">
      <div class="c-icon">${n.icon}</div>
      <div class="c-body"><div class="c-title">${esc(n.label)}</div><div class="c-sub">${esc(n.subtitle||'')}</div></div>
      <div class="c-track"><div class="c-track-top"><span>Progress</span><span>${pct}%</span></div><div class="c-bar"><i class="${barColor}" style="width:${pct}%"></i></div></div>
      <div class="c-status"><span class="status-chip ${status}"><span class="d"></span>${statusLabel}</span></div>
    </div>`;
  }
  function runCourseAction(key){
    const n = coursesNodes.find(x=>x.key===key);
    if(n && n.action){
      if(window.MyProgress && MyProgress.setCameFromCert) MyProgress.setCameFromCert(false);
      n.action();
    }
  }
  function renderCourses(allNodes){
    coursesNodes = allNodes.filter(n => !n.hidden && n.key!=='certificate' && n.key!=='verification');
    document.getElementById('home-courses-list').innerHTML = coursesNodes.map(courseRowHtml).join('');

    const total = coursesNodes.length;
    const done = coursesNodes.filter(n=>n.completed>=n.total).length;
    const overdue = coursesNodes.filter(n=>n.overdue).length;
    const inProgress = total - done - overdue;

    document.getElementById('hs-total').textContent = total;
    document.getElementById('hs-done').textContent = done;
    document.getElementById('hs-overdue').textContent = overdue;
    document.getElementById('hp-all').textContent = total;
    document.getElementById('hp-overdue').textContent = overdue;
    document.getElementById('hp-progress').textContent = inProgress;
    document.getElementById('hp-done').textContent = done;
  }

  return { render, runCta, runCourseAction };
})();

