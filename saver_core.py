"""Offline Site Saver core (used by the desktop app and the GitHub Action)

Saves a website to a folder using a REAL Chrome/Chromium window.
- JavaScript pages are saved as they look after they finish loading.
- If a site shows "Verify you are human", you pass the check yourself in the
  browser window and the app carries on automatically.
- It follows robots.txt and only saves pages from the site you enter.
It does not solve CAPTCHAs, hide that it is automated, or use proxies.
"""
import hashlib, html, os, queue, random, re, sys, threading, time
from urllib.parse import urljoin, urlparse, urldefrag, quote
from urllib.robotparser import RobotFileParser

APP_DIR = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
PROFILE = os.path.join(APP_DIR, 'browser-profile')


def jitter_sleep(avg=1.0):
    """Wait a random time around avg seconds (40% to 160%), with an occasional longer pause,
    so requests never go out at a steady rate."""
    t = avg * random.uniform(0.4, 1.6)
    r = random.random()
    if r < 0.06:
        t += avg * random.uniform(2, 6) + 0.8
    elif r < 0.08:
        t += random.uniform(2.5, 8.5)
    time.sleep(t)  # keeps your passed checks between runs

EXT = {'text/html': 'html', 'text/css': 'css', 'text/javascript': 'js', 'application/javascript': 'js',
       'image/jpeg': 'jpg', 'image/png': 'png', 'image/gif': 'gif', 'image/webp': 'webp', 'image/avif': 'avif',
       'image/svg+xml': 'svg', 'image/x-icon': 'ico', 'image/vnd.microsoft.icon': 'ico', 'video/mp4': 'mp4',
       'video/webm': 'webm', 'audio/mpeg': 'mp3', 'font/woff2': 'woff2', 'font/woff': 'woff', 'font/ttf': 'ttf',
       'font/otf': 'otf', 'application/pdf': 'pdf', 'application/zip': 'zip', 'application/json': 'json'}
DOWNLOAD_RE = re.compile(r'\.(pdf|zip|mp4|webm|mov|m4v|mp3|wav|ogg|jpe?g|png|gif|webp|avif|svg)$', re.I)
CHALLENGE_TITLE = re.compile(r'just a moment|attention required|verify you are human|security check|checking your browser|are you a robot', re.I)
# Strong markers only exist on a real check page. NOTE: normal Cloudflare pages also contain
# "/cdn-cgi/challenge-platform/" (a tracking snippet), so that text must NOT count as a check.
CHALLENGE_STRONG = re.compile(r'_cf_chl_opt|cf-challenge-running|id=["\']challenge-form|orchestrate/(?:chl_page|jsch)|challenges\.cloudflare\.com/cdn-cgi/challenge-platform/h/', re.I)
CHALLENGE_BODY = re.compile(r'cf-chl|cf-turnstile|verify you are human|checking your browser|px-captcha|g-recaptcha|h-captcha|are you a robot', re.I)
ATTR_RE = re.compile(r'''(\s(?:href|src|poster)=)(["'])(.*?)\2''', re.S | re.I)
SRCSET_RE = re.compile(r'''(\ssrcset=)(["'])(.*?)\2''', re.S | re.I)
CSS_RE = re.compile(r'''url\(\s*(['"]?)([^'")]+)\1\s*\)|@import\s+(['"])([^'"]+)\3''', re.I)
WAYBACK = 'https://archive.org/wayback/available?url='
TAG_LINK = re.compile(r'<link\b[^>]*>', re.I)
SKIP = ('#', 'data:', 'mailto:', 'tel:', 'javascript:', 'blob:')
# Ads and trackers: never requested, never saved ("clean" mode). Scripts are also not saved:
# the saved copy is a finished snapshot, so they would only be dead weight.
AD_RE = re.compile(
    r'^https?://(?:[^/]*\.)?(?:doubleclick\.net|googlesyndication\.com|googletagmanager\.com|googletagservices\.com|'
    r'googleadservices\.com|google-analytics\.com|adservice\.google\.[a-z.]+|facebook\.net|hotjar\.com|taboola\.com|'
    r'outbrain\.com|scorecardresearch\.com|quantserve\.com|quantcast\.com|criteo\.(?:com|net)|adnxs\.com|'
    r'amazon-adsystem\.com|pubmatic\.com|rubiconproject\.com|openx\.net|moatads\.com|mixpanel\.com|segment\.(?:io|com)|'
    r'clarity\.ms|newrelic\.com|nr-data\.net|sentry\.io|optimizely\.com|adsrvr\.org|casalemedia\.com|smartadserver\.com|'
    r'bidswitch\.net|teads\.tv|revcontent\.com|mgid\.com|2mdn\.net|serving-sys\.com|adform\.net|addthis\.com|'
    r'sharethis\.com|onesignal\.com|crazyegg\.com|fullstory\.com|mouseflow\.com|chartbeat\.com|parsely\.com|'
    r'onetrust\.com|cookielaw\.org|cookiebot\.com|trustarc\.com)(?:[:/?#]|$)|/(?:ads|adserver|adframe|analytics|tracking|beacon)[/.?]',
    re.I)
