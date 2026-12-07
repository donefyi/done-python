/* =====================================================================
   AI COURSE BUILDER module
   ===================================================================== */
window.Builder = (function(){
  function showDeptResult(){ document.getElementById('cb-dept-result').style.display = 'flex'; }
  function goStep(n){
    document.querySelectorAll('#set-view-builder .cb-step').forEach(v=>v.classList.remove('active'));
    document.getElementById('cb-step-'+n).classList.add('active');
    document.querySelectorAll('#set-view-builder .wr-step').forEach((el,i)=>{
      const stepNum = i+1;
      el.classList.remove('active');
      if(stepNum < n) el.classList.add('done');
      if(stepNum === n){ el.classList.add('active'); el.classList.remove('done'); }
    });
    document.querySelectorAll('#set-view-builder .wr-step').forEach((el,i)=>{
      const num = el.querySelector('.wr-num');
      num.textContent = el.classList.contains('done') ? '✓' : (i+1);
    });
    document.getElementById('app-main').scrollTo({top:0, behavior:'smooth'});
  }
  function doPublish(){
    document.getElementById('cb-publish-pre').style.display = 'none';
    document.getElementById('cb-publish-post').classList.add('active');
    Store.append('published_programs', { name:'Emerging Leaders Accelerator', department:'Learning & Growth', publishedAt: new Date().toISOString() });
  }
  return { showDeptResult, goStep, doPublish };
})();

