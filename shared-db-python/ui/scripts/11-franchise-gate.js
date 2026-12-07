/* =====================================================================
   FRANCHISE GATE — the Franchise Manuals settings page holds the
   password-protected front-end's actual source files, so it needs its
   own credential check, separate from the Log gate.
   ===================================================================== */
window.FranchiseGate = (function(){
  const FR_USER = PlatformAuth.USER;
  const FR_PASS = PlatformAuth.PASS;
  let unlocked = false;

  function isUnlocked(){ return unlocked; }

  function requestAccess(){
    document.getElementById('fg-gate-error').style.display = 'none';
    document.getElementById('fg-gate-user').value = '';
    document.getElementById('fg-gate-pass').value = '';
    Modals.open('franchisegate');
    setTimeout(()=> document.getElementById('fg-gate-user').focus(), 50);
  }

  function attempt(){
    const u = document.getElementById('fg-gate-user').value.trim();
    const p = document.getElementById('fg-gate-pass').value;
    if(u === FR_USER && p === FR_PASS){
      unlocked = true;
      Modals.close('franchisegate');
      const el = document.getElementById('franchisesettings-sub-item');
      if(el) Settings.selectSub(el, 'franchisesettings');
    } else {
      document.getElementById('fg-gate-error').style.display = 'block';
    }
  }

  function cancel(){ Modals.close('franchisegate'); }

  return { isUnlocked, requestAccess, attempt, cancel };
})();