KEEP_TYPES = ('stylesheet', 'image', 'font', 'media')


def is_ad(url):
    return bool(AD_RE.search(url))

EXTRACT_JS = r"""(clean) => {
 const SKIP=/^(#|data:|mailto:|tel:|javascript:|blob:)/i;
 const abs=v=>{v=(v||'').trim();if(!v||SKIP.test(v))return v;try{return new URL(v,document.baseURI).href}catch{return v}};
 for(const e of document.querySelectorAll('img,source,video,audio,iframe'))
  for(const [to,froms] of [['src',['data-src','data-lazy-src','data-original']],['srcset',['data-srcset','data-lazy-srcset']],['poster',['data-poster']]])
   for(const f of froms) if(e.hasAttribute(f)){e.setAttribute(to,e.getAttribute(f));e.removeAttribute(f)}
 for(const e of document.querySelectorAll('[href],[src],[poster]'))
  for(const a of ['href','src','poster']) if(e.hasAttribute(a)) e.setAttribute(a,abs(e.getAttribute(a)));
 for(const e of document.querySelectorAll('[srcset]'))
  e.setAttribute('srcset',e.getAttribute('srcset').split(/,\s+/).map(i=>{const p=i.trim().split(/\s+/);p[0]=abs(p[0]);return p.join(' ')}).join(', '));
 const links=[...document.querySelectorAll('a[href],area[href]')].map(a=>a.getAttribute('href')).filter(h=>h&&!SKIP.test(h.trim()));
 const media=[...document.querySelectorAll('video[src],audio[src],video source[src],audio source[src]')].map(e=>e.getAttribute('src'));
 document.querySelectorAll('script,base,meta[http-equiv]').forEach(e=>e.remove());
 if(clean)document.querySelectorAll('noscript,iframe,ins.adsbygoogle,[data-ad-slot],[data-ad-client],[id^=div-gpt-ad],[id^=google_ads],[class~=advert],[class~=advertisement],[class~=ad-slot],[class~=ad-container],img[width="1"][height="1"],link[rel=preconnect],link[rel=dns-prefetch],link[rel=prefetch],link[rel~=modulepreload],link[rel=preload][as=script]').forEach(e=>e.remove());
 document.querySelectorAll('[integrity],[crossorigin]').forEach(e=>{e.removeAttribute('integrity');e.removeAttribute('crossorigin')});
 document.querySelectorAll('video,audio').forEach(e=>e.setAttribute('controls',''));
 const m=document.createElement('meta');m.setAttribute('charset','utf-8');document.head.prepend(m);
 return {html:'<!doctype html>\n'+document.documentElement.outerHTML,links,media};
}"""
SCROLL_JS = """async()=>{const h=()=>document.documentElement.scrollHeight;let y=0;
 while(y<h()&&y<30000){window.scrollTo(0,y);await new Promise(r=>setTimeout(r,150));y+=600}window.scrollTo(0,0)}"""


def site_of(url):
    host = (urlparse(url).hostname or '').lower()
    return host[4:] if host.startswith('www.') else host


