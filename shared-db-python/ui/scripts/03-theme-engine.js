/* =====================================================================
   THEME ENGINE — live white-label theming (colors, logo, brand name,
   typography). Every color on the platform derives from three base
   colors (Primary / Accent / Background) via HSL tint generation, so
   picking one color instantly re-themes the whole app through the
   existing CSS custom properties.
   ===================================================================== */
window.ThemeEngine = (function(){
  const root = document.documentElement;

  function hexToRgb(hex){
    hex = hex.replace('#','');
    if(hex.length === 3) hex = hex.split('').map(c=>c+c).join('');
    const num = parseInt(hex, 16);
    return { r:(num>>16)&255, g:(num>>8)&255, b:num&255 };
  }
  function rgbToHex(r,g,b){
    return '#' + [r,g,b].map(v=>Math.max(0,Math.min(255,Math.round(v))).toString(16).padStart(2,'0')).join('');
  }
  function rgbToHsl(r,g,b){
    r/=255; g/=255; b/=255;
    const max=Math.max(r,g,b), min=Math.min(r,g,b);
    let h,s,l=(max+min)/2;
    if(max===min){ h=s=0; }
    else{
      const d = max-min;
      s = l>0.5 ? d/(2-max-min) : d/(max+min);
      switch(max){
        case r: h=(g-b)/d+(g<b?6:0); break;
        case g: h=(b-r)/d+2; break;
        case b: h=(r-g)/d+4; break;
      }
      h/=6;
    }
    return { h:h*360, s:s*100, l:l*100 };
  }
  function hslToRgb(h,s,l){
    h/=360; s/=100; l/=100;
    if(s===0){ const v=l*255; return {r:v,g:v,b:v}; }
    const q = l<0.5 ? l*(1+s) : l+s-l*s;
    const p = 2*l-q;
    function hue2rgb(t){
      if(t<0) t+=1; if(t>1) t-=1;
      if(t<1/6) return p+(q-p)*6*t;
      if(t<1/2) return q;
      if(t<2/3) return p+(q-p)*(2/3-t)*6;
      return p;
    }
    return { r:hue2rgb(h+1/3)*255, g:hue2rgb(h)*255, b:hue2rgb(h-1/3)*255 };
  }
  function isValidHex(hex){ return /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.test(hex); }

  function lighten(hex, amt){
    const {r,g,b} = hexToRgb(hex);
    const hsl = rgbToHsl(r,g,b);
    hsl.l = Math.min(97, hsl.l + amt);
    const rgb = hslToRgb(hsl.h, hsl.s, hsl.l);
    return rgbToHex(rgb.r, rgb.g, rgb.b);
  }
  function darken(hex, amt){
    const {r,g,b} = hexToRgb(hex);
    const hsl = rgbToHsl(r,g,b);
    hsl.l = Math.max(3, hsl.l - amt);
    const rgb = hslToRgb(hsl.h, hsl.s, hsl.l);
    return rgbToHex(rgb.r, rgb.g, rgb.b);
  }
  function desaturate(hex, amt){
    const {r,g,b} = hexToRgb(hex);
    const hsl = rgbToHsl(r,g,b);
    hsl.s = Math.max(0, hsl.s - amt);
    const rgb = hslToRgb(hsl.h, hsl.s, hsl.l);
    return rgbToHex(rgb.r, rgb.g, rgb.b);
  }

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
  let current = { ...PRESETS.default, brandName:'', brandDesc:'', logo:null, font:'fraunces', intro_video:null, outro_video:null };
  let loading;
  let loaded = false;
  let saving = false;
  let loadError = '';

  function applyColors(){
    const p = current.primary, a = current.accent, bg = current.background;

    root.style.setProperty('--navy-950', p);
    root.style.setProperty('--navy-900', lighten(p, 3));
    root.style.setProperty('--navy-800', lighten(p, 10));
    root.style.setProperty('--navy-700', lighten(p, 16));
    root.style.setProperty('--navy-600', lighten(p, 21));

    root.style.setProperty('--gold-600', darken(a, 10));
    root.style.setProperty('--gold-500', a);
    root.style.setProperty('--gold-300', lighten(a, 20));
    root.style.setProperty('--gold-100', lighten(a, 34));

    root.style.setProperty('--cream-50', bg);
    root.style.setProperty('--cream-100', darken(bg, 3));
    root.style.setProperty('--line', desaturate(darken(bg, 10), 20));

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
    const map = { fraunces:"'Fraunces', serif", inter:"'Inter', sans-serif" };
    root.style.setProperty('--font-display', map[fontKey] || map.fraunces);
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
