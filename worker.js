// Your private relay for Offline Site Saver (Cloudflare Worker).
const KEY = 'CHANGE-ME'; // put your own long random password here (letters and numbers)
export default {
  async fetch(req) {
    const cors = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Expose-Headers': 'X-Final-URL, Content-Length' };
    const q = new URL(req.url).searchParams;
    const fail = (msg, status) => new Response(msg, { status, headers: cors });
    if (req.method !== 'GET' || KEY === 'CHANGE-ME' || q.get('key') !== KEY) return fail('Not allowed', 403);
    let target;
    try { target = new URL(q.get('url')); } catch { return fail('Bad address', 400); }
    if (!/^https?:$/.test(target.protocol)) return fail('Bad address', 400);
    try {
      const r = await fetch(target, { headers: { 'User-Agent': `OfflineSiteSaver/1.2 (personal use; ${req.headers.get('Origin') || 'no origin'})` } });
      const headers = new Headers(cors);
      for (const h of ['Content-Type', 'Content-Length']) if (r.headers.has(h)) headers.set(h, r.headers.get(h));
      headers.set('X-Final-URL', r.url);
      headers.set('Content-Security-Policy', 'sandbox');
      return new Response(r.body, { status: r.status, headers });
    } catch { return fail('Could not reach the site', 502); }
  }
};
