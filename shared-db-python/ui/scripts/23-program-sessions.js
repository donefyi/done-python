window.ProgramSessions = SessionsPageFactory({
  ns:'ProgramSessions', prefix:'ps', area:'Program Sessions', exportName:'program_sessions',
  progAllLabel:'Select Department — all programs',
  programOptions:['Front of House','Kitchen & BOH','Administration','Human Resources','Business Development'],
  defaultSessions: [
    { id:'4410', ref:'FOH_01', name:'Sequence of Service — Full Walkthrough', program:'Front of House', type:'quiz', video:true, attach:true, slides:true, views:34, questions:6, time:'00:09', active:true },
    { id:'4411', ref:'FOH_02', name:'Guest Recovery — Scenarios', program:'Front of House', type:'live', video:true, attach:false, slides:false, views:12, questions:0, time:'00:07', active:true },
    { id:'4520', ref:'KIT_01', name:'Food Safety Fundamentals', program:'Kitchen & BOH', type:'quiz', video:true, attach:true, slides:false, views:41, questions:8, time:'00:11', active:true },
    { id:'4521', ref:'', name:'Line Standards Walkthrough', program:'Kitchen & BOH', type:'quiz', video:true, attach:false, slides:true, views:19, questions:5, time:'00:08', active:true },
  ]
});

