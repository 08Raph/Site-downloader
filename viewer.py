"""Shows a saved site from your folder in the browser, with a Back arrow and an X button on top.

A tiny web server on 127.0.0.1 only (not reachable from other devices). Every address contains a
random token made when the app starts, so nothing opens unless the app (after you unlock it) gave you the link.
"""
import http.server, mimetypes, os, re, secrets, socketserver, threading
from urllib.parse import unquote, urlparse

for _ext, _type in (('.woff2', 'font/woff2'), ('.woff', 'font/woff'), ('.avif', 'image/avif'), ('.webp', 'image/webp'),
                    ('.svg', 'image/svg+xml'), ('.mp4', 'video/mp4'), ('.webm', 'video/webm')):
    mimetypes.add_type(_type, _ext)

BAR = (b'<div style="position:fixed;top:10px;left:10px;z-index:2147483647;display:flex;gap:8px;font:20px system-ui">'
       b'<button title="Back" aria-label="Back" onclick="if(history.length>1)history.back()" style="min-width:46px;min-height:42px;'
       b'border:0;border-radius:10px;background:#132a3aee;color:#fff;cursor:pointer">&#8592;</button>'
       b'<button title="Close website" aria-label="Close website" onclick="ossClose()" style="min-width:46px;min-height:42px;'
       b'border:0;border-radius:10px;background:#132a3aee;color:#fff;cursor:pointer">&#10005;</button></div>'
       b'<script>function ossClose(){fetch("%CLOSE%").finally(function(){window.close();setTimeout(function(){'
       b'document.body.textContent="You can close this tab. Offline Site Saver is open in its own window."},300)})}'
       b'document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("a[href]");'
       b'if(a&&a.origin!==location.origin){e.preventDefault();alert("That page was not saved for offline use.")}},true)</script>')


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Viewer:
    def __init__(self, on_close):
        self.token, self.roots, self.on_close = secrets.token_urlsafe(12), {}, on_close
        self.httpd = self.port = None

    def add(self, sid, folder):
        self.roots[sid] = folder
        self.start()

    def url(self, sid):
        return f'http://127.0.0.1:{self.port}/{self.token}/{sid}/START_HERE.html'

    def start(self):
        if self.httpd:
            return
        v = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, code, body=b'', ctype='text/plain', extra=()):
                self.send_response(code)
                self.send_header('Content-Type', ctype)
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Referrer-Policy', 'no-referrer')
                self.send_header('Cache-Control', 'no-store')
                for k, val in extra:
                    self.send_header(k, val)
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                parts = unquote(urlparse(self.path).path).strip('/').split('/', 2)
                if len(parts) < 2 or not secrets.compare_digest(parts[0], v.token) or parts[1] not in v.roots:
                    return self.reply(403, b'Locked')
                rest = parts[2] if len(parts) > 2 else 'START_HERE.html'
                if rest == '__close':
                    v.on_close()
                    return self.reply(204)
                root = os.path.realpath(v.roots[parts[1]])
                full = os.path.realpath(os.path.join(root, rest))
                if not full.startswith(root + os.sep) or not os.path.isfile(full):
                    return self.reply(404, b'Not saved')
                if rest == 'START_HERE.html':  # a real redirect, so Back never loops
                    m = re.search(r'url=([^"\'>\s]+)', open(full, encoding='utf-8', errors='replace').read())
                    if m:
                        return self.reply(302, extra=[('Location', f'/{v.token}/{parts[1]}/{m.group(1)}')])
                ctype = mimetypes.guess_type(full)[0] or 'application/octet-stream'
                csp = ('Content-Security-Policy', "default-src 'self' data: blob:; style-src 'self' 'unsafe-inline' data:; script-src 'unsafe-inline'")
                if full.lower().endswith(('.html', '.htm')):
                    data = open(full, 'rb').read()
                    bar = BAR.replace(b'%CLOSE%', f'/{v.token}/{parts[1]}/__close'.encode())
                    if re.search(rb'(?i)</body>', data):
                        data = re.sub(rb'(?i)</body>', lambda m: bar + m.group(0), data, count=1)
                    else:
                        data += bar
                    return self.reply(200, data, 'text/html; charset=utf-8', [csp])
                size = os.path.getsize(full)
                m = re.match(r'bytes=(\d*)-(\d*)', self.headers.get('Range') or '')
                a, b, code = 0, size - 1, 200
                if m and (m.group(1) or m.group(2)):
                    a = int(m.group(1)) if m.group(1) else max(0, size - int(m.group(2)))
                    b = min(int(m.group(2)), size - 1) if m.group(1) and m.group(2) else size - 1
                    code = 206
                with open(full, 'rb') as f:
                    f.seek(a)
                    data = f.read(b - a + 1)
                extra = [csp, ('Accept-Ranges', 'bytes')]
                if code == 206:
                    extra.append(('Content-Range', f'bytes {a}-{b}/{size}'))
                try:
                    self.reply(code, data, ctype, extra)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.httpd = _Server(('127.0.0.1', 0), Handler)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
