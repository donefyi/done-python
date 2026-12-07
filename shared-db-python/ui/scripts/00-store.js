/* =====================================================================
   STORE — thin wrapper around window.storage so every form submission
   in this prototype persists across reloads. Personal (not shared),
   used to demonstrate real data flow to developers.
   ===================================================================== */
window.Store = (function(){
  function sleep(ms){ return new Promise(r=>setTimeout(r, ms)); }

  // CIRCUIT BREAKER — trips on the very first retryable failure. There's
  // no reason to "collect evidence" first: if the backend is bounced with
  // a rate limit or an internal server error even once, that's already
  // enough signal to stop hammering it. Every one of the ~30 keys this
  // app reads at startup used to retry independently — one clean pause
  // beats dozens of scattered console errors while storage is struggling.
  const COOLDOWN_MS = 15000;
  let breakerOpenUntil = 0;
  function breakerIsOpen(){ return Date.now() < breakerOpenUntil; }
  function tripBreaker(){
    if(breakerIsOpen()) return; // already tripped
    breakerOpenUntil = Date.now() + COOLDOWN_MS;
    // Deliberately silent — no console output, no toast. Storage issues
    // are handled internally (fail-soft reads/writes, cache keeps the
    // app consistent) and aren't something the person using the app
    // needs to be told about.
  }

  // The artifact preview's window.storage occasionally bounces a call
  // with "Message rate limit exceeded" or a transient "Internal server
  // error." Retry a couple of times with backoff — but the moment the
  // breaker trips (including mid-retry, from this very call), stop
  // immediately rather than finishing out the remaining attempts.
  // Hard ceiling on every individual storage call. Retries and the
  // circuit breaker only help if the call actually rejects — if
  // window.storage.get/set ever just hangs (never resolves, never
  // rejects), nothing downstream would ever know to fall back. This
  // forces every single call to settle one way or another.
  function withTimeout(promise, ms){
    return new Promise((resolve, reject) => {
      const t = setTimeout(()=>reject(new Error('storage call timed out')), ms);
      promise.then(v=>{ clearTimeout(t); resolve(v); }, e=>{ clearTimeout(t); reject(e); });
    });
  }

  async function withRetry(fn, label){
    if(breakerIsOpen()) return undefined; // fail fast — no attempt, no log
    const delays = [400, 1200, 2500];
    for(let attempt = 0; attempt <= delays.length; attempt++){
      try { return await withTimeout(fn(), 4000); }
      catch(e){
        const retryable = e && /rate limit|internal server error/i.test(e.message || '');
        if(!retryable) return undefined; // some other failure (including our own timeout) — fail soft, silently
        tripBreaker();
        if(attempt === delays.length || breakerIsOpen()) return undefined; // don't keep retrying once tripped
        await sleep(delays[attempt]);
      }
    }
    return undefined;
  }

  // QUEUE — this is what actually fixes a page-load burst. Around two
  // dozen modules across this app each call Store.get() the moment they
  // initialize, and since they all run in the same synchronous top-to-
  // bottom script pass, all of those calls used to fire in parallel in
  // the same instant — a stampede the storage bridge can't keep up with,
  // which is what produced this exact wall of errors. Every real network
  // call (cache misses and all writes) now goes through one FIFO queue,
  // processed one at a time with a small gap between each, so the
  // storage bridge only ever sees one request at a time no matter how
  // many modules ask for data at once.
  let queue = Promise.resolve();
  const GAP_MS = 90;
  function enqueue(fn){
    const result = queue.then(async ()=>{
      const r = await fn();
      await sleep(GAP_MS);
      return r;
    });
    queue = result.catch(()=>{}); // keep the chain alive even if this item ultimately failed
    return result;
  }

  // In-memory cache, one entry per key — reads never touch the queue (or
  // the network) once a key's been fetched, and writes update the cache
  // immediately so the app never has to wait on the queue to read back
  // what it just wrote.
  const cache = {};

  async function get(key, shared){
    const cacheKey = shared ? key+'::shared' : key;
    if(Object.prototype.hasOwnProperty.call(cache, cacheKey)) return cache[cacheKey];
    const r = await enqueue(()=>withRetry(()=>window.storage.get(key, !!shared), 'get('+key+')'));
    if(r === undefined) return null; // exhausted retries — fail soft, don't cache a failure
    let value = null;
    try{ value = r ? JSON.parse(r.value) : null; }
    catch(e){ value = null; }
    cache[cacheKey] = value;
    return value;
  }
  async function set(key, value, shared){
    const cacheKey = shared ? key+'::shared' : key;
    cache[cacheKey] = value; // optimistic — readable immediately, even before the write-through completes
    const r = await enqueue(()=>withRetry(()=>window.storage.set(key, JSON.stringify(value), !!shared), 'set('+key+')'));
    return r !== undefined;
  }
  async function append(key, item, max, shared){
    const list = (await get(key, shared)) || [];
    list.unshift(item);
    if(max && list.length > max) list.length = max;
    await set(key, list, shared);
    return list;
  }
  return { get, set, append };
})();

