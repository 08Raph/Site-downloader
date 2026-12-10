// Your private relay for Offline Site Saver (Cloudflare Worker).
const KEY = 'CHANGE-ME'; // put your own long random password here (letters and numbers)
// Privacy: websites only ever see Cloudflare's address, never yours. This relay sends nothing about you:
// no IP, no referrer (except the site's own name for video files), no origin, no language, no cookies (unless you paste one), and a common browser user agent.
// For extra privacy, turn OFF logs for this worker (Settings > Observability) so no list of visited addresses is kept.
const UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15';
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
    // Cookies are only sent to the site you asked for, never to other hosts it redirects to.
    // Cookies the site sets during redirects are kept for the rest of that one request.
    const cookie = req.headers.get('X-Cookie'), ua = req.headers.get('X-UA') || UA;
    const jar = [];
    // Some video servers refuse requests that do not say which site they come from.
    const ref = q.get('ref');
    try {
      let url = target, r;
      for (let i = 0; i < 6; i++) {
        const mine = related(url.hostname, target.hostname);
        const h = { 'User-Agent': ua, 'Accept': '*/*', 'Accept-Language': 'en-US,en;q=0.9' };
        const parts = mine ? [...(cookie ? [cookie] : []), ...jar] : [];
        if (parts.length) h.Cookie = parts.join('; ');
        if (ref && /^https?:\/\/[^\s/]+\/$/.test(ref)) h.Referer = ref;
        r = await fetch(url, { headers: h, redirect: 'manual' });
        if (mine) for (const c of (r.headers.getSetCookie ? r.headers.getSetCookie() : [])) jar.push(c.split(';')[0]);
        const loc = r.headers.get('Location');
        if (r.status >= 300 && r.status < 400 && loc) {
          url = new URL(loc, url);
          if (!/^https?:$/.test(url.protocol)) return fail('Bad address', 400);
          continue;
        }
        break;
      }
      const headers = new Headers(cors);
      for (const h of ['Content-Type', 'CF-Mitigated']) if (r.headers.has(h)) headers.set(h, r.headers.get(h));
      // A compressed response's Content-Length does not match the unpacked body this relay sends on,
      // and forwarding it makes browsers cut the download short. Only pass it on for uncompressed bodies.
      if (!r.headers.has('Content-Encoding') && r.headers.has('Content-Length')) headers.set('Content-Length', r.headers.get('Content-Length'));
      headers.set('X-Final-URL', url.href);
      headers.set('Content-Security-Policy', 'sandbox');
      headers.set('Referrer-Policy', 'no-referrer');
      headers.set('Cache-Control', 'no-store');
      return new Response(r.body, { status: r.status, headers });
    } catch { return fail('Could not reach the site', 502); }
  }
};
