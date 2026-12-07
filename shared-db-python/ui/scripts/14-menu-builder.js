/* =====================================================================
   MENU BUILDER — Product Central's real product-knowledge system.
   Hierarchy: Products (menus) -> Sections -> Items (global, never
   truly deleted — removing one from a section archives it, questions
   and all). Each item owns its own quiz questions, which roll up into
   a per-section quiz; removing the item removes its questions from
   that quiz too.
   ===================================================================== */
window.MenuBuilder = (function(){
  const ALLERGEN_LIST = ['Celery','Cereals containing gluten','Crustaceans','Eggs','Fish','Lupin','Milk','Molluscs','Mustard','Tree nuts','Peanuts','Sesame','Soybeans','Sulphites'];

  let currentProductId = null;
  let currentSectionId = null;
  let editingItemId = null; // null while creating a brand new item
  let editingAllergens = [];
  let editingPrices = [];
  let editingIngredients = [];
  let editingSteps = [];
  let editingQuestions = [];
  let editingUnitSystem = 'metric';
  let editingItemType = 'recipe';

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
  function uid(prefix){ return prefix + '-' + Date.now().toString(36) + Math.random().toString(36).slice(2,6); }

  async function getProducts(){ return (await Store.get('menu_products')) || []; }
  async function getSections(){ return (await Store.get('menu_sections')) || []; }
  async function getItems(){ return (await Store.get('menu_items')) || []; }

  /* ---------- LEVEL 1: PRODUCTS ---------- */
  async function renderProducts(){
    document.getElementById('mb-level-products').style.display = '';
    document.getElementById('mb-level-sections').style.display = 'none';
    document.getElementById('mb-level-items').style.display = 'none';
    document.getElementById('mb-crumb').textContent = 'Settings / Product Central / Menu Builder';
    const products = await getProducts();
    const listEl = document.getElementById('mb-products-list');
    if(!products.length){ listEl.innerHTML = '<p style="color:var(--ink-400); font-size:12.5px;">No menus yet — create one above.</p>'; return; }
    const sections = await getSections();
    listEl.innerHTML = products.map(p => {
      const count = sections.filter(s=>s.productId===p.id).length;
      return `<div class="hrx-row" style="cursor:pointer;" onclick="MenuBuilder.openProduct('${p.id}')"><div><div class="hrx-row-label">${esc(p.title)}</div><div class="hrx-row-sub">${count} section${count===1?'':'s'}</div></div><span class="chev">›</span></div>`;
    }).join('');
  }

  function toggleNewProductForm(){
    const form = document.getElementById('mb-new-product-form');
    const showing = form.style.display !== 'none';
    form.style.display = showing ? 'none' : '';
    if(!showing){ document.getElementById('mb-new-product-name').value = ''; document.getElementById('mb-new-product-name').focus(); }
  }
  async function submitNewProduct(){
    const nameEl = document.getElementById('mb-new-product-name');
    const title = nameEl.value.trim();
    if(!title){ App.stub('Give this menu a name first'); return; }
    const products = await getProducts();
    products.push({ id: uid('prod'), title });
    await Store.set('menu_products', products);
    toggleNewProductForm();
    App.toast('✓ "' + title + '" created');
    renderProducts();
  }

  /* ---------- LEVEL 2: SECTIONS ---------- */
  async function openProduct(id){
    currentProductId = id;
    const products = await getProducts();
    const product = products.find(p=>p.id===id);
    document.getElementById('mb-level-products').style.display = 'none';
    document.getElementById('mb-level-sections').style.display = '';
    document.getElementById('mb-level-items').style.display = 'none';
    document.getElementById('mb-sections-title').textContent = (product ? product.title : 'Sections') + ' — Sections';
    document.getElementById('mb-crumb').textContent = 'Settings / Product Central / Menu Builder / ' + (product ? product.title : '');
    renderSections();
  }
  function backToProducts(){ currentProductId = null; renderProducts(); }

  async function renderSections(){
    const sections = (await getSections()).filter(s=>s.productId===currentProductId);
    const items = await getItems();
    const listEl = document.getElementById('mb-sections-list');
    if(!sections.length){ listEl.innerHTML = '<p style="color:var(--ink-400); font-size:12.5px;">No sections yet — create one above.</p>'; return; }
    listEl.innerHTML = sections.map(s => {
      const activeCount = s.itemIds.filter(iid => items.some(it=>it.id===iid && !it.archived)).length;
      return `<div class="hrx-row" style="cursor:pointer;" onclick="MenuBuilder.openSection('${s.id}')"><div><div class="hrx-row-label">${esc(s.name)}</div><div class="hrx-row-sub">${activeCount} item${activeCount===1?'':'s'}</div></div><span class="chev">›</span></div>`;
    }).join('');
  }

  function toggleNewSectionForm(){
    const form = document.getElementById('mb-new-section-form');
    const showing = form.style.display !== 'none';
    form.style.display = showing ? 'none' : '';
    if(!showing){ document.getElementById('mb-new-section-name').value = ''; document.getElementById('mb-new-section-name').focus(); }
  }
  async function submitNewSection(){
    const nameEl = document.getElementById('mb-new-section-name');
    const name = nameEl.value.trim();
    if(!name){ App.stub('Give this section a name first'); return; }
    if(!currentProductId) return;
    const sections = await getSections();
    sections.push({ id: uid('sect'), productId: currentProductId, name, itemIds: [] });
    await Store.set('menu_sections', sections);
    toggleNewSectionForm();
    App.toast('✓ "' + name + '" created');
    renderSections();
  }

  /* ---------- LEVEL 3: ITEMS ---------- */
  async function openSection(id){
    currentSectionId = id;
    const sections = await getSections();
    const section = sections.find(s=>s.id===id);
    const products = await getProducts();
    const product = products.find(p=>p.id===currentProductId);
    document.getElementById('mb-level-sections').style.display = 'none';
    document.getElementById('mb-level-items').style.display = '';
    document.getElementById('mb-items-title').textContent = (product?product.title:'') + ' → ' + (section?section.name:'');
    document.getElementById('mb-crumb').textContent = 'Settings / Product Central / Menu Builder / ' + (product?product.title:'') + ' / ' + (section?section.name:'');
    renderItemsTable();
  }
  function backToSections(){ currentSectionId = null; openProduct(currentProductId); }

  function itemCardHtml(it, isArchived){
    const thumbStyle = it.image ? `background-image:url('${it.image.replace(/'/g,"")}'); background-size:cover; background-position:center;` : `background:linear-gradient(155deg,#F4E9D4,#E3CFA0);`;
    const typeLabel = it.itemType==='retail' ? 'Retail' : 'Recipe';
    return `<div class="card" style="padding:0; overflow:hidden;${isArchived?' opacity:0.65;':''}">
      <div style="height:90px; ${thumbStyle} display:flex; align-items:center; justify-content:center; font-size:26px; cursor:pointer;" onclick="MenuBuilder.openItemEditor('${it.id}')">${it.image?'':(it.itemType==='retail'?'🏷':'🍽')}</div>
      <div style="padding:12px 14px;">
        <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px;">
          <b style="font-size:13px; color:var(--navy-950); cursor:pointer; line-height:1.3;" onclick="MenuBuilder.openItemEditor('${it.id}')">${esc(it.name)}</b>
          ${isArchived
            ? `<span style="cursor:pointer; color:var(--gold-600); font-size:10.5px; font-weight:700; white-space:nowrap; flex:none;" onclick="MenuBuilder.restoreItem('${it.id}')">⇄ Restore</span>`
            : `<span style="cursor:pointer; color:var(--danger-600); font-size:13px; flex:none;" onclick="MenuBuilder.archiveItem('${it.id}')" title="Remove from section — archives it">🗑</span>`}
        </div>
        <div style="display:flex; gap:9px; margin-top:7px; font-size:10.5px; color:var(--ink-400); flex-wrap:wrap;">
          <span>${typeLabel}</span>
          <span>❓ ${it.questions.length}</span>
          ${it.itemType!=='retail' ? `<span>📖 ${it.ingredients.length}</span><span>📝 ${it.steps.length}</span>` : ''}
        </div>
      </div>
    </div>`;
  }

  async function renderItemsTable(){
    const sections = await getSections();
    const section = sections.find(s=>s.id===currentSectionId);
    const items = await getItems();
    const activeItems = section ? section.itemIds.map(id=>items.find(it=>it.id===id)).filter(it=>it && !it.archived) : [];

    const grid = document.getElementById('mb-items-grid');
    grid.innerHTML = activeItems.length ? activeItems.map(it=>itemCardHtml(it,false)).join('') : '<p style="color:var(--ink-400); font-size:12.5px; grid-column:1/-1;">No items in this section yet.</p>';

    renderArchivedTable(items);
  }

  function renderArchivedTable(items){
    const archived = items.filter(it=>it.archived);
    const grid = document.getElementById('mb-archived-grid');
    grid.innerHTML = archived.length ? archived.map(it=>itemCardHtml(it,true)).join('') : '<p style="color:var(--ink-400); font-size:12.5px; grid-column:1/-1;">Nothing archived yet.</p>';
  }

  async function archiveItem(itemId){
    const items = await getItems();
    const item = items.find(it=>it.id===itemId);
    if(!item) return;
    item.archived = true;
    await Store.set('menu_items', items);
    renderItemsTable();
    App.toast('🗑 "' + item.name + '" archived — its questions came out of the section quiz too');
  }

  async function restoreItem(itemId){
    const items = await getItems();
    const item = items.find(it=>it.id===itemId);
    if(!item) return;
    item.archived = false;
    await Store.set('menu_items', items);
    renderItemsTable();
    App.toast('⇄ "' + item.name + '" restored');
  }

  /* ---------- ITEM EDITOR ---------- */
  function blankItem(itemType){
    return { id:null, name:'', description:'', image:'', video:'', isIngredient:false, servings:'', timeToCustomer:'',
      tableware:'', serveWith:'', allergens:[], prices:[{size:'',price:''}], itemType, hasRecipe:true, makerRequired:false,
      overview:'', unitSystem:'metric', ingredients:[{name:'',metric:'',imperial:''}], steps:[{type:'text',content:''}],
      comment:'', questions:[], archived:false };
  }

  async function openItemEditor(itemId, defaultType){
    editingItemId = itemId;
    let data;
    if(itemId){
      const items = await getItems();
      data = items.find(it=>it.id===itemId) || blankItem(defaultType||'recipe');
    } else {
      data = blankItem(defaultType || 'recipe');
    }
    document.getElementById('mie-title').textContent = itemId ? 'Edit Item' : 'Create Item';
    document.getElementById('mie-name').value = data.name || '';
    document.getElementById('mie-desc').value = data.description || '';
    document.getElementById('mie-img').value = data.image || '';
    document.getElementById('mie-video').value = data.video || '';
    document.getElementById('mie-servings').value = data.servings || '';
    document.getElementById('mie-ttc').value = data.timeToCustomer || '';
    document.getElementById('mie-is-ingredient').checked = !!data.isIngredient;
    document.getElementById('mie-tableware').value = data.tableware || '';
    document.getElementById('mie-servewith').value = data.serveWith || '';
    document.getElementById('mie-has-recipe').checked = data.hasRecipe !== false;
    document.getElementById('mie-maker-required').checked = !!data.makerRequired;
    document.getElementById('mie-overview').value = data.overview || '';
    document.getElementById('mie-comment').value = data.comment || '';

    editingAllergens = [...(data.allergens||[])];
    editingPrices = data.prices && data.prices.length ? JSON.parse(JSON.stringify(data.prices)) : [{size:'',price:''}];
    editingIngredients = data.ingredients && data.ingredients.length ? JSON.parse(JSON.stringify(data.ingredients)) : [{name:'',metric:'',imperial:''}];
    editingSteps = data.steps && data.steps.length ? JSON.parse(JSON.stringify(data.steps)) : [{type:'text',content:''}];
    editingQuestions = JSON.parse(JSON.stringify(data.questions||[]));
    editingUnitSystem = data.unitSystem || 'metric';

    setItemType(data.itemType || 'recipe');
    toggleRecipeSection();
    renderAllergenChips();
    renderPrices();
    renderIngredients();
    renderSteps();
    renderQuestions();
    setUnitSystem(editingUnitSystem);

    const firstTab = document.querySelector('#set-view-itemeditor .lt-tabs .lt-tab');
    if(firstTab) setEditorTab(firstTab, 'basics');
    updateItemPreview();

    Settings.switchSub('itemeditor');
  }

  function closeItemEditor(){ Settings.switchSub('menubuilder'); document.getElementById('mb-level-items').style.display=''; document.getElementById('mb-level-sections').style.display='none'; document.getElementById('mb-level-products').style.display='none'; }

  function setItemType(type){
    editingItemType = type;
    document.getElementById('mie-type-recipe').classList.toggle('active', type==='recipe');
    document.getElementById('mie-type-retail').classList.toggle('active', type==='retail');
    updateItemPreview();
  }

  function setEditorTab(el, tab){
    document.querySelectorAll('#set-view-itemeditor .lt-tabs .lt-tab').forEach(t=>t.classList.remove('active'));
    el.classList.add('active');
    document.querySelectorAll('#set-view-itemeditor .mie-tab-panel').forEach(p=>p.style.display='none');
    document.getElementById('mie-tab-'+tab).style.display = '';
  }

  function updateItemPreview(){
    const nameEl = document.getElementById('mie-name');
    if(!nameEl) return; // editor isn't on screen right now
    document.getElementById('mie-preview-name').textContent = nameEl.value.trim() || 'Untitled item';
    document.getElementById('mie-preview-desc').textContent = document.getElementById('mie-desc').value.trim();

    const imgEl = document.getElementById('mie-preview-img');
    const img = document.getElementById('mie-img').value.trim();
    if(img){ imgEl.style.backgroundImage = `url("${img}")`; imgEl.textContent = ''; }
    else { imgEl.style.backgroundImage = 'none'; imgEl.textContent = editingItemType==='retail' ? '🏷' : '🍽'; }

    document.getElementById('mie-preview-price').textContent = editingPrices.filter(p=>p.size||p.price).map(p=>[p.size,p.price].filter(Boolean).join(' ')).join(' · ');
    document.getElementById('mie-preview-allergens').innerHTML = editingAllergens.map(a=>`<span class="su-chip" style="font-size:10px; padding:4px 9px;">${esc(a)}</span>`).join('');
  }

  function toggleRecipeSection(){
    document.getElementById('mie-recipe-section').style.display = document.getElementById('mie-has-recipe').checked ? '' : 'none';
  }

  function renderAllergenChips(){
    document.getElementById('mie-allergen-chips').innerHTML = editingAllergens.map((a,i) =>
      `<span class="su-chip">${esc(a)} <span style="cursor:pointer;" onclick="MenuBuilder.removeAllergen(${i})">✕</span></span>`).join('') || '<span style="font-size:11.5px; color:var(--ink-400);">None selected</span>';
  }
  function addAllergen(name){ if(!name || editingAllergens.includes(name)) return; editingAllergens.push(name); renderAllergenChips(); updateItemPreview(); }
  function removeAllergen(i){ editingAllergens.splice(i,1); renderAllergenChips(); updateItemPreview(); }

  function renderPrices(){
    document.getElementById('mie-prices').innerHTML = editingPrices.map((p,i) => `
      <div class="grid2" style="margin-bottom:8px;">
        <input class="field-input" type="text" placeholder="Size (e.g. Regular)" value="${esc(p.size)}" oninput="MenuBuilder.updatePrice(${i},'size',this.value)">
        <input class="field-input" type="text" placeholder="Price (e.g. 12.50)" value="${esc(p.price)}" oninput="MenuBuilder.updatePrice(${i},'price',this.value)">
      </div>`).join('');
  }
  function addPriceRow(){ editingPrices.push({size:'',price:''}); renderPrices(); }
  function updatePrice(i,field,val){ editingPrices[i][field] = val; updateItemPreview(); }

  function renderIngredients(){
    document.getElementById('mie-ingredients').innerHTML = editingIngredients.map((ing,i) => {
      const showMetric = editingUnitSystem!=='imperial', showImperial = editingUnitSystem!=='metric';
      return `<div style="display:grid; grid-template-columns:1.6fr ${showMetric&&showImperial?'0.8fr 0.8fr':'0.9fr'} 40px; gap:8px; margin-bottom:8px; align-items:center;">
        <input class="field-input" type="text" placeholder="Ingredient name" value="${esc(ing.name)}" oninput="MenuBuilder.updateIngredient(${i},'name',this.value)">
        ${showMetric?`<input class="field-input" type="text" placeholder="Metric (e.g. 200g)" value="${esc(ing.metric||'')}" oninput="MenuBuilder.updateIngredient(${i},'metric',this.value)">`:''}
        ${showImperial?`<input class="field-input" type="text" placeholder="Imperial (e.g. 7oz)" value="${esc(ing.imperial||'')}" oninput="MenuBuilder.updateIngredient(${i},'imperial',this.value)">`:''}
        <div class="evb-q-del" onclick="MenuBuilder.removeIngredientRow(${i})">🗑</div>
      </div>`;
    }).join('');
  }
  function addIngredientRow(){ editingIngredients.push({name:'',metric:'',imperial:''}); renderIngredients(); }
  function removeIngredientRow(i){ editingIngredients.splice(i,1); renderIngredients(); }
  function updateIngredient(i,field,val){ editingIngredients[i][field] = val; }
  function setUnitSystem(sys){
    editingUnitSystem = sys;
    document.getElementById('mie-unit-metric').classList.toggle('active', sys==='metric');
    document.getElementById('mie-unit-imperial').classList.toggle('active', sys==='imperial');
    document.getElementById('mie-unit-both').classList.toggle('active', sys==='both');
    renderIngredients();
  }

  function renderSteps(){
    document.getElementById('mie-steps').innerHTML = editingSteps.map((st,i) => `
      <div class="evb-q-card">
        <div class="evb-q-top">
          <div class="evb-q-num">${i+1}</div>
          <textarea class="evb-q-text" style="min-height:36px;" placeholder="Step ${i+1}…" oninput="MenuBuilder.updateStep(${i},'content',this.value)">${esc(st.content)}</textarea>
          <div class="evb-q-del" onclick="MenuBuilder.removeStepRow(${i})">🗑</div>
        </div>
        <div class="evb-toggle-grp">
          <div class="evb-toggle-opt ${st.type==='text'?'active':''}" onclick="MenuBuilder.setStepType(${i},'text')">Text</div>
          <div class="evb-toggle-opt ${st.type==='image'?'active':''}" onclick="MenuBuilder.setStepType(${i},'image')">Image</div>
          <div class="evb-toggle-opt ${st.type==='video'?'active':''}" onclick="MenuBuilder.setStepType(${i},'video')">Video</div>
        </div>
        ${st.type!=='text' ? `<input class="field-input" style="margin-top:8px;" type="text" placeholder="${st.type==='image'?'Image':'Video'} URL for this step…" value="${esc(st.mediaUrl||'')}" oninput="MenuBuilder.updateStep(${i},'mediaUrl',this.value)">` : ''}
      </div>`).join('');
  }
  function addStepRow(){ editingSteps.push({type:'text',content:''}); renderSteps(); }
  function removeStepRow(i){ editingSteps.splice(i,1); renderSteps(); }
  function updateStep(i,field,val){ editingSteps[i][field] = val; }
  function setStepType(i,type){ editingSteps[i].type = type; renderSteps(); }

  function renderQuestions(){
    document.getElementById('mie-questions').innerHTML = editingQuestions.map((q,i) => `
      <div class="evb-q-card">
        <div class="evb-q-top">
          <div class="evb-q-num">${i+1}</div>
          <input class="evb-q-text" placeholder="Question about this item…" value="${esc(q.text)}" oninput="MenuBuilder.updateQuestion(${i},'text',this.value)">
          <div class="evb-q-del" onclick="MenuBuilder.removeQuestionRow(${i})">🗑</div>
        </div>
        <div class="grid2">
          <input class="field-input" placeholder="Correct answer" value="${esc(q.correct||'')}" oninput="MenuBuilder.updateQuestion(${i},'correct',this.value)">
          <input class="field-input" placeholder="Wrong option" value="${esc(q.wrong||'')}" oninput="MenuBuilder.updateQuestion(${i},'wrong',this.value)">
        </div>
      </div>`).join('');
  }
  function addQuestionRow(){ editingQuestions.push({text:'',correct:'',wrong:''}); renderQuestions(); }
  function removeQuestionRow(i){ editingQuestions.splice(i,1); renderQuestions(); }
  function updateQuestion(i,field,val){ editingQuestions[i][field] = val; }

  async function saveItem(){
    const name = document.getElementById('mie-name').value.trim();
    if(!name){ App.stub('Give this item a name first'); return; }

    const data = {
      id: editingItemId || uid('item'),
      name,
      description: document.getElementById('mie-desc').value.trim(),
      image: document.getElementById('mie-img').value.trim(),
      video: document.getElementById('mie-video').value.trim(),
      isIngredient: document.getElementById('mie-is-ingredient').checked,
      servings: document.getElementById('mie-servings').value.trim(),
      timeToCustomer: document.getElementById('mie-ttc').value.trim(),
      tableware: document.getElementById('mie-tableware').value.trim(),
      serveWith: document.getElementById('mie-servewith').value.trim(),
      allergens: editingAllergens,
      prices: editingPrices.filter(p=>p.size||p.price),
      itemType: editingItemType,
      hasRecipe: document.getElementById('mie-has-recipe').checked,
      makerRequired: document.getElementById('mie-maker-required').checked,
      overview: document.getElementById('mie-overview').value.trim(),
      unitSystem: editingUnitSystem,
      ingredients: editingIngredients.filter(i=>i.name),
      steps: editingSteps.filter(s=>s.content || s.mediaUrl),
      comment: document.getElementById('mie-comment').value.trim(),
      questions: editingQuestions.filter(q=>q.text),
      archived: false,
    };

    const items = await getItems();
    if(editingItemId){
      const idx = items.findIndex(it=>it.id===editingItemId);
      if(idx>=0) items[idx] = data; else items.push(data);
    } else {
      items.push(data);
      const sections = await getSections();
      const section = sections.find(s=>s.id===currentSectionId);
      if(section){ section.itemIds.push(data.id); await Store.set('menu_sections', sections); }
    }
    await Store.set('menu_items', items);
    App.toast('✓ "' + name + '" saved');
    editingItemId = data.id;
    closeItemEditor();
    renderItemsTable();
  }

  /* ---------- STORAGE OVERVIEW ---------- */
  async function renderProductsOverview(){
    const tbody = document.getElementById('pc-products-tbody');
    if(!tbody) return;
    const products = await getProducts();
    if(!products.length){ tbody.innerHTML = '<tr><td colspan="4" style="color:var(--ink-400);">No menus yet — create one in Menu Builder.</td></tr>'; return; }
    const sections = await getSections();
    const items = await getItems();
    tbody.innerHTML = products.map(p => {
      const pSections = sections.filter(s=>s.productId===p.id);
      const activeCount = pSections.reduce((sum,s)=>sum + s.itemIds.filter(id=>items.some(it=>it.id===id && !it.archived)).length, 0);
      return `<tr>
        <td class="op-title-link" style="color:var(--gold-600); font-weight:700; cursor:pointer;" onclick="Settings.selectSub(document.querySelector('[onclick*=\\'menubuilder\\']'),'menubuilder'); MenuBuilder.openProduct('${p.id}');">${esc(p.title)}</td>
        <td>${pSections.length}</td>
        <td>${activeCount}</td>
        <td></td>
      </tr>`;
    }).join('');
  }

  async function renderStorageOverview(){
    const products = await getProducts();
    const sections = await getSections();
    const items = await getItems();
    const el = document.getElementById('mb-storage-tree');
    if(!products.length){ el.innerHTML = '<p style="color:var(--ink-400); font-size:12.5px;">Nothing stored yet.</p>'; return; }

    el.innerHTML = products.map(p => {
      const pSections = sections.filter(s=>s.productId===p.id);
      return `<div class="card" style="padding:18px 20px; margin-bottom:14px;">
        <b style="display:block; font-family:var(--font-display,'Fraunces',serif); font-size:15px; color:var(--navy-950); margin-bottom:8px;">🍽 ${esc(p.title)}</b>
        ${pSections.map(s => {
          const activeItems = s.itemIds.map(id=>items.find(it=>it.id===id)).filter(it=>it && !it.archived);
          const archivedInSection = s.itemIds.map(id=>items.find(it=>it.id===id)).filter(it=>it && it.archived);
          return `<div style="margin-left:16px; margin-bottom:10px; padding-left:12px; border-left:2px solid var(--line);">
            <b style="font-size:12.5px; color:var(--gold-600);">📋 ${esc(s.name)}</b> <span style="font-size:11px; color:var(--ink-400);">— ${activeItems.length} active${archivedInSection.length?', '+archivedInSection.length+' archived':''}</span>
            <div style="margin-left:14px; margin-top:4px; display:flex; flex-wrap:wrap; gap:6px;">
              ${activeItems.map(it=>`<span class="su-chip" style="background:var(--cream-100); border-color:var(--line); color:var(--ink-600);">${it.itemType==='retail'?'🏷':'📖'} ${esc(it.name)} · ${it.questions.length}q</span>`).join('') || '<span style="font-size:11px; color:var(--ink-400);">No items</span>'}
            </div>
          </div>`;
        }).join('') || '<div style="margin-left:16px; font-size:11.5px; color:var(--ink-400);">No sections yet</div>'}
      </div>`;
    }).join('');
  }

  return { renderProducts, toggleNewProductForm, submitNewProduct, openProduct, backToProducts, toggleNewSectionForm, submitNewSection, openSection, backToSections,
    renderItemsTable, archiveItem, restoreItem, openItemEditor, closeItemEditor, setItemType, setEditorTab, updateItemPreview, toggleRecipeSection,
    addAllergen, removeAllergen, addPriceRow, updatePrice, addIngredientRow, removeIngredientRow, updateIngredient, setUnitSystem,
    addStepRow, removeStepRow, updateStep, setStepType, addQuestionRow, removeQuestionRow, updateQuestion, saveItem, renderStorageOverview, renderProductsOverview };
})();