class Saver:
    def __init__(self, start, out, limit_bytes, max_pages, log, status, cancelled, headless=False, profile=PROFILE, archive=True, clean=True):
        self.headless, self.profile, self.archive, self.clean = headless, profile, archive, clean
        self.start, self.out, self.limit, self.max_pages = start, out, limit_bytes, max_pages
        self.log, self.status, self.cancelled = log, status, cancelled
        self.files = os.path.join(out, 'files')
        self.site = site_of(start)
        self.saved, self.pages, self.css, self.robots = {}, [], [], {}
        self.total = self.count = self.pages_n = 0
        self.full = False

    # ---------- storage ----------
    def name_for(self, url, ctype='', default=''):
        h = hashlib.sha1(url.encode()).hexdigest()[:16]
        ext = EXT.get(ctype.split(';')[0].strip().lower()) or default
        if not ext:
            m = re.search(r'\.([A-Za-z0-9]{1,5})$', urlparse(url).path)
            ext = m.group(1).lower() if m else 'bin'
        return f'{h}.{ext}'

    def store(self, url, body, ctype='', default=''):
        if self.total + len(body) > self.limit:
            self.full = True
            return None
        name = self.name_for(url, ctype, default)
        with open(os.path.join(self.files, name), 'wb') as f:
            f.write(body)
        self.saved[url] = name
        self.total += len(body)
        self.count += 1
        if name.endswith('.css'):
            self.css.append((name, url))
        self.status(f'{self.total / 1e9:.3f} GB, {self.count} files, {self.pages_n} pages')
        return name

    # ---------- rules ----------
    def allowed(self, ctx, url):
        origin = '{0.scheme}://{0.netloc}'.format(urlparse(url))
        if origin not in self.robots:
            rp = None
            try:
                r = ctx.request.get(origin + '/robots.txt', timeout=15000)
                if r.ok:
                    rp = RobotFileParser()
                    rp.parse(r.text().splitlines())
            except Exception:
                pass
            self.robots[origin] = rp
        rp = self.robots[origin]
        return rp is None or rp.can_fetch('*', url)

    def is_challenge(self, page, resp):
        try:
            if CHALLENGE_TITLE.search(page.title() or ''):
                return True
        except Exception:
            pass
        try:
            body = page.content()
        except Exception:
            return False
        if resp is not None and resp.headers.get('cf-mitigated') == 'challenge':
            return True
        if resp is not None and resp.status in (403, 429, 503):
            return bool(CHALLENGE_STRONG.search(body[:60000]) or CHALLENGE_BODY.search(body[:60000]))
        # A normal page (status 200) only counts as a check page when it is small AND has a strong marker.
        return len(body) < 60000 and bool(CHALLENGE_STRONG.search(body))

    def wait_human(self, page, seconds=300):
        if self.headless:
            self.log('This page needs a human to pass a check, which cannot happen in a background run. Use the desktop version for this site.')
            return False
        self.log('This site wants you to prove you are human. Do the check in the browser window; '
                 'the app continues by itself when it is done (waits up to 5 minutes). '
                 'Your passed check is remembered for next time.')
        end = time.time() + seconds
        while time.time() < end and not self.cancelled():
            time.sleep(2)
            if not self.is_challenge(page, None):
                time.sleep(2)
                return True
        return False

    # ---------- crawling ----------
    def take(self, got):
        for r in list(got):
            try:
                if r.request.resource_type == 'document' or r.status != 200 or (
                        self.clean and (r.request.resource_type not in KEEP_TYPES or is_ad(r.url))):
                    continue
                u = urldefrag(r.url)[0]
                if u in self.saved or not u.startswith('http'):
                    continue
                self.store(u, r.body(), r.headers.get('content-type', ''))
            except Exception:
                pass
        got.clear()

    def fetch_file(self, ctx, url):
        try:
            r = ctx.request.get(url, timeout=60000)
            if not r.ok:
                self.log(f'Failed ({r.status}): {url}')
                return
            if self.store(url, r.body(), r.headers.get('content-type', '')):
                self.log('Saved file: ' + url)
        except Exception as e:
            self.log(f'Failed: {url} ({type(e).__name__})')

    def save_page(self, ctx, page, got, url, depth):
        got.clear()
        resp = page.goto(url, wait_until='domcontentloaded', timeout=45000)
        if self.is_challenge(page, resp):
            if not self.wait_human(page):
                self.log('Human verification not completed: ' + url)
                return self.try_archive(ctx, url)
            got.clear()
            resp = page.goto(url, wait_until='domcontentloaded', timeout=45000)
            if self.is_challenge(page, resp):
                self.log('Still blocked after verification: ' + url)
                return self.try_archive(ctx, url)
        try:
            page.wait_for_load_state('networkidle', timeout=10000)
        except Exception:
            pass
        final = urldefrag(page.url)[0]
        if site_of(final) != self.site:
            self.log('Skipped (left the site): ' + url)
            return None
        if resp is not None and resp.status >= 400:
            self.log(f'Failed ({resp.status}): {url}')
            return self.try_archive(ctx, url) if resp.status in (401, 403, 451, 503) else None
        try:
            page.evaluate(SCROLL_JS)
            page.wait_for_load_state('networkidle', timeout=5000)
        except Exception:
            pass
        data = page.evaluate(EXTRACT_JS, self.clean)
        self.take(got)
        for m in data['media']:
            m = urldefrag(m)[0]
            if m.startswith('http') and m not in self.saved and not self.full:
                self.fetch_file(ctx, m)
        text = data['html'].encode('utf-8')
        if self.total + len(text) > self.limit:
            self.full = True
            return None
        name = self.name_for(final, 'text/html', 'html')
        with open(os.path.join(self.files, name), 'wb') as f:
            f.write(text)
        self.total += len(text)
        self.count += 1
        self.saved[url] = self.saved[final] = name
        self.pages.append((name, final))
        self.log(f'Saved ({depth} clicks away): {url}')
        return data['links']

    # ---------- Internet Archive fallback ----------
    def archive_get(self, ctx, url):
        """Closest Internet Archive copy of url (original bytes), or None."""
        try:
            r = ctx.request.get(WAYBACK + quote(url, safe=''), timeout=20000)
            if not r.ok:
                return None
            snap = (r.json().get('archived_snapshots') or {}).get('closest') or {}
            if not snap.get('available'):
                return None
            raw = re.sub(r'^http:', 'https:', snap['url'])
            raw = re.sub(r'/web/(\d+)/', r'/web/\1id_/', raw, count=1)
            jitter_sleep(1.0)
            a = ctx.request.get(raw, timeout=60000)
            return a if a.ok else None
        except Exception:
            return None

    def fetch_asset(self, ctx, url, deep=True):
        url = urldefrag(url)[0]
        if not url.startswith('http') or url in self.saved or self.full or (self.clean and is_ad(url)):
            return
        r = None
        try:
            r = ctx.request.get(url, timeout=30000)
            if not r.ok:
                r = None
        except Exception:
            r = None
        if r is None and self.archive:
            r = self.archive_get(ctx, url)
        if r is None:
            return
        ctype = r.headers.get('content-type', '')
        body = r.body()
        if self.store(url, body, ctype) and deep and 'css' in ctype.lower():
            for m in CSS_RE.finditer(body.decode('utf-8', 'replace')):
                self.fetch_asset(ctx, urljoin(url, m.group(2) or m.group(4)), deep=False)

    def archive_page(self, ctx, url):
        a = self.archive_get(ctx, url)
        ctype = a.headers.get('content-type', '') if a is not None else ''
        if a is None or 'html' not in ctype.lower():
            return None
        cm = re.search(r'charset=["\']?([\w-]+)', ctype, re.I)
        try:
            text = a.body().decode(cm.group(1) if cm else 'utf-8', 'replace')
        except LookupError:
            text = a.body().decode('utf-8', 'replace')
        text = re.sub(r'<script\b.*?</script\s*>', '', text, flags=re.S | re.I)
        text = re.sub(r'\s(?:integrity|crossorigin)=(["\']).*?\1', '', text, flags=re.S | re.I)
        text = re.sub(r'<meta[^>]*charset[^>]*>', '', text, flags=re.I)
        if re.search(r'<head[^>]*>', text, re.I):
            text = re.sub(r'(<head[^>]*>)', r'\1<meta charset="utf-8">', text, count=1, flags=re.I)
        else:
            text = '<meta charset="utf-8">' + text
        ok = lambda v: bool(v.strip()) and not v.strip().lower().startswith(SKIP)
        links = [urljoin(url, html.unescape(m.group(2)).strip()) for m in
                 re.finditer(r'<(?:a|area)\b[^>]*?\shref=(["\'])(.*?)\1', text, re.S | re.I) if ok(m.group(2))]
        assets = [m.group(2) for m in re.finditer(r'<(?:img|source|video|audio)\b[^>]*?\s(?:src|poster)=(["\'])(.*?)\1', text, re.S | re.I)]
        for m in re.finditer(r'<(?:img|source)\b[^>]*?\ssrcset=(["\'])(.*?)\1', text, re.S | re.I):
            assets += [i.split()[0] for i in re.split(r',\s+', m.group(2).strip()) if i.split()]
        for m in TAG_LINK.finditer(text):
            if re.search(r'rel=["\']?[^"\'>]*(stylesheet|icon)', m.group(0), re.I):
                h = re.search(r'\shref=(["\'])(.*?)\1', m.group(0), re.S)
                if h:
                    assets.append(h.group(2))
        for raw in assets:
            raw = html.unescape(raw)
            if ok(raw):
                self.fetch_asset(ctx, urljoin(url, raw.strip()))
        data = text.encode('utf-8')
        if self.total + len(data) > self.limit:
            self.full = True
            return None
        name = self.name_for(url, 'text/html', 'html')
        with open(os.path.join(self.files, name), 'wb') as f:
            f.write(data)
        self.total += len(data)
        self.count += 1
        self.saved[url] = name
        self.pages.append((name, url))
        return links

    def try_archive(self, ctx, url):
        if not self.archive:
            return None
        links = self.archive_page(ctx, url)
        if links is not None:
            self.log('Saved from the Internet Archive (older copy): ' + url)
        else:
            self.log('No Internet Archive copy found: ' + url)
        return links

    def crawl(self, ctx, page, got):
        todo, seen = [(self.start, 0, 'page')], {self.start}
        while todo and not self.cancelled() and not self.full and self.pages_n < self.max_pages:
            todo.sort(key=lambda t: (t[1], t[2] == 'page'))
            url, depth, kind = todo.pop(0)
            if not self.allowed(ctx, url):
                self.log('Blocked by robots.txt: ' + url)
                continue
            if kind == 'file':
                self.fetch_file(ctx, url)
                continue
            try:
                links = self.save_page(ctx, page, got, url, depth)
            except Exception as e:
                self.log(f'Failed: {url} ({type(e).__name__})')
                continue
            if links is None:
                continue
            self.pages_n += 1
            for l in links:
                u = urldefrag(l)[0]
                p = urlparse(u)
                if p.scheme not in ('http', 'https') or u in seen or site_of(u) != self.site or (self.clean and is_ad(u)):
                    continue
                seen.add(u)
                todo.append((u, depth, 'file') if DOWNLOAD_RE.search(p.path) else (u, depth + 1, 'page'))
            jitter_sleep(1.0)  # be gentle with the site: random gaps, never a steady rate
        if self.full:
            self.log('Stopped: size limit reached.')

    # ---------- link fixing ----------
    def local(self, raw, base):
        raw = html.unescape(raw).strip()
        if not raw or raw.startswith(SKIP):
            return None
        u, frag = urldefrag(urljoin(base, raw))
        name = self.saved.get(u)
        return name + ('#' + frag if frag else '') if name else None

    def fix_css(self, text, base):
        def sub(m):
            a, b = m.group(2), m.group(4)
            n = self.local(a or b, base)
            if not n:
                return m.group(0)
            return f'url({n})' if a else f'@import url({n})'
        return CSS_RE.sub(sub, text)

    def fix_html(self, text, base):
        text = ATTR_RE.sub(lambda m: m.group(1) + m.group(2) + (self.local(m.group(3), base) or m.group(3)) + m.group(2), text)

        def srcset(m):
            parts = []
            for item in re.split(r',\s+', html.unescape(m.group(3)).strip()):
                bits = item.split()
                if bits:
                    bits[0] = self.local(bits[0], base) or bits[0]
                    parts.append(' '.join(bits))
            return m.group(1) + m.group(2) + html.escape(', '.join(parts), quote=False) + m.group(2)
        text = SRCSET_RE.sub(srcset, text)
        return self.fix_css(text, base)

    def finish(self):
        self.status('Fixing links...')
        for name, base in self.pages:
            path = os.path.join(self.files, name)
            with open(path, encoding='utf-8', errors='replace') as f:
                t = f.read()
            with open(path, 'w', encoding='utf-8') as f:
                f.write(self.fix_html(t, base))
        for name, base in self.css:
            path = os.path.join(self.files, name)
            with open(path, 'rb') as f:
                t = f.read().decode('utf-8', 'replace')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(self.fix_css(t, base))
        first = self.saved.get(self.start)
        if first:
            with open(os.path.join(self.out, 'START_HERE.html'), 'w', encoding='utf-8') as f:
                f.write(f'<meta http-equiv="refresh" content="0;url=files/{first}">')
            self.status(f'Done: {self.count} files, {self.total / 1e9:.3f} GB. Open START_HERE.html in your folder.')
        else:
            self.status('Nothing saved. See the messages below.')

    def run(self):
        from playwright.sync_api import sync_playwright
        os.makedirs(self.files, exist_ok=True)
        with sync_playwright() as p:
            if self.headless:
                ctx = p.chromium.launch_persistent_context(self.profile, headless=True)
            else:
                try:
                    ctx = p.chromium.launch_persistent_context(self.profile, channel='chrome', headless=False, no_viewport=True)
                except Exception:
                    ctx = p.chromium.launch_persistent_context(self.profile, headless=False, no_viewport=True)
            try:
                if self.clean:  # ads and trackers are never even requested
                    ctx.route('**/*', lambda route: route.abort() if is_ad(route.request.url) else route.continue_())
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                got = []
                page.on('response', lambda r: got.append(r))
                self.crawl(ctx, page, got)
            finally:
                ctx.close()
        self.finish()
