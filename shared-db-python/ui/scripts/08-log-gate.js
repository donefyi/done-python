window.LogGate = (function(){
  const ADMIN_USER = PlatformAuth.USER;
  const ADMIN_PASS = PlatformAuth.PASS;
  let unlocked = false;

  function isUnlocked(){ return unlocked; }

  function requestAccess(){
    document.getElementById('lg-gate-error').style.display = 'none';
    document.getElementById('lg-gate-user').value = '';
    document.getElementById('lg-gate-pass').value = '';
    Modals.open('loggate');
    setTimeout(()=> document.getElementById('lg-gate-user').focus(), 50);
  }

  function attempt(){
    const u = document.getElementById('lg-gate-user').value.trim();
    const p = document.getElementById('lg-gate-pass').value;
    if(u === ADMIN_USER && p === ADMIN_PASS){
      unlocked = true;
      Modals.close('loggate');
      Settings.openCategory('log');
    } else {
      document.getElementById('lg-gate-error').style.display = 'block';
    }
  }

  function cancel(){
    Modals.close('loggate');
    // Nothing was unlocked — fall back to a category the current role can see.
    Settings.openCategory('general');
  }

  return { isUnlocked, requestAccess, attempt, cancel };
})();

