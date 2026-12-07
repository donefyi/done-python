window.SuperAdmin = (function(){
  function openLogin(){
    document.getElementById('sa-login-user').value = '';
    document.getElementById('sa-login-pass').value = '';
    document.getElementById('sa-login-scrim').classList.add('show');
  }
  function closeLogin(){
    document.getElementById('sa-login-scrim').classList.remove('show');
  }
  function login(){
    // Symbolic only — not a real auth check, any input (or none) proceeds.
    // Actual navigation now happens via the button's own href/target (a real
    // <a>, not window.open) — anchor clicks survive sandboxed preview
    // restrictions that a scripted popup often doesn't, and it means a
    // manual right-click → "open in new tab" always works as a fallback too.
    closeLogin();
  }
  document.getElementById('sa-login-scrim').addEventListener('click', e=>{
    if(e.target.id === 'sa-login-scrim') closeLogin();
  });
  document.getElementById('sa-login-pass').addEventListener('keydown', e=>{ if(e.key==='Enter') login(); });

  return { openLogin, closeLogin, login };
})();

