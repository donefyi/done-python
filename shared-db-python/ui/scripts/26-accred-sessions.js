window.AccredSessions = SessionsPageFactory({
  ns:'AccredSessions', prefix:'acs', area:'Accreditation Sessions', exportName:'accreditation_sessions',
  progAllLabel:'Select Accreditation — all programs',
  programOptions:['Accreditation Exam'],
  defaultSessions: [
    { id:'6100', ref:'ACC_01', name:'Accreditation — Full Coverage Exam', program:'Accreditation Exam', type:'quiz', video:false, attach:true, slides:false, views:0, questions:40, time:'01:00', active:true, locked:true },
    { id:'6101', ref:'', name:'Accreditation — Practical Verification', program:'Accreditation Exam', type:'live', video:true, attach:false, slides:false, views:0, questions:0, time:'00:30', active:true },
  ]
});

