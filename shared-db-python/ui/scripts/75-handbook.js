window.Handbook = (function(){
  let page = 1;
  let zoomPct = 100;
  const TOTAL = 42;

  function render(){
    document.getElementById('hb-tb-page').textContent = 'Page '+page+' of '+TOTAL;
    document.getElementById('hb-a4-footer').textContent = 'Page '+page+' of '+TOTAL;
    document.getElementById('hb-tb-zoom').textContent = zoomPct+'%';

    document.querySelectorAll('#hb-thumb-strip .thumb').forEach((t,i)=>{
      t.classList.toggle('active', i+1 === page);
    });
    document.querySelectorAll('#hb-toc-list .toc-row').forEach(row=>{
      const rowPage = parseInt(row.querySelector('.pg').textContent.replace('pg ',''));
      // active if this page falls within this section (up to the next section's start)
      row.classList.toggle('active', rowPage <= page);
    });
    const active = [...document.querySelectorAll('#hb-toc-list .toc-row')].filter(r=>r.classList.contains('active'));
    document.querySelectorAll('#hb-toc-list .toc-row').forEach(r=>r.classList.remove('active'));
    if(active.length) active[active.length-1].classList.add('active');
  }

  function setPage(n){
    page = Math.max(1, Math.min(TOTAL, n));
    render();
  }
  function navPage(dir){
    setPage(page + dir);
  }
  function zoom(delta){
    zoomPct = Math.max(50, Math.min(200, zoomPct + delta));
    render();
    const a4 = document.querySelector('#train-handbook .a4-page');
    if(a4) a4.style.transform = 'scale('+(zoomPct/100)+')';
  }

  function openAcceptModal(){
    document.getElementById('hb-accept-warn').style.display = 'none';
    Modals.open('handbookaccept');
  }

  function submitAcceptModal(){
    const val = n => document.querySelector('input[name="'+n+'"]:checked').value;
    const answers = { q1:val('hbq1'), q2:val('hbq2'), q3:val('hbq3'), q4:val('hbq4'), q5:val('hbq5') };
    const requiredOk = answers.q1==='yes' && answers.q2==='yes' && answers.q3==='yes' && answers.q4==='yes';
    if(!requiredOk){
      document.getElementById('hb-accept-warn').style.display = 'block';
      return;
    }
    Modals.close('handbookaccept');
    completeAccept(answers);
  }

  function completeAccept(answers){
    document.getElementById('hb-accept-check').checked = true;
    document.getElementById('hb-accept-sub').textContent = 'Accepted — thank you!';
    document.getElementById('hb-accept-btn').textContent = '✓ Accepted';
    document.getElementById('hb-accept-btn').disabled = true;
    if(window.Training) Training.markStepComplete('handbook');
    else App.stub('Employee Handbook accepted');
    Store.set('handbook_accepted', { accepted:true, date: new Date().toISOString().slice(0,10), answers });
    if(window.MyProgress) MyProgress.returnAfterCompletion();
  }

  function accept(){
    openAcceptModal();
  }

  async function loadAcceptedState(){
    const state = await Store.get('handbook_accepted');
    if(state && state.accepted){
      document.getElementById('hb-accept-check').checked = true;
      document.getElementById('hb-accept-sub').textContent = 'Accepted on ' + state.date;
      document.getElementById('hb-accept-btn').textContent = '✓ Accepted';
      document.getElementById('hb-accept-btn').disabled = true;
    }
  }
  loadAcceptedState();

  async function resetAllAcceptances(){
    await Store.set('handbook_accepted', null);
    document.getElementById('hb-accept-check').checked = false;
    document.getElementById('hb-accept-sub').textContent = 'Required before your next shift';
    document.getElementById('hb-accept-btn').textContent = 'Accept & Continue';
    document.getElementById('hb-accept-btn').disabled = false;
    if(window.Training) Training.markStepIncomplete && Training.markStepIncomplete('handbook');
    const note = document.getElementById('hbset-reset-note');
    if(note){
      note.textContent = '✓ Reset — every user will be asked to read & accept again';
      setTimeout(()=>{ if(note) note.textContent = ''; }, 4000);
    }
  }

  return { setPage, navPage, zoom, accept, openAcceptModal, submitAcceptModal, resetAllAcceptances };
})();

