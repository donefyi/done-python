window.SessionsInventory = SessionsPageFactory({
  ns:'SessionsInventory', prefix:'si', area:'Orientation Sessions', exportName:'orientation_sessions',
  progAllLabel:'Select Orientation — all programs',
  programOptions:()=>{
    try { return (window.OrientPrograms && OrientPrograms._programs ? OrientPrograms._programs() : ['1 Session Orientation','Corporate Welcome To Done Brands','Global Orientation Program for all companies','Welcome to Done! Orientation Program']); }
    catch(e){ return ['Welcome to Done! Orientation Program']; }
  },
  defaultSessions: [
    { id:'11309', ref:'', name:'intro and outro', program:'Welcome to Done! Orientation Program', type:'quiz', video:true, attach:false, slides:true, views:0, questions:1, time:'00:05', active:true },
    { id:'824', ref:'', name:"Founder's welcome to Done - April 2021", program:'Welcome to Done! Orientation Program', type:'quiz', video:true, attach:true, slides:true, views:50, questions:5, time:'00:06', active:true },
    { id:'11303', ref:'', name:'Record a video 1', program:'Welcome to Done! Orientation Program', type:'quiz', video:true, attach:false, slides:false, views:0, questions:1, time:'00:05', active:true },
    { id:'1977', ref:'Corp_001', name:'Welcome to Done World', program:'Corporate Welcome To Done Brands', type:'quiz', video:true, attach:false, slides:false, views:0, questions:0, time:'00:04', active:true, locked:true },
    { id:'2834', ref:'', name:'Collecting your materials', program:'Welcome to Done! Orientation Program', type:'quiz', video:true, attach:false, slides:false, views:0, questions:1, time:'00:05', active:true },
    { id:'2574', ref:'', name:'Quiz with text input as answers', program:'Global Orientation Program for all companies', type:'quiz', video:false, attach:false, slides:false, views:0, questions:5, time:'00:07', active:true },
    { id:'1565', ref:'', name:'Learning our software Orientation', program:'Global Orientation Program for all companies', type:'live', video:true, attach:true, slides:false, views:0, questions:4, time:'00:08', active:true },
    { id:'827', ref:'', name:'One Session Orientation - session1', program:'1 Session Orientation', type:'quiz', video:true, attach:false, slides:false, views:0, questions:0, time:'00:05', active:false },
  ]
});

