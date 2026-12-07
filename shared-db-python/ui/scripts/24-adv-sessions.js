window.AdvSessions = SessionsPageFactory({
  ns:'AdvSessions', prefix:'as', area:'Advanced Program Sessions', exportName:'advanced_program_sessions',
  progAllLabel:'Select Advanced Program — all programs',
  programOptions:()=>{ try { return AdvPrograms._programs ? AdvPrograms._programs() : ['Advanced Guest Recovery','Wine & Pairing Mastery','Leading a Shift']; } catch(e){ return ['Advanced Guest Recovery','Wine & Pairing Mastery','Leading a Shift']; } },
  defaultSessions: [
    { id:'5210', ref:'', name:'Advanced Guest Recovery — Case Studies', program:'Advanced Guest Recovery', type:'quiz', video:true, attach:true, slides:false, views:8, questions:6, time:'00:14', active:true },
    { id:'5211', ref:'', name:'Wine Pairing — Tasting Session', program:'Wine & Pairing Mastery', type:'live', video:true, attach:false, slides:false, views:3, questions:0, time:'00:22', active:true },
    { id:'5212', ref:'', name:'Leading a Shift — Handover Drill', program:'Leading a Shift', type:'quiz', video:false, attach:true, slides:true, views:0, questions:4, time:'00:18', active:true },
  ]
});

