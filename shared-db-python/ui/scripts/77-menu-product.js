/* =====================================================================
   MENU / PRODUCT module — multi-brand menu selector
   ===================================================================== */
window.MenuProduct = (function(){
  let currentProductId = null;
  let currentSectionId = null;

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  async function render(){
    const products = (await Store.get('menu_products')) || [];
    const chipsEl = document.getElementById('mn-menu-select');
    if(!chipsEl) return; // page isn't on screen right now
    if(!products.length){
      chipsEl.innerHTML = '<p style="font-size:12.5px; color:var(--ink-400);">No menus have been set up yet — an admin adds these in Settings → Product Central → Menu Builder.</p>';
      document.getElementById('mn-cover-title').textContent = 'No menu yet';
      document.getElementById('mn-cover-meta').textContent = '';
      document.getElementById('mn-tc-track').innerHTML = '';
      document.getElementById('mn-items-list').innerHTML = '';
      document.getElementById('mn-quiz-row').innerHTML = '';
      return;
    }
    chipsEl.innerHTML = products.map((p,i) => `<div class="mn-menu-chip${i===0?' active':''}" onclick="MenuProduct.selectMenu(this,'${p.id}')"><span class="logo" style="background:linear-gradient(155deg,#15335C,#0A1F3A);">${esc(p.title.slice(0,2).toUpperCase())}</span>${esc(p.title)}</div>`).join('');
    await selectMenu(chipsEl.querySelector('.mn-menu-chip'), products[0].id);
  }

  async function selectMenu(el, productId){
    document.querySelectorAll('#mn-menu-select .mn-menu-chip').forEach(c=>c.classList.remove('active'));
    if(el) el.classList.add('active');
    currentProductId = productId;
    const products = (await Store.get('menu_products')) || [];
    const product = products.find(p=>p.id===productId);
    const sections = ((await Store.get('menu_sections')) || []).filter(s=>s.productId===productId);
    const items = (await Store.get('menu_items')) || [];
    const activeItemCount = sections.reduce((sum,s)=>sum + s.itemIds.filter(id=>items.some(it=>it.id===id && !it.archived)).length, 0);

    document.getElementById('mn-cover-icon').textContent = '🍽';
    document.getElementById('mn-cover-title').textContent = product ? product.title : '';
    document.getElementById('mn-cover-meta').textContent = activeItemCount + ' item' + (activeItemCount===1?'':'s') + ' · ' + sections.length + ' section' + (sections.length===1?'':'s');

    renderSectionPills(sections);
    if(sections.length) await selectSection(null, sections[0].id);
    else {
      document.getElementById('mn-items-list').innerHTML = '<p style="font-size:12.5px; color:var(--ink-400);">No sections in this menu yet.</p>';
      document.getElementById('mn-quiz-row').innerHTML = '';
      document.getElementById('mn-progress-title').textContent = '— your progress';
    }
  }

  function renderSectionPills(sections){
    document.getElementById('mn-tc-track').innerHTML = sections.map((s,i) => `<div class="sect-pill${i===0?' active':''}" onclick="MenuProduct.selectSection(this,'${s.id}')">${esc(s.name)}</div>`).join('');
  }

  function scrollPills(dir){
    const track = document.getElementById('mn-tc-track');
    if(track && typeof track.scrollBy === 'function') track.scrollBy({left: dir*160, behavior:'smooth'});
  }

  async function selectSection(el, sectionId){
    if(el){
      document.querySelectorAll('#mn-tc-track .sect-pill').forEach(p=>p.classList.remove('active'));
      el.classList.add('active');
    }
    currentSectionId = sectionId;
    const sections = (await Store.get('menu_sections')) || [];
    const section = sections.find(s=>s.id===sectionId);
    const items = (await Store.get('menu_items')) || [];
    const activeItems = section ? section.itemIds.map(id=>items.find(it=>it.id===id)).filter(it=>it && !it.archived) : [];

    document.getElementById('mn-progress-title').textContent = (section?section.name:'') + ' — your progress';
    const totalQuestions = activeItems.reduce((sum,it)=>sum+(it.questions?it.questions.length:0), 0);
    document.getElementById('mn-progress-qcount').textContent = totalQuestions + ' question' + (totalQuestions===1?'':'s');
    document.getElementById('mn-progress-status').textContent = totalQuestions ? 'Not yet started' : 'No quiz yet';

    renderItems(activeItems);
    renderQuizRow(section, activeItems, totalQuestions);
  }

  function renderItems(items){
    const el = document.getElementById('mn-items-list');
    if(!items.length){ el.innerHTML = '<p style="font-size:12.5px; color:var(--ink-400);">No items in this section yet.</p>'; return; }
    el.innerHTML = items.map(it => {
      const priceHtml = (it.prices||[]).filter(p=>p.size||p.price).map(p=>`<span class="mi-price">${esc(p.size)} ${esc(p.price)}</span>`).join('');
      const thumb = it.image
        ? `<div class="mi-thumb" style="background-image:url('${it.image.replace(/'/g,"")}'); background-size:cover; background-position:center;"></div>`
        : `<div class="mi-thumb" style="background:linear-gradient(155deg,#F4E9D4,#E3CFA0); display:flex; align-items:center; justify-content:center; font-size:22px;">${it.itemType==='retail'?'🏷':'🍽'}</div>`;
      return `<div class="menu-item" style="cursor:pointer;" onclick="MenuProduct.openItemDetail('${it.id}')">
        ${thumb}
        <div class="mi-body">
          <h4>${esc(it.name)}</h4>
          <p>${esc(it.description||'')}</p>
          <div class="mi-price-row">${priceHtml}</div>
        </div>
      </div>`;
    }).join('');
  }

  function renderQuizRow(section, items, totalQuestions){
    const el = document.getElementById('mn-quiz-row');
    if(!section){ el.innerHTML = ''; return; }
    if(!totalQuestions){ el.innerHTML = '<p style="font-size:12.5px; color:var(--ink-400);">No quiz questions have been added to this section yet.</p>'; return; }
    el.innerHTML = `<div class="quiz-row">
      <div class="quiz-ico pending">?</div>
      <div class="quiz-body"><b>${esc(section.name)}</b><span>${totalQuestions} question${totalQuestions===1?'':'s'} from ${items.length} item${items.length===1?'':'s'}</span></div>
      <button class="quiz-btn" onclick="MenuProduct.startQuiz('${section.id}')">Start Quiz</button>
    </div>`;
  }

  /* ---------- ITEM DETAIL PANEL — recipe + "what the waiter should know" ---------- */
  async function openItemDetail(itemId){
    const items = (await Store.get('menu_items')) || [];
    const item = items.find(it=>it.id===itemId);
    if(!item) return;
    renderItemDetail(item);
    const scrim = document.getElementById('miScrim'), panel = document.getElementById('miPanel');
    if(scrim) scrim.classList.add('show');
    if(panel) panel.classList.add('show');
  }

  function closeItemDetail(){
    const scrim = document.getElementById('miScrim'), panel = document.getElementById('miPanel');
    if(scrim) scrim.classList.remove('show');
    if(panel) panel.classList.remove('show');
  }

  function h4(text){ return `<h4 style="font-family:var(--font-display,'Fraunces',serif); font-weight:500; font-size:15px; color:var(--navy-950); margin:20px 0 10px;">${text}</h4>`; }

  function renderItemDetail(item){
    document.getElementById('mi-type').textContent = item.itemType==='retail' ? 'Retail item' : 'Recipe item';
    document.getElementById('mi-name').textContent = item.name;
    const priceText = (item.prices||[]).filter(p=>p.size||p.price).map(p=>[p.size,p.price].filter(Boolean).join(' ')).join(' · ');
    document.getElementById('mi-meta').textContent = priceText || 'No price on file';

    const heroHtml = item.image
      ? `<div style="height:130px; border-radius:12px; margin-bottom:16px; background-image:url('${item.image.replace(/'/g,"")}'); background-size:cover; background-position:center;"></div>` : '';

    const allergensHtml = (item.allergens && item.allergens.length)
      ? item.allergens.map(a=>`<span style="display:inline-flex; align-items:center; background:var(--gold-100); border:1px solid var(--gold-300); color:var(--gold-600); font-size:11px; font-weight:700; padding:5px 10px; border-radius:999px; margin:0 6px 6px 0;">${esc(a)}</span>`).join('')
      : '<span style="font-size:11.5px; color:var(--ink-400);">No allergens on file</span>';

    const knowRows = [
      ['Servings', item.servings], ['Time to customer', item.timeToCustomer],
      ['Tableware', item.tableware], ['Serve with', item.serveWith],
    ].filter(([,val])=>val);
    const knowHtml = knowRows.length
      ? knowRows.map(([label,val])=>`<div style="display:flex; justify-content:space-between; gap:12px; padding:9px 0; border-bottom:1px dashed var(--line); font-size:12.5px;"><span style="color:var(--ink-600); font-weight:600;">${label}</span><span style="color:var(--navy-950); font-weight:600; text-align:right;">${esc(val)}</span></div>`).join('')
      : '<p style="font-size:11.5px; color:var(--ink-400);">No service details on file.</p>';

    const makerBadge = item.makerRequired
      ? '<span style="display:inline-block; margin-top:10px; background:var(--danger-100); color:var(--danger-600); font-size:11px; font-weight:700; padding:5px 10px; border-radius:999px;">⚠ Specialist maker required</span>' : '';
    const commentHtml = item.comment ? `<div class="drill-comment" style="margin-top:12px;">"${esc(item.comment)}"</div>` : '';
    const questionCount = (item.questions||[]).length;

    let recipeHtml;
    if(item.hasRecipe && ((item.ingredients&&item.ingredients.length) || (item.steps&&item.steps.length))){
      const ingHtml = (item.ingredients||[]).length
        ? '<ul style="margin:0 0 14px; padding-left:18px; font-size:12.5px; color:var(--ink-900); line-height:1.8;">'
          + item.ingredients.map(ing=>`<li>${esc(ing.name)}${ing.metric?' — '+esc(ing.metric):''}${ing.imperial?' / '+esc(ing.imperial):''}</li>`).join('') + '</ul>' : '';
      const stepHtml = (item.steps||[]).length
        ? item.steps.map((st,i)=>`<div style="display:flex; gap:10px; margin-bottom:10px;">
            <div style="flex:none; width:22px; height:22px; border-radius:50%; background:var(--navy-950); color:#fff; font-size:11px; font-weight:700; display:flex; align-items:center; justify-content:center;">${i+1}</div>
            <div style="font-size:12.5px; color:var(--ink-900); line-height:1.6;">${esc(st.content)}${st.type!=='text' && st.mediaUrl ? `<div style="margin-top:4px;"><a href="${esc(st.mediaUrl)}" target="_blank" rel="noopener" style="color:var(--gold-600); font-weight:700; font-size:11.5px;">${st.type==='image'?'📷':'🎥'} View ${st.type}</a></div>` : ''}</div>
          </div>`).join('') : '';
      recipeHtml = h4('How to make it') + ingHtml + stepHtml;
    } else {
      recipeHtml = h4('How to make it') + `<p style="font-size:11.5px; color:var(--ink-400);">${item.itemType==='retail' ? 'This is a retail item — nothing to prep.' : 'No recipe has been added for this item yet.'}</p>`;
    }

    document.getElementById('mi-body').innerHTML = `
      ${heroHtml}
      ${item.description ? `<p style="font-size:12.5px; color:var(--ink-600); line-height:1.6; margin:0 0 4px;">${esc(item.description)}</p>` : ''}
      ${h4('Allergens')}
      <div style="margin-bottom:6px;">${allergensHtml}</div>
      ${makerBadge}
      ${h4('What the waiter should know')}
      ${knowHtml}
      ${commentHtml}
      ${questionCount ? `<p style="font-size:11px; color:var(--ink-400); margin-top:14px;">📝 ${questionCount} quiz question${questionCount===1?'':'s'} on this item</p>` : ''}
      ${recipeHtml}
    `;
  }

  const miScrimEl = document.getElementById('miScrim'), miCloseEl = document.getElementById('miClose');
  if(miScrimEl) miScrimEl.addEventListener('click', closeItemDetail);
  if(miCloseEl) miCloseEl.addEventListener('click', closeItemDetail);

  async function startQuiz(sectionId){
    // Taking the actual quiz built from these items' questions is a further UI
    // piece beyond wiring the section to its real, aggregated question count.
    const sections = (await Store.get('menu_sections')) || [];
    const section = sections.find(s=>s.id===sectionId);
    App.stub('Quiz for "' + (section?section.name:'this section') + '"');
  }

  return { render, selectMenu, scrollPills, selectSection, openItemDetail, closeItemDetail, startQuiz };
})();


