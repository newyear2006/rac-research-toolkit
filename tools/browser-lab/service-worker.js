/* Generated sw.js contains the exact content hashes of the application shell. */
const scope = self.registration.scope;
const prefix = 'rac-shell-v1:' + scope + ':';
const cacheName = prefix + VERSION;
const urls = new Map(Object.entries(SHELL).map(([name, hash]) => [new URL(name,scope).href, hash]));
const hex = data => Array.from(new Uint8Array(data), b => b.toString(16).padStart(2,'0')).join('');
self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(cacheName);
    // No skipWaiting: a live old client must never receive mixed modules.
    for (const [url, expected] of urls) {
      const response = await fetch(url,{cache:'reload',credentials:'same-origin',redirect:'error'});
      if (!response.ok || response.type==='opaque') throw Error('Shell unavailable: '+url);
      const data = await response.clone().arrayBuffer();
      if (hex(await crypto.subtle.digest('SHA-256',data))!==expected) throw Error('Shell hash mismatch: '+url);
      await cache.put(url,response);
    }
  })());
});
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) if (key.startsWith(prefix) && key!==cacheName) await caches.delete(key);
    await self.clients.claim();
  })());
});
self.addEventListener('fetch', event => {
  const r=event.request;
  if (r.method!=='GET' || r.headers.has('Range')) return;
  const u=new URL(r.url), root=new URL(scope);
  if (u.origin!==root.origin) return;
  let key=u.href;
  if(r.mode==='navigate' && (u.pathname===root.pathname || u.pathname===new URL('index.html',scope).pathname)) key=new URL('index.html',scope).href;
  if (!urls.has(key)) return;
  // Deliberately fail closed on missing shell files instead of mixing releases.
  event.respondWith((async()=> (await (await caches.open(cacheName)).match(key)) || new Response('Offline shell incomplete; close app and reconnect.',{status:503,headers:{'Content-Type':'text/plain'}}))());
});
