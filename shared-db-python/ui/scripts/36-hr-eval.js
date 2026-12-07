/* =====================================================================
   HR & EVALUATION — Settings > Evaluation & HR
   ===================================================================== */
window.HrEval = (function(){
  const ROLES = ['Corporate','HR','Department Head','Supervisor','User','Online User','Manager'];
  const DEFAULT_PERMS = { Corporate:false, HR:true, 'Department Head':true, Supervisor:false, User:false, 'Online User':true, Manager:true };
  let perms = { ...DEFAULT_PERMS };
  let ethnicities = ['Asian','European','African','North American','South American','Oceania'];

  async function load(){
    const savedPerms = await Store.get('hrx_email_perms');
    if(savedPerms) perms = savedPerms;
    const savedEth = await Store.get('hrx_ethnicities');
    if(savedEth) ethnicities = savedEth;
    const savedRouting = await Store.get('hrx_routing');
    if(savedRouting){
      document.getElementById('hrx-gm-email').value = savedRouting.gmEmail;
      document.getElementById('hrx-gm-name').value = savedRouting.gmName;
      document.getElementById('hrx-hr-email').value = savedRouting.hrEmail;
    }
    const savedControls = await Store.get('hrx_controls');
    if(savedControls){
      document.getElementById('hrx-mgr-eval').checked = savedControls.mgrEval;
      document.getElementById('hrx-incl-product').checked = savedControls.inclProduct;
      document.getElementById('hrx-incl-advanced').checked = savedControls.inclAdvanced;
      document.getElementById('hrx-incl-admin').checked = savedControls.inclAdmin;
      if('anonIdeas' in savedControls) document.getElementById('hrx-anon-ideas').checked = savedControls.anonIdeas;
    }
    applyAnonIdeasSetting();
    renderPerms();
    renderEthnicity();
  }

  function setTab(el, name){
    document.querySelectorAll('#view-settings .hrx-tab').forEach(t=>t.classList.remove('active'));
    el.classList.add('active');
    document.querySelectorAll('#view-settings .hrx-panel').forEach(p=>p.classList.remove('active'));
    document.getElementById('hrx-panel-'+name).classList.add('active');
    if(name === 'custom' && window.EvalBuilder) EvalBuilder.renderCustomList();
  }

  function saveRouting(){
    Store.set('hrx_routing', {
      gmEmail: document.getElementById('hrx-gm-email').value,
      gmName: document.getElementById('hrx-gm-name').value,
      hrEmail: document.getElementById('hrx-hr-email').value,
    });
    App.stub('Routing settings saved');
  }

  function saveControls(){
    Store.set('hrx_controls', {
      mgrEval: document.getElementById('hrx-mgr-eval').checked,
      inclProduct: document.getElementById('hrx-incl-product').checked,
      inclAdvanced: document.getElementById('hrx-incl-advanced').checked,
      inclAdmin: document.getElementById('hrx-incl-admin').checked,
      anonIdeas: document.getElementById('hrx-anon-ideas').checked,
    });
    applyAnonIdeasSetting();
  }

  // Turning this off hides the "Submit anonymously" toggle on the Ideas
  // modal entirely and forces every new idea to carry the submitter's
  // name — not just a cosmetic hide, the checkbox is unchecked too so a
  // stale "on" state can't sneak an anonymous idea through after saving.
  function applyAnonIdeasSetting(){
    const allowed = document.getElementById('hrx-anon-ideas') ? document.getElementById('hrx-anon-ideas').checked : true;
    const row = document.getElementById('mi-anon-row');
    const check = document.getElementById('mi-anon');
    if(row) row.style.display = allowed ? '' : 'none';
    if(check && !allowed) check.checked = false;
  }

  function renderPerms(){
    const grid = document.getElementById('hrx-perm-grid');
    if(!grid) return;
    grid.innerHTML = ROLES.map(role=>`
      <div class="hrx-perm-row">
        <span>${role}</span>
        <label class="switch"><input type="checkbox" ${perms[role]?'checked':''} onchange="HrEval.togglePerm('${role}',this.checked)"><span class="slider"></span></label>
      </div>`).join('');
  }
  function togglePerm(role, val){ perms[role] = val; }
  function savePermissions(){ Store.set('hrx_email_perms', perms); App.stub('Email permissions saved'); }

  function renderEthnicity(){
    const tbody = document.getElementById('hrx-eth-tbody');
    if(!tbody) return;
    tbody.innerHTML = ethnicities.map((e,i)=>`
      <tr>
        <td>${i+1}</td>
        <td><input type="text" class="field-input" style="padding:6px 9px;" value="${esc(e)}" placeholder="Ethnic group name…" oninput="HrEval.updateEthnicity(${i},this.value)"></td>
        <td><input type="checkbox" checked class="hrx-eth-check" style="accent-color:var(--gold-600);"></td>
        <td><span class="op-mini danger" onclick="HrEval.removeEthnicity(${i})">🗑</span></td>
      </tr>`).join('');
  }
  function updateEthnicity(i,val){ ethnicities[i] = val; }
  function addEthnicity(){
    ethnicities.push('');
    renderEthnicity();
    const inputs = document.querySelectorAll('#hrx-eth-tbody input[type="text"]');
    if(inputs.length) inputs[inputs.length-1].focus();
  }
  function removeEthnicity(idx){
    const name = ethnicities[idx];
    ethnicities.splice(idx,1);
    renderEthnicity();
    if(name) DeleteLog.softDelete('Evaluation & HR — ethnicity option', name, '', ()=>{ ethnicities.splice(idx,0,name); renderEthnicity(); });
  }
  function toggleAllEthnicity(el){
    document.querySelectorAll('.hrx-eth-check').forEach(c=> c.checked = el.checked);
  }
  function saveEthnicity(){ Store.set('hrx_ethnicities', ethnicities); App.stub('Ethnic group settings updated'); }

  load();
  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
  return { setTab, saveRouting, saveControls, togglePerm, savePermissions, addEthnicity, updateEthnicity, removeEthnicity, toggleAllEthnicity, saveEthnicity };
})();

