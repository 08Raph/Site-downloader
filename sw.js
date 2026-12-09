const APP='app-v7';
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(APP).then(c=>c.addAll(['./','./index.html'])))});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k.startsWith('app-')&&k!==APP).map(k=>caches.delete(k)))).then(()=>clients.claim())));
self.addEventListener('fetch',e=>{const url=e.request.url.split(/[?#]/)[0],root=self.registration.scope;
 if(url.startsWith(root+'saved/'))e.respondWith(saved(e.request,url));
 else if(url===root+'oss-pick.html')e.respondWith(new Response('<!doctype html><title></title>',{headers:{'Content-Type':'text/html'}}));
 else if(url===root||url===root+'index.html')e.respondWith(fetch(e.request).catch(()=>caches.match(url)))});
async function locked(){const h=await caches.match(self.registration.scope+'state/mode',{cacheName:'oss-state'});return !!h&&(await h.text())==='locked'}
async function saved(req,url){
 if(await locked())return new Response('Locked',{status:403});
 const id=url.slice(self.registration.scope.length).split('/')[1];
 const hit=await caches.match(url,{cacheName:'saved-'+id});if(!hit)return new Response('Not saved',{status:404});
 const blob=await hit.blob(),headers={'Content-Type':hit.headers.get('Content-Type'),'Content-Security-Policy':"default-src 'self' data: blob:; style-src 'self' 'unsafe-inline' data:; script-src 'none'",'Referrer-Policy':'no-referrer','Accept-Ranges':'bytes'};
 const m=/bytes=(\d*)-(\d*)/.exec(req.headers.get('range')||'');
 if(!m)return new Response(blob,{headers});
 const start=m[1]?+m[1]:Math.max(0,blob.size-+m[2]),end=m[1]&&m[2]?Math.min(+m[2],blob.size-1):blob.size-1;
 headers['Content-Range']=`bytes ${start}-${end}/${blob.size}`;
 return new Response(blob.slice(start,end+1),{status:206,headers})}
