/* =====================================================================
   GUIDE QR — frictionless access: scan → straight into the guide.
   The QR encodes a real URL (#training/howitworks/{id}) that this app's
   own hash router understands, so scanning it truly opens the exact guide,
   not just a QR that looks right.
   ===================================================================== */
window.GuideQR = (function(){
  let modalGuideId = null, modalGuideTitle = null;

  function render(containerId, text, size){
    const el = document.getElementById(containerId);
    if(!el) return;
    el.innerHTML = '';
    try {
      new QRCode(el, { text, width:size, height:size, colorDark:'#0A1F3A', colorLight:'#ffffff', correctLevel: QRCode.CorrectLevel.M });
    } catch(e){
      el.innerHTML = '<div style="font-size:9.5px; color:var(--ink-400); padding:8px; text-align:center;">QR preview unavailable in this browser — download/print still work.</div>';
    }
  }

  function findCanvas(){
    return document.querySelector('#hiw-qr-box canvas') || document.querySelector('#sqr-box canvas') || document.querySelector('#guideqr-scratch canvas');
  }

  function ensureCanvas(id, cb){
    // If the guide's QR is already visible somewhere (Training page or the
    // Settings modal), reuse that canvas — otherwise render one into a
    // hidden scratch element just long enough to grab the image from it.
    let canvas = findCanvas();
    if(canvas){ cb(canvas); return; }
    render('guideqr-scratch', window.HowItWorks ? HowItWorks.guideUrl(id) : location.href, 240);
    setTimeout(()=>{ cb(findCanvas()); }, 30);
  }

  function download(id, title){
    ensureCanvas(id, canvas=>{
      if(!canvas){ App.stub('QR not ready yet — try again in a moment'); return; }
      const a = document.createElement('a');
      a.href = canvas.toDataURL('image/png');
      a.download = (title || 'guide').replace(/\s+/g,'-').toLowerCase() + '-qr.png';
      a.click();
      App.stub('QR downloaded');
    });
  }

  function print(id, title){
    ensureCanvas(id, canvas=>{
      if(!canvas) return;
      document.getElementById('guideqr-print-box').innerHTML =
        `<img src="${canvas.toDataURL('image/png')}"><div class="pt">${title}</div><div class="ps">Scan to open this guide instantly</div>`;
      window.print();
    });
  }

  function openModal(id, title){
    modalGuideId = id; modalGuideTitle = title;
    document.getElementById('sqr-title').textContent = title;
    render('sqr-box', window.HowItWorks ? HowItWorks.guideUrl(id) : '', 160);
    document.getElementById('sqr-scrim').classList.add('show');
  }
  function closeModal(){ document.getElementById('sqr-scrim').classList.remove('show'); }
  function downloadFromModal(){ if(modalGuideId) download(modalGuideId, modalGuideTitle); }
  function printFromModal(){ if(modalGuideId) print(modalGuideId, modalGuideTitle); }

  document.getElementById('sqr-scrim').addEventListener('click', e=>{
    if(e.target.id === 'sqr-scrim') closeModal();
  });

  return { render, download, print, openModal, closeModal, downloadFromModal, printFromModal };
})();

