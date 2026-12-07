window.MasterDash = (function(){
  const GRADE_OPTIONS = [50,60,70,75,80,85,90,95,100];
  const QCOUNT_OPTIONS = [5,7,10,12,15,20,25,30];
  const RETAKE_OPTIONS = [0,1,2,4,6,12,24,48,72,90];

  // Each category's headline field is what shows in the at-a-glance strip
  // and the summary sidebar — everything else lives inside its own panel.
  const EG_CATEGORIES = {
    orient: { label:'Orientation', sub:'Passing grades, minimum questions, and retake timers for Orientation.', headline:'eg-orient-session',
      fields:[
        { id:'eg-orient-exam1', label:'Exam-1 passing grade', type:'grade', d:80 },
        { id:'eg-orient-exam2', label:'Exam-2 passing grade', type:'grade', d:90 },
        { id:'eg-orient-session', label:'Session passing grade', type:'grade', d:80 },
        { id:'eg-orient-minsess', label:'Sessions — minimum questions', type:'qcount', d:7 },
        { id:'eg-orient-minexam1', label:'Exam-1 — minimum questions', type:'qcount', d:12 },
        { id:'eg-orient-minexam2', label:'Exam-2 — minimum questions', type:'qcount', d:20 },
        { id:'eg-orient-sretake', label:'Session retake timer (hours)', type:'retake', d:0 },
        { id:'eg-orient-eretake', label:'Exam retake timer (hours)', type:'retake', d:0 },
      ]},
    prog: { label:'Programs', sub:'Passing grades, minimum questions, and retake timers for standard Programs.', headline:'eg-prog-session',
      fields:[
        { id:'eg-prog-exam1', label:'Exam-1 passing grade', type:'grade', d:90 },
        { id:'eg-prog-exam2', label:'Exam-2 passing grade', type:'grade', d:90 },
        { id:'eg-prog-session', label:'Session passing grade', type:'grade', d:90 },
        { id:'eg-prog-minsess', label:'Sessions — minimum questions', type:'qcount', d:7 },
        { id:'eg-prog-minexam1', label:'Exam-1 — minimum questions', type:'qcount', d:12 },
        { id:'eg-prog-minexam2', label:'Exam-2 — minimum questions', type:'qcount', d:20 },
        { id:'eg-prog-sretake', label:'Session retake timer (hours)', type:'retake', d:0 },
        { id:'eg-prog-eretake', label:'Exam retake timer (hours)', type:'retake', d:0 },
      ]},
    adv: { label:'Advance Program', sub:'Passing grade and retake timer for Advanced Programs.', headline:'eg-adv-session',
      fields:[
        { id:'eg-adv-session', label:'Session passing grade', type:'grade', d:100 },
        { id:'eg-adv-minsess', label:'Sessions — minimum questions', type:'qcount', d:10 },
        { id:'eg-adv-sretake', label:'Session retake timer (hours)', type:'retake', d:90 },
      ]},
    product: { label:'Product Section', sub:'Passing grade for Product section exams.', headline:'eg-product-section',
      fields:[
        { id:'eg-product-section', label:'Section passing grade', type:'grade', d:90 },
      ]},
    event: { label:'Event', sub:'Passing grade and minimum questions for Events.', headline:'eg-event-section',
      fields:[
        { id:'eg-event-section', label:'Section passing grade', type:'grade', d:80 },
        { id:'eg-event-min', label:'Minimum questions', type:'qcount', d:7 },
      ]},
    mv: { label:'Mission Vision', sub:'Passing grade and minimum questions for the Mission Vision exam.', headline:'eg-mv-grade',
      fields:[
        { id:'eg-mv-grade', label:'Passing grade', type:'grade', d:75 },
        { id:'eg-mv-min', label:'Minimum questions', type:'qcount', d:7 },
      ]},
    accred: { label:'Accreditation', sub:'Passing grade and minimum questions for Accreditation.', headline:'eg-accred-grade',
      fields:[
        { id:'eg-accred-grade', label:'Passing grade', type:'grade', d:80 },
        { id:'eg-accred-min', label:'Minimum questions', type:'qcount', d:10 },
      ]},
  };
  const CAT_ORDER = ['orient','prog','adv','product','event','mv','accred'];

  let savedGrades = {};
  let currentCat = 'orient';

  function optionsFor(type){
    if(type === 'retake') return RETAKE_OPTIONS;
    if(type === 'qcount') return QCOUNT_OPTIONS;
    return GRADE_OPTIONS;
  }
  function valueOf(id, def){ return savedGrades[id] !== undefined ? savedGrades[id] : def; }

  async function loadGrades(){
    const saved = await Store.get('exam_grade_settings');
    if(saved) savedGrades = saved;
  }

  function renderGlance(){
    const el = document.getElementById('md-eg-glance');
    if(!el) return;
    el.innerHTML = CAT_ORDER.map(key=>{
      const cat = EG_CATEGORIES[key];
      const headlineField = cat.fields.find(f=>f.id===cat.headline);
      const val = valueOf(cat.headline, headlineField.d);
      return `<div class="md-eg-glance-chip ${key===currentCat?'active':''}" onclick="MasterDash.selectCategory('${key}')">
        <span class="lbl">${cat.label}</span><span class="val">${val}%</span>
      </div>`;
    }).join('');
  }

  function renderSummaryList(){
    const el = document.getElementById('md-eg-summary-list');
    if(!el) return;
    el.innerHTML = CAT_ORDER.map(key=>{
      const cat = EG_CATEGORIES[key];
      const headlineField = cat.fields.find(f=>f.id===cat.headline);
      const val = valueOf(cat.headline, headlineField.d);
      return `<div class="md-eg-summary-row"><span>${cat.label}</span><b>${val}%</b></div>`;
    }).join('');
  }

  function renderFields(){
    const cat = EG_CATEGORIES[currentCat];
    document.getElementById('md-eg-cat-title').textContent = cat.label;
    document.getElementById('md-eg-cat-sub').textContent = cat.sub;
    const el = document.getElementById('md-eg-fields');
    el.innerHTML = cat.fields.map(f=>{
      const opts = optionsFor(f.type);
      const current = valueOf(f.id, f.d);
      const optsHtml = opts.map(v=>`<option value="${v}" ${v===current?'selected':''}>${v}</option>`).join('');
      return `<div class="md-eg-row"><span class="md-eg-row-label">${f.label}</span><select id="${f.id}">${optsHtml}</select></div>`;
    }).join('');
  }

  function selectCategory(key){
    currentCat = key;
    renderFields();
    renderGlance();
  }

  function openExamGrade(){
    document.getElementById('md-panel-grid').classList.remove('active');
    document.getElementById('md-panel-examgrade').classList.add('active');
    selectCategory(currentCat);
    renderSummaryList();
  }
  function backToGrid(){
    document.getElementById('md-panel-examgrade').classList.remove('active');
    document.getElementById('md-panel-grid').classList.add('active');
  }

  function saveCurrentCategory(){
    const cat = EG_CATEGORIES[currentCat];
    cat.fields.forEach(f=>{
      const el = document.getElementById(f.id);
      if(el) savedGrades[f.id] = parseInt(el.value, 10);
    });
    App.stub(cat.label + ' saved');
    renderGlance();
    renderSummaryList();
    Store.set('exam_grade_settings', savedGrades);
  }

  function updateTotals(){
    const loc = document.getElementById('md-loc-select').value;
    const counts = { all:67, Global:41, Dubai:15, London:11 };
    document.getElementById('md-total-users').textContent = counts[loc] !== undefined ? counts[loc] : 67;
  }

  loadGrades();

  return { openExamGrade, backToGrid, saveCurrentCategory, selectCategory, updateTotals };
})();

