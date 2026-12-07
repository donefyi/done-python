window.DeleteLog = (function(){
  let items = [];
  const restoreFns = {};
  let seq = 0;
  let loaded = false;

  async function load(){
    const saved = await Store.get('deleted_items');
    if(saved) items = saved;
    loaded = true;
    render();
  }

  function persist(){ Store.set('deleted_items', items); }

  function softDelete(area, label, meta, restoreFn){
    seq++;
    const id = 'del' + Date.now() + '_' + seq;
    items.unshift({ id, area, label, meta: meta || '', deletedAt: new Date().toISOString(), deletedBy: 'Mark Dickinson' });
    if(restoreFn) restoreFns[id] = restoreFn;
    persist();
    render();
    return id;
  }

  function restore(id){
    const idx = items.findIndex(i=>i.id===id);
    if(idx===-1) return;
    const entry = items[idx];
    const fn = restoreFns[id];
    if(fn){
      fn();
      delete restoreFns[id];
      items.splice(idx,1);
      persist();
      render();
      App.stub(entry.label + ' restored');
    } else {
      App.stub("This entry can't be auto-restored — it's kept here for the record. Recreate it from " + entry.area + '.');
    }
  }

  function purge(id){
    const entry = items.find(i=>i.id===id);
    if(!entry) return;
    if(!confirm('Permanently delete "'+entry.label+'"? This removes it from the Log for good — it cannot be undone.')) return;
    items = items.filter(i=>i.id!==id);
    delete restoreFns[id];
    persist();
    render();
  }

  function purgeAll(){
    if(!items.length) return;
    if(!confirm('Permanently delete all '+items.length+' item(s) in the Log? This cannot be undone.')) return;
    items = [];
    persist();
    render();
  }

  function esc(s){ return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  function render(){
    const tbody = document.getElementById('dellog-tbody');
    const countEl = document.getElementById('dellog-count');
    if(countEl) countEl.textContent = items.length;
    if(!tbody) return;
    if(!loaded){ tbody.innerHTML = '<tr><td colspan="5" style="text-align:center; color:var(--ink-400); padding:20px;">Loading…</td></tr>'; return; }
    if(!items.length){ tbody.innerHTML = '<tr><td colspan="5" style="text-align:center; color:var(--ink-400); padding:20px;">Nothing deleted yet — this is where every deletion across the platform lands.</td></tr>'; return; }
    tbody.innerHTML = items.map(it=>{
      const when = new Date(it.deletedAt);
      const canRestore = !!restoreFns[it.id];
      return `<tr>
        <td><b>${esc(it.area)}</b></td>
        <td>${esc(it.label)}${it.meta ? '<div style="font-size:11px; color:var(--ink-400,#a39a89);">'+esc(it.meta)+'</div>' : ''}</td>
        <td>${when.toLocaleString()}</td>
        <td>${esc(it.deletedBy)}</td>
        <td><div class="row-actions">${canRestore ? `<div class="ra-mini" onclick="DeleteLog.restore('${it.id}')" title="Restore">↺</div>` : `<span style="font-size:10.5px; color:var(--ink-400,#a39a89); margin-right:6px;">no auto-restore</span>`}<div class="ra-mini danger" onclick="DeleteLog.purge('${it.id}')" title="Permanently delete">🗑</div></div></td>
      </tr>`;
    }).join('');
  }

  load();
  return { softDelete, restore, purge, purgeAll, render };
})();

