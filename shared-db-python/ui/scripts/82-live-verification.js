document.querySelectorAll('[data-verification-url]').forEach(container=>{
  if(window.QRCode){
    new window.QRCode(container, {
      text: container.dataset.verificationUrl,
      width: 180,
      height: 180,
    });
  }
});
