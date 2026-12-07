/* =====================================================================
   CURRENT USER — this demo always plays as Mark Dickinson / Admin, but
   role-gated actions (like deleting Franchise files) check through
   here rather than assuming, so the gate is real rather than decorative.
   ===================================================================== */
window.CurrentUser = (function(){
  let role = 'Admin';
  function isAdmin(){ return role === 'Admin'; }
  function getRole(){ return role; }
  function setRole(r){ role = r; }
  return { isAdmin, getRole, setRole };
})();

