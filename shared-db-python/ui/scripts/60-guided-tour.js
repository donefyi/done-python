/* =====================================================================
   GUIDED TOUR — a real, clickable step-by-step walkthrough that runs
   over the live app: highlights the actual element, navigates for you
   between steps, and waits for Next. Built as the Wiki's alternative
   to a screen-recorded video (which isn't something that can be
   generated here) — same teaching job, but interactive and always
   in sync with whatever the UI actually looks like today.
   ===================================================================== */
window.GuidedTour = (function(){
  let steps = [];
  let idx = 0;

  const TOOLTIP_TEMPLATE = `
        <div class="gt-step-count" id="gt-step-count"></div>
        <h4 id="gt-title"></h4>
        <p id="gt-text"></p>
        <div class="gt-actions">
          <button class="gt-skip" onclick="GuidedTour.end()">Skip tour</button>
          <div style="flex:1;"></div>
          <button class="gt-back" id="gt-back" onclick="GuidedTour.back()">‹ Back</button>
          <button class="gt-next" id="gt-next" onclick="GuidedTour.next()">Next ›</button>
        </div>`;

  function ensureOverlay(){
    if(document.getElementById('gt-overlay')) return;
    const el = document.createElement('div');
    el.id = 'gt-overlay';
    el.innerHTML = `
      <div class="gt-scrim" onclick="GuidedTour.end()"></div>
      <div class="gt-spotlight" id="gt-spotlight"></div>
      <div class="gt-tooltip" id="gt-tooltip">${TOOLTIP_TEMPLATE}</div>`;
    document.body.appendChild(el);
  }

  function start(tourSteps){
    if(!tourSteps || !tourSteps.length) return;
    ensureOverlay();
    document.getElementById('gt-tooltip').innerHTML = TOOLTIP_TEMPLATE; // reset in case a previous tour ended on the completion screen
    steps = tourSteps;
    idx = 0;
    document.getElementById('gt-overlay').classList.add('show');
    render();
  }

  function render(){
    const step = steps[idx];
    if(!step) return;
    if(step.before) step.before();

    setTimeout(()=>{
      const target = step.selector ? document.querySelector(step.selector) : null;
      const spotlight = document.getElementById('gt-spotlight');
      const tooltip = document.getElementById('gt-tooltip');

      // Set the text first — positioning below needs the tooltip's
      // real rendered height, which depends on how long this step's
      // text is, so it has to happen before we place the box.
      document.getElementById('gt-step-count').textContent = 'Step ' + (idx+1) + ' of ' + steps.length;
      document.getElementById('gt-title').textContent = step.title;
      document.getElementById('gt-text').textContent = step.text;
      document.getElementById('gt-back').style.visibility = idx === 0 ? 'hidden' : 'visible';
      document.getElementById('gt-next').textContent = idx === steps.length - 1 ? 'Finish' : 'Next ›';

      if(target){
        target.scrollIntoView({ block:'center', behavior:'smooth' });
        setTimeout(()=>{
          const r = target.getBoundingClientRect();
          spotlight.style.display = 'block';
          spotlight.style.top = (r.top - 6) + 'px';
          spotlight.style.left = (r.left - 6) + 'px';
          spotlight.style.width = (r.width + 12) + 'px';
          spotlight.style.height = (r.height + 12) + 'px';
          tooltip.style.transform = 'none';
          positionTooltip(r);
        }, 300);
      } else {
        spotlight.style.display = 'none';
        tooltip.style.top = '50%';
        tooltip.style.left = '50%';
        tooltip.style.transform = 'translate(-50%,-50%)';
      }
    }, step.before ? 380 : 30);
  }

  // Tries below / above / right / left of the target, in that order,
  // and only accepts a position that (a) fits entirely on-screen and
  // (b) doesn't overlap the target's own rectangle at all — so the
  // box describing something never sits on top of the thing itself.
  // If the target is so large that none of the four fit cleanly (a
  // full-width table, say), falls back to whichever screen edge has
  // the most free space, still fully clamped inside the viewport.
  function positionTooltip(r){
    const tooltip = document.getElementById('gt-tooltip');
    const margin = 16;
    const vw = window.innerWidth, vh = window.innerHeight;
    const tw = tooltip.offsetWidth || 320;
    const th = tooltip.offsetHeight || 160;

    const candidates = [
      { top: r.bottom + margin, left: r.left },                 // below
      { top: r.top - th - margin, left: r.left },               // above
      { top: r.top, left: r.right + margin },                   // right
      { top: r.top, left: r.left - tw - margin },                // left
    ];

    let chosen = null;
    for(const c of candidates){
      const onScreen = c.top >= margin && c.top + th <= vh - margin && c.left >= margin && c.left + tw <= vw - margin;
      if(!onScreen) continue;
      const overlaps = !(c.left + tw <= r.left || c.left >= r.right || c.top + th <= r.top || c.top >= r.bottom);
      if(!overlaps){ chosen = c; break; }
    }

    if(!chosen){
      const spaceBelow = vh - r.bottom, spaceAbove = r.top, spaceRight = vw - r.right, spaceLeft = r.left;
      const max = Math.max(spaceBelow, spaceAbove, spaceRight, spaceLeft);
      if(max === spaceBelow) chosen = { top: vh - th - margin, left: Math.min(Math.max(margin, r.left), vw - tw - margin) };
      else if(max === spaceAbove) chosen = { top: margin, left: Math.min(Math.max(margin, r.left), vw - tw - margin) };
      else if(max === spaceRight) chosen = { top: Math.min(Math.max(margin, r.top), vh - th - margin), left: vw - tw - margin };
      else chosen = { top: Math.min(Math.max(margin, r.top), vh - th - margin), left: margin };
    }

    // Belt-and-suspenders — whatever was picked above, never let the
    // box render even one pixel outside the visible page.
    chosen.top = Math.min(Math.max(margin, chosen.top), Math.max(margin, vh - th - margin));
    chosen.left = Math.min(Math.max(margin, chosen.left), Math.max(margin, vw - tw - margin));

    tooltip.style.top = chosen.top + 'px';
    tooltip.style.left = chosen.left + 'px';
  }

  function showComplete(){
    const spotlight = document.getElementById('gt-spotlight');
    const tooltip = document.getElementById('gt-tooltip');
    if(spotlight) spotlight.style.display = 'none';
    tooltip.style.top = '50%';
    tooltip.style.left = '50%';
    tooltip.style.transform = 'translate(-50%,-50%)';
    tooltip.innerHTML = `
      <div class="gt-step-count">Tour complete</div>
      <h4>Nicely done</h4>
      <p>That's everything for this walkthrough. Head back to the Wiki for another one, or just carry on where you are.</p>
      <div class="gt-end-actions">
        <button class="gt-exit" onclick="GuidedTour.end()">Stay here</button>
        <button class="gt-return" onclick="GuidedTour.returnToWiki()">Return to Wiki</button>
      </div>`;
  }

  function returnToWiki(){
    end();
    App.switchView('wiki');
    if(window.Wiki) Wiki.switchView('home');
  }

  function next(){ if(idx >= steps.length - 1){ showComplete(); return; } idx++; render(); }
  function back(){ if(idx <= 0) return; idx--; render(); }
  function end(){ const o = document.getElementById('gt-overlay'); if(o) o.classList.remove('show'); }

  return { start, next, back, end, returnToWiki };
})();

