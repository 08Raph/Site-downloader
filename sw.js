const APP='app-v18';
importScripts('crypto.js');
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(APP).then(c=>c.addAll(['./','./index.html','./crypto.js'])))});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k.startsWith('app-')&&k!==APP).map(k=>caches.delete(k)))).then(()=>clients.claim())));
self.addEventListener('fetch',e=>{const url=e.request.url.split(/[?#]/)[0],root=self.registration.scope;
 if(url.startsWith(root+'saved/'))e.respondWith(saved(e.request,url));
 else if(url===root+'oss-pick.html')e.respondWith(new Response('<!doctype html><title></title>',{headers:{'Content-Type':'text/html'}}));
 else if(url===root||url===root+'index.html'||url===root+'crypto.js')e.respondWith(fetch(e.request).catch(()=>caches.match(url)))});
async function locked(){const h=await caches.match(self.registration.scope+'state/mode',{cacheName:'oss-state'});return !!h&&(await h.text())==='locked'}
// The key lives only in the open app's memory. Ask for it each time; it is never written to disk.
async function askKey(){const open=await clients.matchAll({type:'window'});return new Promise(done=>{if(!open.length)return done(null);setTimeout(()=>done(null),3000);
 for(const c of open){const ch=new MessageChannel();ch.port1.onmessage=e=>{if(e.data)done(e.data)};c.postMessage('oss-key',[ch.port2])}})}
async function saved(req,url){
 if(await locked())return new Response('Locked',{status:403});
 const id=url.slice(self.registration.scope.length).split('/')[1];
 const hit=await caches.match(url,{cacheName:'saved-'+id});if(!hit)return new Response('Not saved',{status:404});
 const enc=!!hit.headers.get('X-Enc'),key=enc?await askKey():null;if(enc&&!key)return new Response('Locked',{status:403});
 const blob=enc?null:await hit.blob(),size=enc?+hit.headers.get('X-Size'):blob.size,headers={'Cache-Control':'no-store','Content-Type':hit.headers.get('Content-Type'),'Content-Security-Policy':"default-src 'self' data: blob:; style-src 'self' 'unsafe-inline' data:; script-src 'none'",'Referrer-Policy':'no-referrer','Accept-Ranges':'bytes'};
 const m=/bytes=(\d*)-(\d*)/.exec(req.headers.get('range')||'');
 if(!m)return new Response(enc?await openBlob(key,url,hit):blob,{headers});
 const start=m[1]?+m[1]:Math.max(0,size-+m[2]),last=m[1]&&m[2]?Math.min(+m[2],size-1):size-1,end=enc?Math.min(last,start+4*CH-1):last;
 headers['Content-Range']=`bytes ${start}-${end}/${size}`;
 return new Response(enc?await openBlob(key,url,hit,start,end):blob.slice(start,end+1),{status:206,headers})}
