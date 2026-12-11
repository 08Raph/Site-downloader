// AES-256-GCM for saved files, shared by the app and the service worker.
// Files are sealed in 1 MB chunks (12 byte IV + data + tag) so video can be read in pieces.
const CH=1<<20,SEAL=CH+28;
const aad=(url,i,size)=>new TextEncoder().encode(url+'|'+i+'|'+size);
async function sealRes(key,url,blob,type){const parts=[];
 for(let i=0;i<Math.max(1,Math.ceil(blob.size/CH));i++){const iv=crypto.getRandomValues(new Uint8Array(12));
  const data=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:aad(url,i,blob.size)},key,await blob.slice(i*CH,(i+1)*CH).arrayBuffer());
  parts.push(new Blob([iv,data]))}
 return new Response(new Blob(parts),{headers:{'Content-Type':type,'X-Enc':'1','X-Size':String(blob.size)}})}
// Returns bytes from..to (inclusive) of the original file; all of it by default.
async function openBlob(key,url,res,from=0,to){const box=await res.blob(),size=+res.headers.get('X-Size');if(to===undefined)to=size-1;
 const parts=[],first=Math.floor(from/CH),last=Math.floor(Math.max(from,to)/CH);
 for(let i=first;i<=last;i++){const b=await box.slice(i*SEAL,(i+1)*SEAL).arrayBuffer();
  const data=await crypto.subtle.decrypt({name:'AES-GCM',iv:b.slice(0,12),additionalData:aad(url,i,size)},key,b.slice(12));
  parts.push(new Blob([data]))}
 return new Blob(parts).slice(from-first*CH,to+1-first*CH)}
// Videos are stored as 4 MB pieces, so playing one never loads the whole file into memory.
const PIECE=4*CH;
async function pieces(cache,key,url,from,to){const first=Math.floor(from/PIECE),parts=[];
 for(let i=first;i<=Math.floor(to/PIECE);i++){const u=url+'?part='+i,p=await cache.match(u);if(!p)throw new Error('part of this video is missing');
  parts.push(p.headers.get('X-Enc')?await openBlob(key,u,p):await p.blob())}
 return new Blob(parts).slice(from-first*PIECE,to+1-first*PIECE)}
