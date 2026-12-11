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

  let current = { ...PRESETS.default, brandName:'', logo:null, font:'fraunces' };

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
    document.querySelectorAll('#tp-font-row .tp-font-opt').forEach(o=>o.classList.remove('active'));
    el.classList.add('active');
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

  function applyIntro(dataUrl){
    current.introVideo = dataUrl;
    const drop = document.getElementById('tp-intro-drop');
    if(dataUrl){
      if(drop) drop.innerHTML = `<span class="ph">🎬 ✓</span>`;
    } else if(drop){
      drop.innerHTML = '<span class="ph" id="tp-intro-placeholder">🎬</span>';
    }
  }
  function handleIntroUpload(evt){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    applyIntro(file.name);
    App.stub('Intro video "'+file.name+'" queued — will play before every live orientation session');
  }
  function removeIntro(){
    const prev = current.introVideo;
    applyIntro(null);
    document.getElementById('tp-intro-file').value = '';
    if(prev) DeleteLog.softDelete('Template Settings — intro video', prev, '', ()=>{ applyIntro(prev); Store.set('theme', current); });
  }

  function applyOutro(dataUrl){
    current.outroVideo = dataUrl;
    const drop = document.getElementById('tp-outro-drop');
    if(dataUrl){
      if(drop) drop.innerHTML = `<span class="ph">🎬 ✓</span>`;
    } else if(drop){
      drop.innerHTML = '<span class="ph" id="tp-outro-placeholder">🎬</span>';
    }
  }
  function handleOutroUpload(evt){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    applyOutro(file.name);
    App.stub('Outro video "'+file.name+'" queued — will play at the end of every live orientation session');
  }
  function removeOutro(){
    const prev = current.outroVideo;
    applyOutro(null);
    document.getElementById('tp-outro-file').value = '';
    if(prev) DeleteLog.softDelete('Template Settings — outro video', prev, '', ()=>{ applyOutro(prev); Store.set('theme', current); });
  }

  function applyLogo(dataUrl){
    current.logo = dataUrl;
    document.querySelectorAll('[data-brand-mark="icon"]').forEach(el=>{
      el.innerHTML = dataUrl ? `<img src="${dataUrl}" alt="Brand logo">` : '✓';
    });
    const drop = document.getElementById('tp-logo-drop');
    const placeholder = document.getElementById('tp-logo-placeholder');
    const previewMark = document.getElementById('tp-preview-mark');
    if(dataUrl){
      if(placeholder) placeholder.outerHTML = `<img src="${dataUrl}" alt="Logo preview">`;
      if(previewMark) previewMark.innerHTML = `<img src="${dataUrl}" alt="">`;
    } else {
      if(drop) drop.innerHTML = '<span class="ph" id="tp-logo-placeholder">🖼️</span>';
      if(previewMark) previewMark.textContent = '✓';
    }
    if(window.CertSettings) CertSettings.syncLogo(dataUrl);
  }

  function handleLogoUpload(evt){
    const file = evt.target.files && evt.target.files[0];
    if(!file) return;
    if(file.size > 900000){
      App.stub('Please choose an image under ~900KB');
      return;
    }
    const reader = new FileReader();
    reader.onload = ()=> applyLogo(reader.result);
    reader.readAsDataURL(file);
  }
  function removeLogo(){
    const prev = current.logo;
    applyLogo(null);
    document.getElementById('tp-logo-file').value = '';
    if(prev) DeleteLog.softDelete('Template Settings — brand logo', 'Brand logo', '', ()=>{ applyLogo(prev); Store.set('theme', current); });
  }

  async function save(){
    await Store.set('theme', current);
    const note = document.getElementById('tp-saved-note');
    if(note){
      note.textContent = '✓ Saved — this theme will load automatically next time';
      setTimeout(()=>{ if(note) note.textContent = ''; }, 3500);
    }
    App.stub('Theme saved as the default look for this platform');
  }

  async function reset(){
    current = { ...PRESETS.default, brandName:'', logo:null, font:'fraunces', brandDesc:'', introVideo:null, outroVideo:null };
    applyColors();
    applyPreset('default');
    setBrandName('');
    applyLogo(null);
    applyIntro(null);
    applyOutro(null);
    const brandInput = document.getElementById('tp-brand-name');
    if(brandInput) brandInput.value = '';
    const descInput = document.getElementById('tp-brand-desc');
    if(descInput) descInput.value = '';
    root.style.setProperty('--font-display', "'Fraunces', serif");
    document.querySelectorAll('#tp-font-row .tp-font-opt').forEach((o,i)=>o.classList.toggle('active', i===0));
    await Store.set('theme', current);
    App.stub('Reset to the default Done look');
  }

  async function loadSaved(){
    const saved = await Store.get('theme');
    if(!saved) return;
    current = { ...current, ...saved };
    applyColors();
    if(current.brandName){
      const brandInput = document.getElementById('tp-brand-name');
      if(brandInput) brandInput.value = current.brandName;
      setBrandName(current.brandName);
    }
    if(current.logo) applyLogo(current.logo);
    if(current.brandDesc){
      const descInput = document.getElementById('tp-brand-desc');
      if(descInput) descInput.value = current.brandDesc;
    }
    if(current.introVideo) applyIntro(current.introVideo);
    if(current.outroVideo) applyOutro(current.outroVideo);
    if(current.font && current.font !== 'fraunces'){
      const el = document.querySelector('#tp-font-row .tp-font-opt[data-font="'+current.font+'"]');
      if(el) setFont(el, current.font);
    }
    const matchedPreset = Object.entries(PRESETS).find(([k,v])=> v.primary===current.primary && v.accent===current.accent && v.background===current.background);
    if(matchedPreset){
      document.querySelectorAll('#tp-preset-grid .tp-preset').forEach(el=>{
        el.classList.toggle('active', el.dataset.preset === matchedPreset[0]);
      });
    }
  }
  loadSaved();

  return { setFromHex, setFromPicker, applyPreset, setFont, setBrandName, setBrandDesc, handleLogoUpload, removeLogo, handleIntroUpload, removeIntro, handleOutroUpload, removeOutro, save, reset, refreshSettings: loadSaved };
})();

/* =====================================================================
   HOME LABELS — Settings / General / Customize Description
   Lets Admin rename the title & subtitle shown on each Home page
   section card. Applies live to #view-home and persists via Store.
   ===================================================================== */
