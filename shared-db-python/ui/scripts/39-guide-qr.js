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

  function ensureCanvas(id, cb){
    render('guideqr-scratch', window.HowItWorks ? HowItWorks.guideUrl(id) : location.href, 240);
    cb(document.querySelector('#guideqr-scratch canvas'));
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
      const image = document.createElement('img');
      image.src = canvas.toDataURL('image/png');
      image.alt = 'Guide QR code';
      const heading = document.createElement('div');
      heading.className = 'pt';
      heading.textContent = title;
      const description = document.createElement('div');
      description.className = 'ps';
      description.textContent = 'Scan to open this guide';
      document.getElementById('guideqr-print-box').replaceChildren(image, heading, description);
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

