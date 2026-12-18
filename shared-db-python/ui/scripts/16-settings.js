window.Settings = (function(){
  const CATEGORY_LABELS = { general:'General Settings', upload:'Upload Central', product:'Product Central', checklists:'Checklists', reports:'Reports', audit:'System Audit', birthday:'Birthday Card', hr:'Evaluation & HR', log:'Log', cert:'Customize Certificate' };
  const SOON_SUBS = {
    general: null,
    upload: ['Orientation Programs','Orientation Sessions','Onboarding Checklist','Departments & Programs','Advanced Programs','Accreditation'],
    product: ['Product Central','Product Settings'],
    reports: ['Consolidated Management Report','Management Performance','Users','Communication','Certification'],
    audit: ['Video Gallery','Document Gallery','Photo Gallery','Job Description'],
    birthday: ['Birthday Card Templates','Send Schedule'],
    hr: ['Evaluation Settings','HR Settings','Verification Center ↗'],
    log: ['Activity Log','Login Log'],
    cert: ['Certificate Templates','Custom Fields']
  };
  const ACCESS_MAP = {
    'Corporate': ['Training Home','Certification','Mission & Vision','Reports','Evaluation'],
    'HR': ['Training Home','Certification','Mission & Vision','Reports','Evaluation','HR','Settings','Users — Settings','Upload Central','Orientations — List'],
    'Manager': ['Training Home','Certification','Mission & Vision','Reports','Evaluation','HR','Logs','Settings','Customize App','Upload Central','Orientations — List'],
    'Department Head': ['Training Home','Certification','Mission & Vision','Reports','Evaluation','HR','Upload Central','Orientations — List'],
    'Supervisor': ['Training Home','Certification','Mission & Vision','Reports','Evaluation','HR','Upload Central'],
    'User': ['Training Home','Certification','Mission & Vision','Evaluation'],
    'Online User': ['Training Home','Certification'],
    'Admin': ['Training Home','Certification','Mission & Vision','Reports','Evaluation','HR','Logs','Settings','Users — Settings','Users — Add Employee','Users — List Employees','Customize App','Upload Central','Orientations — List']
  };
  const ALL_AREAS = ['Training Home','Certification','Mission & Vision','Reports','Evaluation','HR','Logs','Settings','Customize App','Upload Central','Orientations — List'];

  const settings = document.getElementById('view-settings');
  const usersEndpoint = document.getElementById('done-logout')?.dataset.settingsUsersUrl;
  const productPanels = new Set(['productcentral','menubuilder','menustorage']);
  const checklistPanels = new Set(['checklistsdepts','checklistsreports']);
  const auditPanels = new Set(['auditoverview','videogallery','docgallery','photogallery']);
  const birthdayPanels = new Set(['bdaytemplates','bdayschedule']);
  const certificatePanels = new Set(['certtemplates','certfields']);
  const logPanels = new Set(['activitylog','loginlog','deleteditems']);
  const ajaxPanels = new Set(['userslist','adduser','usertypes','template','notifications','description','handbooksettings','visionsettings','franchisesettings','orientprograms','orientsessions','programsessions','onboardingbuilder','deptprograms','advprograms','advsessions','accreditation','accredsessions','hiwbuilder','reports','hr', ...productPanels, ...checklistPanels]);
  const loadedPanels = new Set();
  const status = settings.querySelector('[data-settings-status]');
  let pending;
  let savingUser = false;

  function toggleCatCol(){ document.querySelector('#view-settings .cat-col').classList.toggle('collapsed'); }
  function toggleSubCol(){ document.querySelector('#view-settings .sub-col').classList.toggle('collapsed'); }

  function selectCategory(el, key){
    document.querySelectorAll('#view-settings .cat-item').forEach(c=>c.classList.remove('active'));
    el.classList.add('active');
    document.getElementById('set-sub-head-label').textContent = CATEGORY_LABELS[key];
    if(key === 'general'){
      document.getElementById('set-sub-list').innerHTML = `
        <div class="sub-item active" data-settings-sub="userslist" onclick="Settings.selectSub(this,'userslist')"><span class="dot"></span>Users List</div>
        <div class="sub-item" data-settings-sub="adduser" onclick="Settings.selectSub(this,'adduser')"><span class="dot"></span>Add Users</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'usertypes')"><span class="dot"></span>User Types &amp; Permissions</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'template')"><span class="dot"></span>Template Settings</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'notifications')"><span class="dot"></span>Notifications</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'description')"><span class="dot"></span>Customize Description</div>
        <div class="sub-item" id="handbooksettings-sub-item" onclick="Settings.selectSub(this,'handbooksettings')"><span class="dot"></span>Employee Handbook</div>
        <div class="sub-item" id="visionsettings-sub-item" onclick="Settings.selectSub(this,'visionsettings')"><span class="dot"></span>Mission, Vision &amp; Values</div>
        <div class="sub-item" id="franchisesettings-sub-item" onclick="FranchiseGate.requestAccess()"><span class="dot"></span>Franchise Manuals <span style="opacity:.55;">🔒</span></div>`;
      switchSub('userslist');
    } else if(key === 'reports'){
      document.getElementById('set-sub-list').innerHTML = `
        <div class="sub-item active" data-report-tab="command" onclick="Reports.open('command')"><span class="dot"></span>Command Center</div>
        <div class="sub-item" data-report-tab="consolidated" onclick="Reports.open('consolidated')"><span class="dot"></span>Consolidated Management Report</div>
        <div class="sub-item" data-report-tab="mgmt" onclick="Reports.open('mgmt')"><span class="dot"></span>Management Performance</div>
        <div class="sub-item" data-report-tab="communication" onclick="Reports.open('communication')"><span class="dot"></span>Communication</div>`;
      switchSub('reports');
    } else if(key === 'upload'){
      document.getElementById('set-sub-list').innerHTML = `
        <div class="sub-item active" onclick="Settings.selectSub(this,'builder')"><span class="dot"></span>AI Course Builder</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'orientprograms')"><span class="dot"></span>Orientation Programs</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'orientsessions')"><span class="dot"></span>Orientation Sessions</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'onboardingbuilder')"><span class="dot"></span>Onboarding Checklist</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'deptprograms')"><span class="dot"></span>Departments &amp; Programs</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'programsessions')"><span class="dot"></span>Program Sessions</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'advprograms')"><span class="dot"></span>Advanced Programs</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'advsessions')"><span class="dot"></span>Advanced Program Sessions</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'accreditation')"><span class="dot"></span>Accreditation</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'accredsessions')"><span class="dot"></span>Accreditation Sessions</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'hiwbuilder')"><span class="dot"></span>How It Works Builder</div>`;
      switchSub('builder');
    } else if(key === 'hr'){
      document.getElementById('set-sub-list').innerHTML = `
        <div class="sub-item active" onclick="Settings.selectSub(this,'hr')"><span class="dot"></span>Evaluation &amp; HR</div>
        <div class="sub-item" onclick="App.switchView('verification')"><span class="dot"></span>Verification Center ↗</div>`;
      switchSub('hr');
    } else if(key === 'audit'){
      document.getElementById('set-sub-list').innerHTML = `
        <div class="sub-item active" onclick="Settings.selectSub(this,'auditoverview')"><span class="dot"></span>Overview</div>
        <div class="sub-item" onclick="const link = document.querySelector('[data-audit-job-link]'); if (link) link.click(); else Departments.openDefaultJD()"><span class="dot"></span>Job Description ↗</div>
        <div class="sub-item" onclick="App.switchView('checklists')"><span class="dot"></span>Checklists ↗</div>
        <div class="sub-item" onclick="App.switchView('hadachat')"><span class="dot"></span>Had A Chat ↗</div>
        <div class="sub-item" onclick="App.switchView('livetraining')"><span class="dot"></span>Live Training ↗</div>
        <div class="sub-item" onclick="App.switchView('wiki')"><span class="dot"></span>Academy Wiki ↗</div>
        <div class="sub-item" onclick="App.switchView('briefing')"><span class="dot"></span>Daily Briefing ↗</div>
        <div class="sub-item" onclick="App.switchView('masterdash')"><span class="dot"></span>Master Dashboard ↗</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'videogallery')"><span class="dot"></span>Video Gallery</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'docgallery')"><span class="dot"></span>Document Gallery</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'photogallery')"><span class="dot"></span>Photo Gallery</div>`;
      switchSub('auditoverview');
    } else if(key === 'log'){
      if(!usersEndpoint && !LogGate.isUnlocked()){
        LogGate.requestAccess();
        return;
      }
      document.getElementById('set-sub-list').innerHTML = `
        <div class="sub-item active" onclick="Settings.selectSub(this,'activitylog')"><span class="dot"></span>Activity Log</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'loginlog')"><span class="dot"></span>Login Log</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'deleteditems'); if(!document.getElementById('done-logout')) DeleteLog.render()"><span class="dot"></span>Deleted Items <span style="opacity:0.55;">🔒 Admin only</span></div>`;
      switchSub('activitylog');
    } else if(key === 'product'){
      document.getElementById('set-sub-list').innerHTML = `
        <div class="sub-item active" onclick="Settings.selectSub(this,'productcentral')"><span class="dot"></span>Products</div>
        <div class="sub-item" data-product-builder-tab onclick="Settings.selectSub(this,'menubuilder')"><span class="dot"></span>Menu Builder</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'menustorage')"><span class="dot"></span>Storage Overview</div>`;
      switchSub('productcentral');
    } else if(key === 'checklists'){
      document.getElementById('set-sub-list').innerHTML = `
        <div class="sub-item active" data-settings-sub="checklistsdepts" onclick="Settings.selectSub(this,'checklistsdepts'); if(!document.getElementById('done-logout')) ChecklistAdmin.backToDepts()"><span class="dot"></span>By Department</div>
        <div class="sub-item" data-settings-sub="checklistsreports" onclick="Settings.selectSub(this,'checklistsreports'); if(!document.getElementById('done-logout')) ChecklistAdmin.openReports()"><span class="dot"></span>Reports</div>`;
      switchSub('checklistsdepts');
      if(!usersEndpoint) window.ChecklistAdmin?.backToDepts();
    } else if(key === 'birthday'){
      document.getElementById('set-sub-list').innerHTML = `
        <div class="sub-item active" onclick="Settings.selectSub(this,'bdaytemplates')"><span class="dot"></span>Birthday Card Templates</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'bdayschedule')"><span class="dot"></span>Send Schedule</div>`;
      switchSub('bdaytemplates');
    } else if(key === 'cert'){
      document.getElementById('set-sub-list').innerHTML = `
        <div class="sub-item active" onclick="Settings.selectSub(this,'certtemplates')"><span class="dot"></span>Certificate Templates</div>
        <div class="sub-item" onclick="Settings.selectSub(this,'certfields')"><span class="dot"></span>Custom Fields</div>`;
      switchSub('certtemplates');
    } else {
      const items = SOON_SUBS[key] || [];
      document.getElementById('set-sub-list').innerHTML = items.map(label=>`<div class="sub-item soon"><span class="dot"></span>${label}</div>`).join('');
      document.querySelectorAll('#view-settings .set-view').forEach(v=>v.classList.remove('active'));
      const ph = document.getElementById('set-view-placeholder');
      ph.innerHTML = `<div class="page-crumb">Settings / ${CATEGORY_LABELS[key]}</div><div class="page-title-row"><div><h1>${CATEGORY_LABELS[key]}</h1><p>This category is next in line for the redesign — General Settings → Users is built first to confirm the pattern.</p></div></div>`;
      ph.classList.add('active');
    }
  }

  function selectSub(el, name){
    document.querySelectorAll('#view-settings .sub-item').forEach(s=>s.classList.remove('active'));
    el.classList.add('active');
    switchSub(name);
  }
  function switchSub(name){
    if(usersEndpoint && (auditPanels.has(name) || birthdayPanels.has(name) || certificatePanels.has(name) || logPanels.has(name) || ajaxPanels.has(name) && (productPanels.has(name) || checklistPanels.has(name) || ['userslist','adduser','orientsessions','programsessions','onboardingbuilder','deptprograms','advprograms','advsessions','accreditation','accredsessions','reports'].includes(name) || !loadedPanels.has(name)))){
      loadPanel(name);
      return;
    }
    pending?.abort();
    pending = null;
    if(status) status.hidden = true;
    activatePanel(name);
  }

  function activatePanel(name){
    document.querySelectorAll('#view-settings .set-view').forEach(v=>v.classList.remove('active'));
    document.getElementById('set-view-'+name).classList.add('active');
    if(window.WikiHelp) WikiHelp.onSettingsSubChange(name);
    if(name === 'adduser') fillDeptOptions();
    if(!usersEndpoint && name === 'bdaytemplates') { renderBdayCards(); updateBdayPreview(); }
    if(!usersEndpoint && name === 'menubuilder' && window.MenuBuilder) MenuBuilder.renderProducts();
    if(!usersEndpoint && name === 'menustorage' && window.MenuBuilder) MenuBuilder.renderStorageOverview();
    if(!usersEndpoint && name === 'productcentral' && window.MenuBuilder) MenuBuilder.renderProductsOverview();
  }

  async function loadPanel(name, query = '', body = null, form = null){
    if(body && savingUser) return;
    if(body) savingUser = true;
    pending?.abort();
    const request = new AbortController();
    pending = request;
    const current = document.getElementById('set-view-'+name);
    const url = new URL('../'+name+'/', new URL(usersEndpoint, location.href));
    url.search = query;
    if(!body && (name !== 'userslist' || !current.classList.contains('active'))){
      settings.querySelectorAll('.set-view.active').forEach(view=>view.classList.remove('active'));
    }
    status.textContent = body ? 'Saving user…' : name === 'userslist' ? 'Loading users…' : 'Loading Settings…';
    status.hidden = false;
    const formStatus = form?.querySelector('[data-employee-save-status]');
    const submit = formStatus && form.querySelector('button[type="submit"]');
    if(formStatus){
      formStatus.textContent = status.textContent;
      formStatus.hidden = false;
      submit.disabled = true;
    }
    try {
      const response = await fetch(url, {method: body ? 'POST' : 'GET', body, signal: request.signal});
      const validationPanel = response.status === 422 && response.headers.get('Content-Type')?.includes('text/html');
      if(response.status === 403 || (response.status === 422 && !validationPanel)) throw new Error(await response.text());
      if(response.redirected) throw new Error('Your Academy session has expired. Refresh the page to sign in again.');
      if(!response.ok && !validationPanel) throw new Error('Unable to load Settings (HTTP '+response.status+'). Select the page again to retry.');
      const html = await response.text();
      const parsed = new DOMParser().parseFromString(html, 'text/html');
      const target = validationPanel && body?.get('action') === 'create' ? 'adduser' : name;
      const panel = parsed.getElementById('set-view-'+target);
      if(!panel) throw new Error('Unable to load Settings. Select the page again to retry.');
      if(pending !== request) return;
      document.getElementById('set-view-'+target).replaceWith(panel);
      loadedPanels.add(target);
      activatePanel(target);
      if (target === 'reports') markReportTab(panel.dataset.reportView);
      const sub = settings.querySelector('[data-settings-sub="'+target+'"]');
      if(sub) settings.querySelectorAll('.sub-item').forEach(item=>item.classList.toggle('active', item === sub));
      const employee = panel.querySelector('[data-academy-employee]');
      if(employee){
        updateEmployeeForm(employee);
        if(validationPanel || target === 'userslist'){
          (panel.querySelector('.errorlist') || panel.querySelector('h1'))?.scrollIntoView({block:'nearest'});
        }
      }
      if(name === 'template') ThemeEngine.refreshSettings();
      if(name === 'menubuilder') panel.querySelector('[data-orientation-editor]')?.scrollIntoView({block:'nearest'});
      status.hidden = true;
    } catch(error){
      if(pending === request){
        status.textContent = error.message;
        if(formStatus) formStatus.textContent = error.message;
      }
    } finally {
      if(submit) submit.disabled = false;
      if(body) savingUser = false;
      if(pending === request) pending = null;
    }
  }

  settings.addEventListener('click', event=>{
    const reportLink = event.target.closest('[data-open-checklist-report]');
    if (usersEndpoint && reportLink && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      loadPanel('checklistsreports', new URL(reportLink.href).search);
      return;
    }
    const productLink = event.target.closest('[data-open-product-builder]');
    if (usersEndpoint && productLink && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      settings.querySelectorAll('.sub-item').forEach(tab => tab.classList.toggle('active', tab.hasAttribute('data-product-builder-tab')));
      loadPanel('menubuilder', new URL(productLink.href).search);
      return;
    }
    const column = event.target.closest('[data-permission-column]');
    if(column){
      highlightCol(column, Number(column.dataset.permissionColumn));
      return;
    }
    const link = event.target.closest('[data-settings-users-link]');
    if(!link || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    loadPanel('userslist', new URL(link.getAttribute('href'), new URL(usersEndpoint, location.href)).search);
  });
  settings.addEventListener('change', async event=>{
    const input = event.target;
    if(!input.matches('[data-notification-event]')) return;
    const panel = input.closest('[data-notifications-url]');
    const message = input.closest('.academy-notification-row').querySelector('[data-notification-status]');
    const enabled = input.checked;
    const data = new FormData();
    data.set('selection', panel.dataset.notificationsLocation);
    data.set('event', input.dataset.notificationEvent);
    data.set('enabled', enabled ? '1' : '0');
    data.set('csrfmiddlewaretoken', document.querySelector('#done-logout [name="csrfmiddlewaretoken"]').value);
    input.disabled = true;
    message.textContent = 'Saving…';
    try {
      const response = await fetch(panel.dataset.notificationsUrl, {method:'POST', body:data});
      const result = await response.json();
      if(!response.ok || typeof result.enabled !== 'boolean') throw new Error(result.error || 'Could not save. Try again.');
      input.checked = result.enabled;
      message.textContent = 'Saved';
    } catch(error){
      input.checked = !enabled;
      message.textContent = error instanceof SyntaxError ? 'Could not save. Try again.' : error.message;
    } finally {
      input.disabled = false;
    }
  });
  settings.addEventListener('submit', event=>{
    if(event.target.matches('[data-settings-user-action]')){
      event.preventDefault();
      const data = new FormData(event.target);
      const action = event.submitter?.value || data.get('action');
      if(!action) return;
      if(action === 'delete' && !window.confirm('Delete this user from the directory and disable their account?')) return;
      if(action === 'deactivate' && !window.confirm('Deactivate this user across the Academy?')) return;
      data.set('action', action);
      const endpoint = new URL(event.target.getAttribute('action'), document.baseURI);
      loadPanel('userslist', endpoint.search, data, event.target);
      return;
    }
    if(!event.target.matches('[data-settings-user-search]')) return;
    event.preventDefault();
    loadPanel('userslist', new URLSearchParams(new FormData(event.target)).toString());
  });

  function updateEmployeeForm(employee){
    const form = employee.querySelector('form');
    const name = [form.elements.first_name.value, form.elements.last_name.value].filter(Boolean).join(' ');
    employee.querySelector('[data-employee-name]').textContent = name || 'New user';
    employee.querySelector('[data-employee-initials]').textContent = name.trim().split(/\s+/)
      .slice(0,2).map(part=>part.charAt(0)).join('').toUpperCase() || '?';
    employee.querySelector('[data-employee-role]').textContent = form.elements.user_type.value
      ? form.elements.user_type.selectedOptions[0].textContent : 'Select a user type';
    const passwordFields = employee.querySelector('[data-employee-password]');
    const showPassword = form.elements.set_temporary_password.checked;
    passwordFields.hidden = !showPassword;
    for(const input of passwordFields.querySelectorAll('input')) input.disabled = !showPassword;
    const selectedCount = selector => new Set(
      Array.from(form.querySelectorAll(selector), input => input.value),
    ).size;
    employee.querySelector('[data-employee-advanced-count]').textContent = selectedCount('input[name^="advanced"]:checked');
    employee.querySelector('[data-employee-product-count]').textContent = selectedCount('input[name^="product_"]:checked');
    const programs = JSON.parse(employee.querySelector('[id^="academy-employee-programs-"]').textContent);
    const department = form.elements.department.value;
    for(const option of form.elements.program.options){
      const available = !option.value || (programs[option.value] || []).includes(department);
      option.hidden = !available;
      option.disabled = !available;
      if(!available && option.selected) form.elements.program.value = '';
    }
  }

  settings.addEventListener('input', event=>{
    const employee = event.target.closest('[data-academy-employee]');
    if(employee && event.target.matches('[name="first_name"], [name="last_name"], [name="department"], [name="user_type"], [name="set_temporary_password"], [name^="advanced"], [name^="product_"]')){
      updateEmployeeForm(employee);
    }
  });

  function fillDeptOptions(){
    const sel = document.getElementById('set-dept');
    if(!sel || !window.Departments || !Departments.getAllDepts) return;
    const depts = Departments.getAllDepts();
    sel.innerHTML = '<option value="">Select…</option>' + depts.map(d=>`<option value="${d.id}">${d.name}</option>`).join('');
    fillProgramOptions();
  }
  function fillProgramOptions(){
    const deptSel = document.getElementById('set-dept');
    const progSel = document.getElementById('set-program');
    if(!deptSel || !progSel || !window.Departments || !Departments.getAllDepts) return;
    const deptId = deptSel.value;
    const dept = Departments.getAllDepts().find(d=>d.id===deptId);
    const programs = dept ? (dept.programs||[]) : [];
    progSel.innerHTML = '<option value="">—</option>' + programs.map(p=>`<option value="${p.id}">${p.title}</option>`).join('');
  }

  function showUserTab(el, name){
    document.querySelectorAll('#view-settings .stab').forEach(t=>t.classList.remove('active'));
    el.classList.add('active');
    document.querySelectorAll('#view-settings .user-tab').forEach(t=>t.classList.remove('active'));
    document.getElementById('usertab-'+name).classList.add('active');
  }

  function updatePreview(){
    const fn = document.getElementById('set-fn').value.trim();
    const ln = document.getElementById('set-ln').value.trim();
    const ut = document.getElementById('set-usertype').value;
    const loc = document.getElementById('set-location').value;
    const initials = ((fn[0]||'') + (ln[0]||'')).toUpperCase() || '?';
    document.getElementById('set-pp-avatar').textContent = initials;
    document.getElementById('set-pp-name').textContent = (fn || ln) ? `${fn} ${ln}`.trim() : 'New user';
    document.getElementById('set-pp-role').textContent = ut ? ut : 'Select a user type';
    document.getElementById('set-pp-meta').textContent = loc ? `Home location: ${loc}. This is how they'll appear in Messages, Commendations, and Had A Chat.` : `This is how their profile will appear across DONE.`;
    const accessCard = document.getElementById('set-access-card');
    if(!ut){
      accessCard.innerHTML = `<div class="empty-preview">Pick a <b>User type</b> in the form to preview exactly what this person will be able to access.</div>`;
      return;
    }
    const granted = ACCESS_MAP[ut] || [];
    let rows = '';
    ALL_AREAS.forEach(area=>{
      const has = granted.includes(area);
      rows += `<div class="access-item ${has?'':'denied'}"><div class="chk">${has?'✓':''}</div>${area}</div>`;
    });
    accessCard.innerHTML = `
      <h5>Access as ${ut}</h5>
      <div class="sub">Pulled live from User Types &amp; Permissions</div>
      <div class="access-list">${rows}</div>
      <div class="view-matrix-link" onclick="Settings.selectSub(document.querySelectorAll('#view-settings .sub-item')[2],'usertypes')">View full permission matrix →</div>`;
  }

  const TYPE_TAG_CLASS = { 'Corporate':'admin', 'HR':'hr', 'Manager':'supervisor', 'Department Head':'head', 'Supervisor':'supervisor', 'User':'user', 'Online User':'user', 'Admin':'admin' };
  const TYPE_LABEL_FIX = { 'Dept. Head':'Department Head' };
  let editingRow = null;

  async function openEditUser(el){
    const row = el.closest('tr');
    if(!row) return;
    editingRow = row;
    const hasCheckbox = !!row.querySelector('td:first-child input[type="checkbox"]');
    const cells = row.querySelectorAll('td');
    const off = hasCheckbox ? 1 : 0;

    const nameClone = cells[off].cloneNode(true);
    const av = nameClone.querySelector('.a'); if(av) av.remove();
    const fullName = nameClone.textContent.trim();
    const spaceIdx = fullName.indexOf(' ');
    const fn = spaceIdx === -1 ? fullName : fullName.slice(0, spaceIdx);
    const ln = spaceIdx === -1 ? '' : fullName.slice(spaceIdx + 1);

    const email = cells[off+1].textContent.trim();
    const location = cells[off+2].textContent.trim();
    const typeTag = cells[off+3].querySelector('.type-tag');
    const rawType = typeTag ? typeTag.textContent.trim() : '';
    const dept = cells[off+4].textContent.trim();
    const notifyToggle = cells[off+7] ? cells[off+7].querySelector('input[type="checkbox"]') : null;

    document.getElementById('eu-fn').value = fn;
    document.getElementById('eu-ln').value = ln;
    document.getElementById('eu-email').value = email;
    document.getElementById('eu-usertype').value = TYPE_LABEL_FIX[rawType] || rawType;
    document.getElementById('eu-location').value = ['Global','Dubai','London'].includes(location) ? location : 'Global';
    document.getElementById('eu-dept').value = dept;
    document.getElementById('eu-notify').checked = notifyToggle ? notifyToggle.checked : true;
    document.getElementById('eu-active-yes').checked = true;
    document.getElementById('eu-active-no').checked = false;
    document.getElementById('eu-temppass').checked = false;
    document.getElementById('eu-brand').checked = true;

    // Fields the row itself can't carry (DOB, gender, phone, etc.) come from
    // a per-email profile store, so anything set here survives a reopen.
    const profiles = (await Store.get('user_profiles')) || {};
    const p = profiles[email] || {};
    document.getElementById('eu-dob').value = p.dob || '';
    document.getElementById('eu-empid').value = p.employeeId || '';
    document.getElementById('eu-phone').value = p.phone || '';
    document.getElementById('eu-startdate').value = p.startDate || '';
    document.getElementById('eu-gender-m').checked = p.gender === 'Male';
    document.getElementById('eu-gender-f').checked = p.gender === 'Female';

    row.dataset.origEmail = email;
    Modals.open('edituser');
  }

  function toggleTempPassFields(prefix){
    const checked = document.getElementById(prefix+'-temppass').checked;
    document.getElementById(prefix+'-temppass-fields').style.display = checked ? '' : 'none';
    clearTempPassError(prefix);
    if(!checked){
      document.getElementById(prefix+'-temppass1').value = '';
      document.getElementById(prefix+'-temppass2').value = '';
    }
  }

  function clearTempPassError(prefix){
    const err = document.getElementById(prefix+'-temppass-error');
    if(err){ err.style.display = 'none'; err.textContent = ''; }
  }

  function validateTempPass(prefix){
    const cb = document.getElementById(prefix+'-temppass');
    if(!cb.checked) return { ok:true, password:null };
    const p1 = document.getElementById(prefix+'-temppass1').value;
    const p2 = document.getElementById(prefix+'-temppass2').value;
    const err = document.getElementById(prefix+'-temppass-error');
    let msg = '';
    if(!p1 || !p2) msg = 'Enter the password in both fields.';
    else if(p1.length < 6) msg = 'Password must be at least 6 characters.';
    else if(p1 !== p2) msg = "Passwords don't match — check both fields.";
    if(msg){
      err.textContent = msg;
      err.style.color = 'var(--danger-600)';
      err.style.display = 'block';
      return { ok:false, password:null };
    }
    return { ok:true, password:p1 };
  }

  function announceCredentialsSent(prefix, email){
    const err = document.getElementById(prefix+'-temppass-error');
    err.textContent = '✓ Username (' + email + ') and temporary password sent';
    err.style.color = 'var(--success-600)';
    err.style.display = 'block';
    document.getElementById(prefix+'-temppass1').value = '';
    document.getElementById(prefix+'-temppass2').value = '';
  }

  function saveEditUser(){
    if(!editingRow) return;
    const tp = validateTempPass('eu');
    if(!tp.ok) return;
    const fn = document.getElementById('eu-fn').value.trim();
    const ln = document.getElementById('eu-ln').value.trim();
    const email = document.getElementById('eu-email').value.trim();
    const type = document.getElementById('eu-usertype').value;
    const location = document.getElementById('eu-location').value;
    const dept = document.getElementById('eu-dept').value;
    const notify = document.getElementById('eu-notify').checked;
    const active = document.getElementById('eu-active-yes').checked;
    const dob = document.getElementById('eu-dob').value;
    const employeeId = document.getElementById('eu-empid').value.trim();
    const phone = document.getElementById('eu-phone').value.trim();
    const startDate = document.getElementById('eu-startdate').value;
    const gender = document.getElementById('eu-gender-m').checked ? 'Male' : document.getElementById('eu-gender-f').checked ? 'Female' : '';
    if(!fn || !ln){ App.stub('First and last name are required'); return; }

    const fullName = (fn + ' ' + ln).trim();
    const initials = ((fn[0]||'') + (ln[0]||'')).toUpperCase();
    const cls = TYPE_TAG_CLASS[type] || 'user';

    // Extended fields the row can't hold (DOB, gender, phone, employee ID,
    // start date) persist keyed by email so they survive a reopen.
    Store.get('user_profiles').then(saved=>{
      const profiles = saved || {};
      profiles[email] = { dob, employeeId, phone, startDate, gender };
      Store.set('user_profiles', profiles);
    });

    const origEmail = editingRow.dataset.origEmail;
    const finish = (msg)=>{
      const closeAndReset = ()=>{ Modals.close('edituser'); document.getElementById('eu-temppass').checked = false; toggleTempPassFields('eu'); editingRow = null; };
      if(tp.password){
        announceCredentialsSent('eu', email);
        setTimeout(closeAndReset, 1800);
      } else {
        App.stub(msg);
        closeAndReset();
      }
    };

    if(!active){
      // Moving to Deactivated — the row leaves Admin/Active entirely.
      const deactBody = document.querySelector('#usertab-deactivated tbody');
      const placeholder = deactBody.querySelector('td[colspan]');
      if(placeholder) placeholder.closest('tr').remove();
      deactBody.insertAdjacentHTML('afterbegin', `<tr><td><div class="name-chip"><div class="a">${initials}</div>${fullName}</div></td><td>${email}</td><td>—</td><td><span class="type-tag ${cls}">${type}</span></td><td>${dept}</td></tr>`);
      editingRow.remove();
      Store.get('users').then(list=>{
        if(!list) return;
        Store.set('users', list.filter(u=>u.email!==origEmail));
      });
      finish(fullName + ' deactivated');
      return;
    }

    const hasCheckbox = !!editingRow.querySelector('td:first-child input[type="checkbox"]');
    const cells = editingRow.querySelectorAll('td');
    const off = hasCheckbox ? 1 : 0;

    cells[off].innerHTML = `<div class="name-chip"><div class="a">${initials}</div>${fullName}</div>`;
    cells[off+1].textContent = email;
    cells[off+2].textContent = location;
    cells[off+3].innerHTML = `<span class="type-tag ${cls}">${type}</span>`;
    cells[off+4].textContent = dept;
    const histLink = cells[off+5] ? cells[off+5].querySelector('.hist-link') : null;
    if(histLink) histLink.textContent = dept;
    const notifyToggle = cells[off+7] ? cells[off+7].querySelector('input[type="checkbox"]') : null;
    if(notifyToggle) notifyToggle.checked = notify;

    Store.get('users').then(list=>{
      if(!list) return;
      const idx = list.findIndex(u=>u.email===origEmail);
      if(idx > -1){
        list[idx] = { ...list[idx], name: fullName, initials, type, location, department: dept, email };
        Store.set('users', list);
      }
    });

    finish(fullName + ' updated');
  }

  function renderUserRow(user){
    const cls = TYPE_TAG_CLASS[user.type] || 'user';
    return `<tr><td><input type="checkbox"></td><td><div class="name-chip"><div class="a">${user.initials}</div>${user.name}</div></td><td>${user.email||'—'}</td><td>${user.location}</td><td><span class="type-tag ${cls}">${user.type}</span></td><td>${user.department}</td><td><a class="hist-link">${user.department}</a></td><td>${user.created}</td><td><label class="switch"><input type="checkbox" checked><span class="slider"></span></label></td><td><div class="row-actions"><div class="ra-mini login-hover">🕐</div><div class="ra-mini" onclick="Settings.openEditUser(this)">✎</div><div class="ra-mini danger">🚫</div></div></td></tr>`;
  }

  async function submitAddUser(){
    const fn = document.getElementById('set-fn').value.trim();
    const ln = document.getElementById('set-ln').value.trim();
    const ut = document.getElementById('set-usertype').value;
    const loc = document.getElementById('set-location').value;
    const email = document.getElementById('set-email').value.trim();
    const deptId = document.getElementById('set-dept').value;
    const progId = document.getElementById('set-program').value;
    if(!fn || !ln || !ut){
      App.stub('Fill in first name, last name, and user type first');
      return;
    }
    const tp = validateTempPass('set');
    if(!tp.ok) return;
    const initials = ((fn[0]||'') + (ln[0]||'')).toUpperCase();
    const deptName = deptId && window.Departments ? (Departments.getAllDepts().find(d=>d.id===deptId)||{}).name : '';
    const user = {
      name: `${fn} ${ln}`, initials, type: ut, location: loc, department: deptName,
      email: email || `${fn.toLowerCase()}.${ln.toLowerCase()}@done.fyi`,
      created: new Date().toISOString().slice(0,16).replace('T',' ')
    };
    await Store.append('users', user);
    if(deptId && progId && window.Departments) Departments.assignUserToProgram(deptId, progId, user.name);
    document.getElementById('usertab-active-body')?.insertAdjacentHTML('afterbegin', renderUserRow(user));
    document.getElementById('set-fn').value = '';
    document.getElementById('set-ln').value = '';
    document.getElementById('set-email').value = '';
    document.getElementById('set-dept').value = '';
    document.getElementById('set-program').innerHTML = '<option value="">—</option>';
    document.getElementById('set-usertype').value = '';
    updatePreview();
    const finishNav = ()=>{
      document.getElementById('set-temppass').checked = false;
      toggleTempPassFields('set');
      const listItem = document.querySelector('#view-settings .sub-item');
      if(usersEndpoint){
        document.querySelectorAll('#view-settings .sub-item').forEach(item=>item.classList.toggle('active', item === listItem));
        loadPanel('userslist', 'status=active');
      } else {
        selectSub(listItem, 'userslist');
        showUserTab(document.querySelectorAll('#view-settings .stab')[1], 'active');
      }
    };
    if(tp.password){
      announceCredentialsSent('set', user.email);
      setTimeout(finishNav, 1800);
    } else {
      App.stub(user.name + ' added to Active users');
      finishNav();
    }
  }

  async function loadPersistedUsers(){
    const users = await Store.get('users');
    const body = document.getElementById('usertab-active-body');
    if(!body || !users || !users.length) return;
    users.slice().reverse().forEach(u=> body.insertAdjacentHTML('afterbegin', renderUserRow(u)));
  }
  loadPersistedUsers();

  function highlightCol(el, idx){
    const heading = el.closest('th');
    const table = heading.closest('table');
    const selected = heading.classList.contains('col-highlight') ? 0 : idx;
    table.querySelectorAll('thead th').forEach((cell, index)=>{
      const active = selected !== 0 && index === selected;
      cell.classList.toggle('col-highlight', active);
      cell.classList.toggle('col-dim', selected !== 0 && index !== 0 && !active);
      cell.querySelector('button')?.setAttribute('aria-pressed', String(active));
    });
    table.querySelectorAll('tbody tr').forEach(row=>{
      if(row.classList.contains('cat-row-hdr')) return;
      Array.from(row.cells).forEach((cell, index)=>{
        cell.classList.toggle('col-dim', selected !== 0 && index !== 0 && index !== selected);
      });
    });
  }

  function openCategory(key){
    const el = document.querySelector('#view-settings .cat-item[data-cat="'+key+'"]');
    if(el) selectCategory(el, key);
  }
  function open(){
    if(settings.classList.contains('active')) openCategory('general');
    else App.switchView('settings');
  }
  function openReports(){
    App.switchView('settings');
    openCategory('reports');
  }
  function markReportTab(name){
    const current = ['users', 'certification'].includes(name) ? 'command' : name;
    settings.querySelectorAll('[data-report-tab]').forEach(tab => tab.classList.toggle('active', tab.dataset.reportTab === current));
  }
  function loadReport(name){
    markReportTab(name);
    return loadPanel('reports', new URLSearchParams({tab: name}).toString());
  }
  function openBuilder(){
    App.switchView('settings');
    openCategory('upload');
  }
  function openGeneralSub(name){
    App.switchView('settings');
    openCategory('general');
    switchSub(name);
    document.querySelectorAll('#view-settings .sub-item').forEach(s=>s.classList.remove('active'));
    const el = document.getElementById(name+'-sub-item');
    if(el) el.classList.add('active');
  }

  function deleteSelectedUsers(){
    const rows = [...document.querySelectorAll('#usertab-active-body tr')].filter(r=>{
      const cb = r.querySelector('input[type="checkbox"]');
      return cb && cb.checked;
    });
    if(!rows.length){ App.stub('Select at least one user first'); return; }
    rows.forEach(r=>{
      const name = (r.querySelector('.name-chip')||{}).textContent.trim();
      const email = r.querySelectorAll('td')[2] ? r.querySelectorAll('td')[2].textContent.trim() : '';
      DeleteLog.softDelete('Users', name, email, ()=>{ document.getElementById('usertab-active-body').insertAdjacentElement('afterbegin', r); });
      r.remove();
    });
    App.stub(rows.length + ' user(s) moved to the Log');
  }

  let editingBdayCardId = null;

  function escBday(s){ return String(s||'').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }

  function updateBdayPreview(){
    const msgEl = document.getElementById('bday-msg');
    if(!msgEl) return; // page isn't on screen right now
    const msg = msgEl.value || '';
    const img = document.getElementById('bday-img').value.trim();
    const bg = document.getElementById('bday-bg').value;
    const textColor = document.getElementById('bday-text').value;
    const font = document.getElementById('bday-font').value;

    document.getElementById('bday-preview-body').style.background = bg;
    const prevMsg = document.getElementById('bday-preview-msg');
    prevMsg.style.color = textColor;
    prevMsg.style.fontFamily = font;
    prevMsg.textContent = msg.replace(/\{name\}/gi, 'Sarah');

    const imgEl = document.getElementById('bday-preview-img');
    if(img){
      imgEl.style.backgroundImage = `url("${img}")`;
      imgEl.style.background = '';
      imgEl.textContent = '';
    } else {
      imgEl.style.backgroundImage = 'none';
      imgEl.style.background = bg;
      imgEl.textContent = '🎂';
    }
  }

  async function getBdayCards(){ return (await Store.get('birthday_cards')) || []; }

  async function saveBdayCard(){
    const msg = document.getElementById('bday-msg').value.trim();
    if(!msg){ App.stub('Add a message before saving'); return; }
    const card = {
      id: editingBdayCardId || ('bday-'+Date.now().toString(36)),
      message: msg,
      image: document.getElementById('bday-img').value.trim(),
      bgColor: document.getElementById('bday-bg').value,
      textColor: document.getElementById('bday-text').value,
      font: document.getElementById('bday-font').value,
      savedAt: Date.now(),
    };
    let cards = await getBdayCards();
    cards = editingBdayCardId ? cards.map(c => c.id===editingBdayCardId ? card : c) : [card, ...cards];
    await Store.set('birthday_cards', cards);
    const wasNewFirstCard = !editingBdayCardId && cards.length===1;
    cancelBdayEdit();
    if(wasNewFirstCard) await setCurrentBdayCard(card.id); // the very first card saved becomes current automatically — there'd otherwise be nothing sending at all
    App.toast('🎂 Birthday card saved');
    renderBdayCards();
  }

  function cancelBdayEdit(){
    editingBdayCardId = null;
    document.getElementById('bday-editor-title').textContent = 'Create a birthday card';
    document.getElementById('bday-cancel-edit-btn').style.display = 'none';
    document.getElementById('bday-msg').value = "Happy Birthday, {name}! Thank you for everything you bring to the team.";
    document.getElementById('bday-img').value = '';
    document.getElementById('bday-bg').value = '#0A1F3A';
    document.getElementById('bday-text').value = '#FFFFFF';
    document.getElementById('bday-font').value = "'Fraunces', serif";
    updateBdayPreview();
  }

  async function editBdayCard(id){
    const card = (await getBdayCards()).find(c=>c.id===id);
    if(!card) return;
    editingBdayCardId = id;
    document.getElementById('bday-editor-title').textContent = 'Edit birthday card';
    document.getElementById('bday-cancel-edit-btn').style.display = '';
    document.getElementById('bday-msg').value = card.message;
    document.getElementById('bday-img').value = card.image || '';
    document.getElementById('bday-bg').value = card.bgColor || '#0A1F3A';
    document.getElementById('bday-text').value = card.textColor || '#FFFFFF';
    document.getElementById('bday-font').value = card.font || "'Fraunces', serif";
    updateBdayPreview();
    document.getElementById('bday-editor-title').scrollIntoView({behavior:'smooth', block:'center'});
  }

  async function setCurrentBdayCard(id){
    await Store.set('birthday_card_current', id);
    App.toast('✓ Set as the current birthday card');
    renderBdayCards();
  }

  async function deleteBdayCard(id){
    await Store.set('birthday_cards', (await getBdayCards()).filter(c=>c.id!==id));
    if((await Store.get('birthday_card_current')) === id) await Store.set('birthday_card_current', null);
    renderBdayCards();
  }

  function bdayCardPreviewHtml(card, small){
    const msg = escBday(card.message.replace(/\{name\}/gi, 'Sarah'));
    const imgStyle = card.image ? `background-image:url('${card.image.replace(/'/g,"")}'); background-size:cover; background-position:center;` : `background:${card.bgColor};`;
    const h = small ? 50 : 90;
    return `<div style="border-radius:12px; overflow:hidden; border:1px solid var(--line); width:100%;">
      <div style="height:${h}px; ${imgStyle} display:flex; align-items:center; justify-content:center; font-size:20px;">${card.image?'':'🎂'}</div>
      <div style="background:${card.bgColor}; color:${card.textColor}; font-family:${card.font}; padding:${small?'10px 12px':'16px'}; font-size:${small?'11px':'13px'}; text-align:center;">${msg}</div>
    </div>`;
  }

  async function renderBdayCards(){
    const cards = await getBdayCards();
    const currentId = await Store.get('birthday_card_current');

    const currentEl = document.getElementById('bday-current-display');
    if(!currentEl) return; // page isn't on screen right now
    const current = cards.find(c=>c.id===currentId);
    currentEl.innerHTML = current
      ? `<div style="max-width:280px;">${bdayCardPreviewHtml(current, false)}</div>`
      : 'No card set as current yet — save one above and set it as current.';

    const listEl = document.getElementById('bday-list');
    if(!cards.length){ listEl.textContent = 'Nothing saved yet.'; return; }
    listEl.innerHTML = '<div style="display:grid; grid-template-columns:repeat(auto-fill,minmax(160px,1fr)); gap:14px;">' + cards.map(c => `
      <div style="display:flex; flex-direction:column; gap:8px;">
        ${bdayCardPreviewHtml(c, true)}
        <div style="display:flex; gap:6px;">
          <button class="file-btn" style="flex:1; font-size:10.5px; padding:7px;" onclick="Settings.editBdayCard('${c.id}')">Edit</button>
          ${c.id===currentId ? '<span style="flex:1; text-align:center; font-size:10.5px; font-weight:700; color:var(--success-600); padding:7px;">✓ Current</span>' : `<button class="file-btn" style="flex:1; font-size:10.5px; padding:7px; background:var(--gold-600);" onclick="Settings.setCurrentBdayCard('${c.id}')">Set current</button>`}
        </div>
      </div>
    `).join('') + '</div>';
  }

  return { open, toggleCatCol, toggleSubCol, selectCategory, selectSub, switchSub, showUserTab, updatePreview, highlightCol, openCategory, openReports, markReportTab, loadReport, openBuilder, openGeneralSub, submitAddUser, deleteSelectedUsers, openEditUser, saveEditUser, toggleTempPassFields, clearTempPassError, fillDeptOptions, fillProgramOptions, updateBdayPreview, saveBdayCard, cancelBdayEdit, editBdayCard, setCurrentBdayCard, deleteBdayCard, renderBdayCards };
})();

