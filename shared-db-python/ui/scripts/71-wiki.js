window.Wiki = (function(){
  const ARTICLES = [
    {
      id:'home-overview', icon:'🏠', category:'Home',
      title:'Finding your way around Home',
      desc:'What the Home screen shows you, and how to always get back to it.',
      video:'1:30', updated:'Sep 2026',
      body:`<p>Home is where you land every time you log in. Click the DONE mark in the top-left corner, from anywhere in the app, and you'll come straight back here.</p>
        <p>Each row on Home is one thing you're working on — a training program, the menu, an idea board. The bar on the right shows how much of it you've finished. The label on the far right tells you where things stand: <b>In progress</b>, <b>Overdue</b>, or <b>Complete</b>.</p>
        <p>Click any row to jump straight into that section and pick up where you left off.</p>`
    },
    {
      id:'my-feed', icon:'📰', category:'My Feed',
      title:'Posting an update to My Feed',
      desc:'Share a message, a photo, or a live session with your team in a few clicks.',
      video:'1:45', updated:'Sep 2026',
      body:`<p>My Feed is the team notice board. Anything you post here, everyone in your account can see.</p>
        <p>Click the box at the top that says "Share an update with your team…" to start writing.</p>
        <p>Underneath, there are five buttons for what kind of post you're making: <b>DM</b> for a private message to one person, <b>News</b> for a text update, <b>Photo</b>, <b>Video</b>, or <b>Session</b> to share a Live Training you're running.</p>
        <p>Pick the one that fits, write your message, and post it. It shows up in the feed straight away.</p>
        <p>The three tabs above the feed — <b>For You</b>, <b>Following</b>, and <b>Celebrations</b> — change what you see. For You is everything; Following narrows it to people you follow; Celebrations pulls out birthdays, certifications, and wins.</p>
        <p>On any post you can Like it, leave a Comment, or Share it — and the bell icon in the top right shows how many updates you haven't seen yet.</p>`
    },
    {
      id:'settings-overview', icon:'⚙️', category:'Settings',
      title:'Finding your way around Settings',
      desc:'Settings has two levels — a category on the left, then a list of pages inside it.',
      video:'2:00', updated:'Sep 2026',
      body:`<p>Settings is where every admin task lives — users, programs, departments, certificates, everything.</p>
        <p>It works in two steps. First, pick a <b>category</b> on the far left — General Settings, Upload Central, Reports, and so on. Second, pick the specific page you want from the list that appears next to it.</p>
        <p>Every category and every page inside it has its own short Wiki guide, grouped the same way they're laid out here — so if you're not sure what a page does, come back to the Wiki and look for it under the same category name.</p>`
    },
    {
      id:'brand-admin', icon:'📐', category:'Brand Admin',
      title:"Opening a brand's control center",
      desc:'Manage multiple brands, or jump into a single brand to run it day to day.',
      video:'1:40', updated:'Sep 2026',
      body:`<p>Brand Admin is where you manage every brand under your account. If you only run one brand, you'll mostly use this to jump straight into it.</p>
        <p>The top row has quick links — Master Dashboard for performance across every brand, your own account settings, and (for Admins) the Super Admin panel.</p>
        <p>Below that, "Your brands" lists every brand you manage. Click a brand card to open its own control center — locations, who can access what, languages, and its login page — all specific to that one brand.</p>`
    },
    {
      id:'training-overview', icon:'🎓', category:'Training',
      title:'Finding a training section',
      desc:'Orientation, Advanced Programs, Accreditation, Handbook, and more — all in one tab bar.',
      video:'1:35', updated:'Sep 2026',
      body:`<p>The Training tab holds every learning section in one place — Orientation, Advanced Programs, Accreditation, How It Works, Onboarding Checklist, Mission Vision &amp; Values, Handbook, Franchise Manuals, and the Menu.</p>
        <p>The row of tabs near the top switches between them. Click any one to open that section — your progress is tracked separately in each.</p>
        <p>If you're not sure where something lives, start here and check each tab — it's the fastest way to find it.</p>`
    },
    {
      id:'dept-programs', icon:'🏢', category:'Programs',
      title:'How to create departments and programs',
      desc:'What a department is, what a program contains, and why every session needs a quiz to go live.',
      video:'6:24', updated:'Jan 2026',
      body:`<p>A <b>department</b> represents the area of your company in which a user works.</p>
        <p><b>Programs</b> represent the job that someone does. The program contains their job description and all the sessions a user needs to complete their work.</p>
        <p>A <b>session</b> is made up of a session description and learning objectives, and is attached to an orientation. Sessions may have videos and up to three attachments.</p>
        <p>Every session <b>must</b> have a quiz to be valid — if you don't add questions, you can't use the session.</p>
        <p>We highly recommend making the video first, then adding questions that can only be answered by watching it.</p>`
    },
    {
      id:'orientation-setup', icon:'🎯', category:'Orientation',
      title:'Setting up your first Orientation program',
      desc:'Structure sessions, attach exams, and control what new hires see on day one.',
      video:'4:10', updated:'Dec 2025',
      body:`<p>Every Orientation program lives in <b>Settings → Upload Central → Orientation Programs</b>.</p>
        <p>Give the program a title and pick which account it belongs to. New programs start <b>inactive</b> — they won't show for anyone until they have at least one session attached.</p>
        <p>Inside Orientation Sessions, add a title and Description &amp; Learning Objectives — both required. Choose <b>Quiz</b> for a self-paced session, or <b>Live verification</b> for anything a manager needs to confirm in person.</p>
        <p>Saving a Quiz session drops you straight into Question Builder — every session needs at least one question before it's valid.</p>
        <p>Once your sessions exist, go back to Orientation Programs and click the program's title to open <b>Program Session Manager</b> — drag sessions in, add section headers, and reorder them into the order new hires will see.</p>`
    },
    {
      id:'live-verification', icon:'✅', category:'Live Verification',
      title:'How QR live verification actually works',
      desc:'The self-check → QR → manager scan flow, and why it replaces paper sign-off.',
      video:'3:52', updated:'Jul 2026',
      body:`<p>Live Verification replaces paper sign-off with a real self-check → QR → manager-scan flow.</p>
        <p>The team member completes the task, then confirms it themselves as a self-check. That generates a QR code on their screen.</p>
        <p>A manager scans that code to confirm the work was actually done — the scan is the verification, not just a tick box.</p>
        <p>Everyone waiting on a scan shows up in the <b>Verification queue</b>. Use the filter pills at the top to narrow it down to just your team, or just what's overdue.</p>`
    },
    {
      id:'live-training', icon:'🎥', category:'Live Training',
      title:'Scheduling a Live Training session',
      desc:'Book a session on the calendar so your team knows when and where to join.',
      video:'2:10', updated:'Sep 2026',
      body:`<p>Live Training is for sessions run in real time — a manager teaching a room, or a video call, not a self-paced video.</p>
        <p>The Calendar tab shows everything already booked — switch between Month and Agenda view with the toggle above it.</p>
        <p>Click "⊕ New Session" (or the "Create Session" tab at the top) to book a new one. Fill in what it's about, when it's happening, and who it's for, then save. It shows up on the calendar immediately, and invited team members see it on their own Home screen.</p>
        <p>The third tab, <b>Instant Quiz</b>, lets you fire off a quick multiple-choice question to everyone in a live session on the spot — useful for checking the room is actually following along, without waiting for a formal quiz later.</p>`
    },
    {
      id:'daily-briefing', icon:'📋', category:'Daily Briefing',
      title:"Recording today's Daily Briefing",
      desc:'A short daily message for the whole team — typed or recorded as audio.',
      video:'1:50', updated:'Sep 2026',
      body:`<p>Daily Briefing is a short message the whole team sees when they log in — today's specials, a reminder, a shout-out.</p>
        <p>Type your message in the "Important notes for today" box. If you'd rather say it than type it, use Record, Pause, and Stop to record an audio message instead.</p>
        <p>The toggle next to the section title turns "Important notes" on or off entirely — switch it off on a day you don't need one.</p>
        <p>Once you're happy with it, send it. Use the <b>Scheduled</b> tab to line up a briefing for a future date so it goes out without you needing to be online, or <b>Archived</b> to look back at what's already been sent.</p>`
    },
    {
      id:'checklists', icon:'✅', category:'Checklists',
      title:'Filling in a checklist',
      desc:'Open a checklist, tick through it, and submit — that\'s the whole flow.',
      video:'1:40', updated:'Sep 2026',
      body:`<p>Checklists cover the recurring tasks that need doing every shift, day, or week — opening checks, closing checks, safety walk-throughs.</p>
        <p>"Fill In Checklist" is where most people spend their time — pick the checklist you're doing, tick each item as you complete it, and submit at the end. Anything you flag as a problem is sent straight to whoever needs to see it.</p>
        <p>"Create Checklist" and "Reports" are for managers — building new checklists and reviewing what's been submitted.</p>`
    },
    {
      id:'certification-journey', icon:'🏅', category:'Certification',
      title:'Understanding your Certification journey',
      desc:'The four steps between starting a program and holding a real certificate.',
      video:'1:55', updated:'Sep 2026',
      body:`<p>Certification follows the same four steps every time: <b>Courses → Verification → Evaluation → Certificate</b>. You can see exactly where you are on that path at the top of this page.</p>
        <p>Once every course is complete, verified, and your manager's evaluation is done, your certificate is issued automatically — you don't have to request it.</p>
        <p>When it's ready, click "Download Certificate" to save your own copy.</p>`
    },
    {
      id:'certificate-templates', icon:'🎓', category:'Certification',
      title:'Customizing your certificate templates',
      desc:'Brand your certificates, set expiry rules, and control auto-renewal reminders.',
      video:'3:35', updated:'Oct 2025',
      body:`<p>Every certificate uses one real design — your logo and brand colors come from <b>Template Settings</b> automatically, so updating your branding once updates every certificate.</p>
        <p>You can set an expiry period on any certification, after which it needs renewing.</p>
        <p>Turn on auto-renewal reminders so people are prompted before their certificate lapses, rather than finding out after the fact.</p>
        <p>Four toggles control which programs issue a certificate automatically on completion: My Learning, Advanced Programs, Accreditation, and Live Training.</p>`
    },
    {
      id:'had-a-chat-log', icon:'💬', category:'Had A Chat',
      title:'Logging a Had a Chat conversation',
      desc:'A quick, private record of a coaching conversation — with a built-in follow-up.',
      video:'2:05', updated:'Sep 2026',
      body:`<p>Had a Chat is how you keep a private record of a real conversation you had with someone — a coaching moment, a check-in, praise for a job well done.</p>
        <p>Click the <b>+</b> button, pick who it was with, choose a topic, and write a short note on what was said. If it needs following up on, tick "This needs a follow-up" and pick a date — the system reminds both of you automatically.</p>
        <p>Only you and the person you select will ever see it.</p>
        <p>Open a chat you logged and you'll see whether the other person has read it and accepted it yet. If you set a follow-up date, once it arrives you're asked one simple question: <b>is it working?</b> Mark it <b>Verified</b> to close it out, or <b>Not yet effective</b> to give it more time — that opens a short form to set a new date, 15 to 30 days out, with a note on what's changing.</p>
        <p>If a follow-up passes its date with no response at all, it's automatically flagged and referred to HR — so nothing important quietly falls through the cracks.</p>
        <p>Use the <b>All</b> / <b>Needs you</b> tabs at the top of the list to filter down to just the chats waiting on your action.</p>`
    },
    {
      id:'flag-session', icon:'🚩', category:'Flag Session',
      title:'When and how to flag a session',
      desc:'Why flags are a coaching tool, not a disciplinary one, and how the redo path works.',
      video:'2:47', updated:'Jul 2026',
      body:`<p>Flagging a session is a coaching tool, not a disciplinary one — it's how you send someone back to redo something properly instead of letting a gap slide.</p>
        <p>Pick who the flag is about, then choose what kind: <b>Missed steps</b>, <b>Below standard</b>, <b>Needs coaching</b>, or <b>Safety concern</b> — whichever fits best.</p>
        <p>Write a specific comment on exactly what needs fixing. A clear note means the redo actually closes the gap, not just repeats it.</p>
        <p>Once submitted, the session shows a clear <b>Flagged → Redo → Restored</b> path for the team member, so they always know where things stand.</p>`
    },
    {
      id:'adding-users', icon:'👑', category:'Adding a User',
      title:'Adding users, departments &amp; user types',
      desc:'Bulk imports, individual invites, and how department heads inherit access.',
      video:'5:18', updated:'Nov 2025',
      body:`<p>You can add users one at a time or in bulk, from <b>Settings → General Settings → Add Users</b>.</p>
        <p>For a single user, start with their name and email. Tick "set a temporary password" if you'd rather set one now than have them create their own — you'll be asked to enter it twice to confirm.</p>
        <p>Pick their department and user type before saving — this is what controls what they can see and do.</p>
        <p><b>Department heads</b> automatically inherit access to everyone in their department, so you don't need to set that up user by user.</p>
        <p>For bulk additions, use the import option to bring in a whole list at once rather than adding people individually.</p>`
    },
  ];

  function openArticle(id){
    const endpoint = document.getElementById('done-logout')?.dataset.wikiUrl;
    if(endpoint){
      const guide = ARTICLES.some(article => article.id === id) ? '?guide=' + encodeURIComponent(id) : '';
      if(wiki?.classList.contains('active')) loadWiki(new URL(endpoint + guide, location.href), true);
      else window.location.assign(endpoint + guide);
      return;
    }
    showGuide(id);
  }

  function showGuide(id){
    const a = ARTICLES.find(x=>x.id===id);
    const detail = document.getElementById('wiki-view-article');
    if(!a || !detail) return;
    detail.querySelector('h1').textContent = a.title.replaceAll('&amp;', '&');
    detail.querySelector('.article-body').innerHTML = a.body;
    const tourBtn = document.getElementById('wiki-tour-btn');
    if(tourBtn){
      const hasTour = !!(window.WIKI_TOURS && WIKI_TOURS[id] && WIKI_TOURS[id].length);
      tourBtn.hidden = !hasTour;
      tourBtn.style.display = hasTour ? '' : 'none';
      tourBtn.onclick = ()=> GuidedTour.start(WIKI_TOURS[id]);
    }
    switchView('article');
  }

  function switchView(name){
    const view = document.getElementById('wiki-view-'+name);
    if(!view) return;
    document.querySelectorAll('#view-wiki .wiki-view').forEach(x=>x.classList.remove('active'));
    view.classList.add('active');
    document.getElementById('app-main').scrollTo({top:0, behavior:'smooth'});
  }

  const wiki = document.querySelector('#view-wiki:has([data-wiki-content])');
  let displayed = location.pathname + location.search;
  let pending;

  async function loadWiki(url, pushHistory, categoryOnly = false){
    pending?.abort();
    wiki.querySelector('[data-wiki-content][aria-busy], [data-wiki-results][aria-busy]')?.removeAttribute('aria-busy');
    const request = new AbortController();
    pending = request;
    const selector = categoryOnly ? '[data-wiki-results]' : '[data-wiki-content]';
    const current = wiki.querySelector(selector);
    const status = wiki.querySelector('[data-wiki-status]');
    current.setAttribute('aria-busy', 'true');
    status.textContent = categoryOnly ? 'Loading articles…' : 'Loading Wiki…';
    status.hidden = false;
    try {
      const response = await fetch(url, {
        headers: { 'X-Academy-Wiki': categoryOnly ? '1' : 'content' }, signal: request.signal,
      });
      if(!response.ok || response.redirected) throw new Error('Wiki request failed');
      const html = await response.text();
      const next = new DOMParser().parseFromString(html, 'text/html').querySelector(selector);
      if(!next) throw new Error('Wiki content missing');
      if(pending !== request || !wiki.classList.contains('active')) return;

      const path = url.pathname + url.search;
      if(pushHistory && path !== location.pathname + location.search) history.pushState(null, '', path);
      current.replaceWith(next);
      displayed = path;
      if(categoryOnly){
        const selected = next.dataset.category;
        wiki.querySelectorAll('[data-wiki-categories] a').forEach(link => {
          const category = new URL(link.href).searchParams.get('category') || '';
          if(category === selected) link.setAttribute('aria-current', 'page');
          else link.removeAttribute('aria-current');
        });
        const searchCategory = wiki.querySelector('.wiki-search-box input[name="category"]');
        searchCategory.value = selected;
        searchCategory.disabled = !selected;
        status.hidden = true;
      } else {
        initializeGuides(url.searchParams.get('guide'));
        const heading = next.querySelector('.wiki-view.active h1');
        heading?.setAttribute('tabindex', '-1');
        heading?.focus({preventScroll: true});
        document.getElementById('app-main').scrollTo({top: 0});
      }
    } catch(error){
      if(pending !== request) return;
      if(!pushHistory){
        location.reload();
        return;
      }
      status.textContent = 'Could not load the Wiki. Select the link again to retry.';
    } finally {
      if(pending === request){
        current.removeAttribute('aria-busy');
        pending = null;
      }
    }
  }

  if(wiki){
    wiki.addEventListener('click', event => {
      const link = event.target.closest('[data-wiki-navigation], [data-wiki-categories] a');
      if(!link || event.defaultPrevented || event.button !== 0
        || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const url = new URL(link.href);
      if(url.searchParams.has('article')){
        const filters = new URLSearchParams(location.search);
        for(const name of ['q', 'category', 'page']){
          if(filters.has(name)) url.searchParams.set(name, filters.get(name));
        }
      }
      loadWiki(url, true, Boolean(link.closest('[data-wiki-categories]')));
    });

    window.addEventListener('popstate', () => {
      if(!wiki.classList.contains('active')) return;
      if(displayed !== location.pathname + location.search || pending){
        const url = new URL(location.href);
        const categoryOnly = wiki.querySelector('#wiki-view-home.active')
          && !url.searchParams.has('article') && !url.searchParams.has('guide');
        loadWiki(url, false, Boolean(categoryOnly));
      }
    });
  }

  function initializeGuides(guide){
    const guides = wiki?.querySelector('[data-wiki-guides]');
    if(!guides) return;
    const endpoint = document.getElementById('done-logout').dataset.wikiUrl;
    const list = guides.querySelector('[data-wiki-guide-list]');
    ARTICLES.forEach(article => {
      const link = document.createElement('a');
      link.className = 'cat-chip';
      link.href = endpoint + '?guide=' + encodeURIComponent(article.id);
      link.dataset.wikiNavigation = '';
      link.textContent = article.category;
      list.append(link);
    });
    guides.hidden = false;
    showGuide(guide);
  }
  initializeGuides(new URLSearchParams(location.search).get('guide'));
  return { switchView, openArticle };
})();

