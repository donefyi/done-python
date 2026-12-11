/* =====================================================================
   THEME ENGINE — live white-label theming (colors, logo, brand name,
   typography). Every color on the platform derives from three base
   colors (Primary / Accent / Background) via HSL tint generation, so
   picking one color instantly re-themes the whole app through the
   existing CSS custom properties.
   ===================================================================== */
window.ThemeEngine = (function(){
  const palette = window.AcademyPalette;

  function isValidHex(hex){ return /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.test(hex); }

  const PRESETS = {
    default: { primary:'#0A1F3A', accent:'#C6A15B', background:'#FAF7F1' },
    ocean:   { primary:'#0B2E4E', accent:'#3FA0C9', background:'#F2F8FA' },
    forest:  { primary:'#12331F', accent:'#6FA85A', background:'#F5F8F0' },
    sunset:  { primary:'#3A1220', accent:'#E0724A', background:'#FBF3EC' },
    slate:   { primary:'#20242C', accent:'#8C93A6', background:'#F5F6F8' }
  };

  const session = document.getElementById('done-logout');
  const locationKey = session?.dataset.locationKey;
  const endpoint = locationKey && session.dataset.locationThemeUrl
    ? new URL(session.dataset.locationThemeUrl, location.href) : null;
  if(endpoint) endpoint.searchParams.set('selection', locationKey);
  const originalMarks = new Map();
  const uploads = {};
  const previews = {};
  const removed = new Set();
  let current = { ...PRESETS.default, ...palette.initial, brandName:'', brandDesc:'', logo:null, font:palette.initial?.font || 'fraunces', intro_video:null, outro_video:null };
  let loading;
  let loaded = false;
  let saving = false;
  let loadError = '';

  function applyColors(){
    palette.apply(current);

    // sync UI controls
    ['primary','accent','background'].forEach(key=>{
      const shortKey = key === 'background' ? 'bg' : key;
      const hexEl = document.getElementById('tp-'+shortKey+'-hex');
      const pickEl = document.getElementById('tp-'+shortKey+'-picker');
      if(hexEl) hexEl.value = current[key].toUpperCase();
      if(pickEl) pickEl.value = current[key];
    });

    document.querySelectorAll('#tp-preset-grid .tp-preset').forEach(el=>el.classList.remove('active'));
  }

  function setFromHex(kind, hex){
    if(!isValidHex(hex)) return;
    if(hex.length === 4) hex = '#' + hex.slice(1).split('').map(char=>char + char).join('');
    current[kind === 'background' ? 'background' : kind] = hex;
    applyColors();
  }
  function setFromPicker(kind, hex){
    setFromHex(kind, hex);
  }

  function applyPreset(name){
    const preset = PRESETS[name];
    if(!preset) return;
    current.primary = preset.primary;
    current.accent = preset.accent;
    current.background = preset.background;
    applyColors();
    document.querySelectorAll('#tp-preset-grid .tp-preset').forEach(el=>{
      el.classList.toggle('active', el.dataset.preset === name);
    });
  }

  function setFont(el, fontKey){
    current.font = fontKey;
    palette.applyFont(fontKey);
    document.querySelectorAll('#tp-font-row .tp-font-opt').forEach(o=>o.classList.toggle('active', o.dataset.font === fontKey));
  }

  function setBrandName(name){
    current.brandName = name;
    const display = name.trim() || 'Done';
    document.querySelectorAll('[data-brand-mark="wordmark"]').forEach(el=>{
      el.textContent = display.length > 14 ? display.slice(0,14) : display;
    });
    const previewName = document.getElementById('tp-preview-brandname');
    if(previewName) previewName.textContent = name.trim() || 'Your Brand';
  }

  function setBrandDesc(desc){
    current.brandDesc = desc;
  }

  function showLogo(element, url, fallback, alt){
    if(!element) return;
    if(url){
      const image = document.createElement('img');
      image.src = url;
      image.alt = alt;
      element.replaceChildren(image);
    } else {
      element.replaceChildren(...fallback.map(node=>node.cloneNode(true)));
    }
  }

  function applyMedia(){
    const logo = removed.has('logo') ? null : (previews.logo || current.logo);
    document.querySelectorAll('[data-brand-mark="icon"]').forEach(el=>{
      if(!originalMarks.has(el)) originalMarks.set(el, [...el.childNodes].map(node=>node.cloneNode(true)));
      showLogo(el, logo, originalMarks.get(el), 'Brand logo');
    });
    const drop = document.getElementById('tp-logo-drop');
    const placeholder = document.createElement('span');
    placeholder.className = 'ph';
    placeholder.textContent = '🖼️';
    showLogo(drop, logo, [placeholder], 'Logo preview');
    showLogo(document.getElementById('tp-preview-mark'), logo, [document.createTextNode('✓')], '');
    window.CertSettings?.syncLogo(logo);
    for(const key of ['intro', 'outro']){
      const input = key+'_video';
      const url = removed.has(input) ? null : (previews[input] || current[input]);
      const status = document.getElementById('tp-'+key+'-placeholder');
      if(status) status.textContent = url ? '🎬 ✓' : '🎬';
      const preview = document.getElementById('tp-'+key+'-preview');
      if(preview){
        preview.hidden = !url;
        if(url && preview.getAttribute('src') !== url){
          preview.src = url;
        } else if(!url && preview.hasAttribute('src')){
          preview.pause();
          preview.removeAttribute('src');
          preview.load();
        }
      }
    }
  }

  function clearPreview(key){
    if(previews[key]) URL.revokeObjectURL(previews[key]);
    delete previews[key];
  }

  function chooseUpload(key, evt){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    const isLogo = key === 'logo';
    if(file.size > (isLogo ? 900000 : 40 * 1024 * 1024)){
      showStatus(isLogo ? 'Choose a logo under 900 KB.' : 'Choose a video under 40 MB.');
      evt.target.value = '';
      return;
    }
    uploads[key] = file;
    removed.delete(key);
    clearPreview(key);
    previews[key] = URL.createObjectURL(file);
    applyMedia();
    showStatus('Save the theme to upload '+file.name+'.');
  }

  function removeMedia(key){
    delete uploads[key];
    removed.add(key);
    clearPreview(key);
    const input = document.getElementById('tp-'+key.replace('_video','')+'-file');
    if(input) input.value = '';
    applyMedia();
    showStatus('Save the theme to remove this file.');
  }

  function showStatus(message){
    const note = document.getElementById('tp-saved-note');
    if(note) note.textContent = message;
  }

  function renderTheme(){
    applyColors();
    setBrandName(current.brandName);
    setFont(null, current.font);
    applyMedia();
    const brandInput = document.getElementById('tp-brand-name');
    if(brandInput) brandInput.value = current.brandName;
    const descInput = document.getElementById('tp-brand-desc');
    if(descInput) descInput.value = current.brandDesc;
    const preset = Object.entries(PRESETS).find(([, colors])=>
      ['primary','accent','background'].every(key=>colors[key].toLowerCase() === current[key].toLowerCase())
    );
    document.querySelectorAll('#tp-preset-grid .tp-preset').forEach(el=>el.classList.toggle('active', preset?.[0] === el.dataset.preset));
  }

  function applySaved(theme){
    current = { ...theme, brandName:theme.brand_name, brandDesc:theme.brand_description };
    for(const key of Object.keys(previews)) clearPreview(key);
    for(const key of Object.keys(uploads)) delete uploads[key];
    removed.clear();
    for(const key of ['logo', 'intro', 'outro']){
      const input = document.getElementById('tp-'+key+'-file');
      if(input) input.value = '';
    }
    renderTheme();
  }

  async function requestTheme(body){
    const response = await fetch(endpoint, {
      method: body ? 'POST' : 'GET',
      body,
      headers: body ? {'X-CSRFToken': session.querySelector('[name="csrfmiddlewaretoken"]').value} : {},
    });
    const result = await response.json();
    if(!response.ok) throw new Error(result.error || 'Unable to save Template Settings.');
    return result.theme;
  }

  function loadSaved(){
    if(!endpoint || loaded) return Promise.resolve();
    if(!loading){
      loading = requestTheme().then(theme=>{
        loaded = true;
        loadError = '';
        applySaved(theme);
      }).catch(error=>{
        loadError = error instanceof SyntaxError ? 'Unable to load the location theme.' : error.message;
      }).finally(()=>{ loading = null; });
    }
    return loading;
  }

  async function refreshSettings(){
    await loadSaved();
    renderTheme();
    if(loadError) showStatus(loadError);
  }

  async function persist(action){
    if(!endpoint || saving) return;
    if(!loaded){
      showStatus(loadError || 'The location theme is still loading. Try again in a moment.');
      loadSaved();
      return;
    }
    saving = true;
    const buttons = document.querySelectorAll('#set-view-template .tp-actions-card button');
    buttons.forEach(button=>{ button.disabled = true; });
    showStatus('Saving location theme…');
    const body = new FormData();
    body.set('action', action);
    if(action === 'save'){
      for(const key of ['primary','accent','background','font']) body.set(key, current[key]);
      body.set('brand_name', current.brandName);
      body.set('brand_description', current.brandDesc);
      for(const key of Object.keys(uploads)) body.set(key, uploads[key]);
      for(const key of removed) body.set('remove_'+key, '1');
    }
    try {
      applySaved(await requestTheme(body));
      showStatus(action === 'reset' ? 'Location branding reset to Done defaults.' : 'Theme saved for this location.');
    } catch(error){
      showStatus(error instanceof SyntaxError ? 'Unable to save the location theme.' : error.message);
    } finally {
      saving = false;
      buttons.forEach(button=>{ button.disabled = false; });
    }
  }

  loadSaved();

  return {
    setFromHex, setFromPicker, applyPreset, setFont, setBrandName, setBrandDesc, refreshSettings,
    handleLogoUpload: event=>chooseUpload('logo', event), removeLogo: ()=>removeMedia('logo'),
    handleIntroUpload: event=>chooseUpload('intro_video', event), removeIntro: ()=>removeMedia('intro_video'),
    handleOutroUpload: event=>chooseUpload('outro_video', event), removeOutro: ()=>removeMedia('outro_video'),
    save: ()=>persist('save'), reset: ()=>persist('reset'),
  };
})();

/* =====================================================================
   HOME LABELS — Settings / General / Customize Description
   Lets Admin rename the title & subtitle shown on each Home page
   section card. Applies live to #view-home and persists via Store.
   ===================================================================== */
