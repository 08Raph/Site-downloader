// Your private relay for Offline Site Saver (Cloudflare Worker).
const KEY = 'CHANGE-ME'; // put your own long random password here (letters and numbers)
const related = (a, b) => a === b || a.endsWith('.' + b) || b.endsWith('.' + a);
export default {
  async fetch(req) {
    const cors = {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Headers': 'X-Cookie, X-UA',
      'Access-Control-Expose-Headers': 'X-Final-URL, Content-Length, CF-Mitigated'
    };
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: { ...cors, 'Access-Control-Max-Age': '86400' } });
    const q = new URL(req.url).searchParams;
    const fail = (msg, status) => new Response(msg, { status, headers: cors });
    if (req.method !== 'GET' || KEY === 'CHANGE-ME' || q.get('key') !== KEY) return fail('Not allowed', 403);
    let target;
    try { target = new URL(q.get('url')); } catch { return fail('Bad address', 400); }
    if (!/^https?:$/.test(target.protocol)) return fail('Bad address', 400);
    // Optional: a cookie and user agent from a browser where YOU passed the site's human check.
    // The cookie is only sent to the site you asked for, never to other hosts it redirects to.
    const cookie = req.headers.get('X-Cookie'), ua = req.headers.get('X-UA') || 'OfflineSiteSaver/1.3 (personal use)';
    try {
      let url = target, r;
      for (let i = 0; i < 6; i++) {
        const h = { 'User-Agent': ua };
        if (cookie && related(url.hostname, target.hostname)) h.Cookie = cookie;
        r = await fetch(url, { headers: h, redirect: 'manual' });
        const loc = r.headers.get('Location');
        if (r.status >= 300 && r.status < 400 && loc) {
          url = new URL(loc, url);
          if (!/^https?:$/.test(url.protocol)) return fail('Bad address', 400);
          continue;
        }
        break;
      }
      const headers = new Headers(cors);
      for (const h of ['Content-Type', 'Content-Length', 'CF-Mitigated']) if (r.headers.has(h)) headers.set(h, r.headers.get(h));
      headers.set('X-Final-URL', url.href);
      headers.set('Content-Security-Policy', 'sandbox');
      return new Response(r.body, { status: r.status, headers });
    } catch { return fail('Could not reach the site', 502); }
  }
};
