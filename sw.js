const APP='app-v20';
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
 const cache=await caches.open('saved-'+id),hit=await cache.match(url);if(!hit)return new Response('Not saved',{status:404});
 const split=!!hit.headers.get('X-Parts'),first=split?await cache.match(url+'?part=0'):hit;if(!first)return new Response('Not saved',{status:404});
 const enc=!!first.headers.get('X-Enc'),key=enc?await askKey():null;if(enc&&!key)return new Response('Locked',{status:403});
 const kind=/^(video|audio)\//.exec(hit.headers.get('Content-Type')||'');
 if(kind&&req.mode==='navigate')return new Response(`<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><body style="margin:0;background:#000;display:flex;align-items:center;justify-content:center;min-height:100vh"><${kind[1]} controls playsinline preload="metadata" src="?play" style="width:100%;max-height:100vh"></${kind[1]}>`,{headers:{'Content-Type':'text/html; charset=utf-8'}});
 const blob=enc||split?null:await hit.blob(),size=blob?blob.size:+hit.headers.get('X-Size'),headers={'Cache-Control':'no-store','Content-Type':hit.headers.get('Content-Type'),'Content-Security-Policy':"default-src 'self' data: blob:; style-src 'self' 'unsafe-inline' data:; script-src 'none'",'Referrer-Policy':'no-referrer','Accept-Ranges':'bytes'};
 const m=/bytes=(\d*)-(\d*)/.exec(req.headers.get('range')||'');
 if(!m)return new Response(split?await pieces(cache,key,url,0,size-1):enc?await openBlob(key,url,hit):blob,{headers});
 const start=m[1]?+m[1]:Math.max(0,size-+m[2]),last=m[1]&&m[2]?Math.min(+m[2],size-1):size-1,end=Math.min(last,start+4*CH-1);
 headers['Content-Range']=`bytes ${start}-${end}/${size}`;
 return new Response(split?await pieces(cache,key,url,start,end):enc?await openBlob(key,url,hit,start,end):blob.slice(start,end+1),{status:206,headers})}
