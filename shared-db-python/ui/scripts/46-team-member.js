/* =====================================================================
   TEAM MEMBER OVERVIEW module (global modal)
   ===================================================================== */
window.TeamMember = (function(){
  function open(name, role){
    const initials = name.split(' ').map(w=>w[0]).slice(0,2).join('').toUpperCase();
    document.getElementById('tm-avatar').textContent = initials;
    document.getElementById('tm-title').textContent = name;
    document.getElementById('tm-sub').textContent = role || '';
    document.getElementById('tm-scrim').classList.add('open');
  }
  function close(){ document.getElementById('tm-scrim').classList.remove('open'); }
  document.getElementById('tm-scrim').addEventListener('click', (e)=>{
    if(e.target.id === 'tm-scrim') close();
  });
  return { open, close };
})();

