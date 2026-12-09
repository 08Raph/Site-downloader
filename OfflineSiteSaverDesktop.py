"""Website Downloader (Desktop): saves websites with a real Chrome window (you pass "verify you are human"
checks yourself), keeps a library of what you saved, locks it with a local password, and can keep
downloading in the background. See README.md."""
import hashlib, hmac, json, os, queue, re, secrets, shutil, sys, threading, time, webbrowser
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from urllib.parse import urldefrag, urlparse
from saver_core import Saver, site_of
from viewer import Viewer

APP = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
RES = getattr(sys, '_MEIPASS', APP)  # bundled files (logo, icon) when running as an exe
SETTINGS, LIBRARY, MARK = os.path.join(APP, 'settings.json'), os.path.join(APP, 'library.json'), '.oss-site'


def read_json(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path, value):
    try:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(value, f, indent=1)
    except Exception:
        pass


def hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac('sha256', pw.encode(), salt, 200000).hex()


def safe_delete(folder):
    """Only ever deletes folders this app made (they carry a marker file)."""
    if folder and os.path.isfile(os.path.join(folder, MARK)):
        shutil.rmtree(folder, ignore_errors=True)


class App:
    def __init__(self):
        self.root = r = tk.Tk()
        r.title('Website Downloader')
        r.geometry('780x700')
        r.minsize(660, 580)
        try:
            self.icon = tk.PhotoImage(file=os.path.join(RES, 'icons', 'icon-256.png'))
            r.iconphoto(True, self.icon)
            if os.name == 'nt':
                r.iconbitmap(os.path.join(RES, 'icons', 'app.ico'))
        except Exception:
            pass
        self.q, self.stop, self.busy, self.quit_after, self.tray = queue.Queue(), False, False, False, None
        self.cfg, self.lib = read_json(SETTINGS, {}), read_json(LIBRARY, [])
        self.locked = bool(self.cfg.get('pw'))
        self.viewer = Viewer(lambda: self.q.put(('front', '')))
        sv = lambda k, d: tk.StringVar(value=str(self.cfg.get(k, d)))
        bv = lambda k, d: tk.BooleanVar(value=bool(self.cfg.get(k, d)))
        self.url, self.out, self.gb, self.pages = sv('url', ''), sv('out', ''), sv('gb', '5'), sv('pages', '200')
        self.arch, self.clean, self.hide = bv('archive', True), bv('clean', True), bv('hidden', False)
        self.nb = nb = ttk.Notebook(r)
        nb.pack(fill='both', expand=True)
        self.t_dl, self.sv, self.t_set = (ttk.Frame(nb, padding=12) for _ in range(3))
        nb.add(self.t_dl, text='Download')
        nb.add(self.sv, text='Saved sites')
        nb.add(self.t_set, text='Settings')
        nb.bind('<<NotebookTabChanged>>', lambda e: self.render_saved() if nb.index(nb.select()) == 1 else None)
        self.build_download()
        self.build_settings()
        r.protocol('WM_DELETE_WINDOW', self.on_close)
        r.after(100, self.poll)

    # ---------- tabs ----------
    def build_download(self):
        f = self.t_dl
        try:
            self.logo = tk.PhotoImage(file=os.path.join(RES, 'icons', 'logo-header.png')).subsample(2)
            tk.Label(f, image=self.logo, bg='white').pack(pady=(0, 4))
        except Exception:
            pass
        for text, var in (('Website (the real address, not a proxy)', self.url), ('Max GB', self.gb), ('Max pages', self.pages)):
            ttk.Label(f, text=text).pack(anchor='w', pady=(8, 0))
            ttk.Entry(f, textvariable=var).pack(fill='x')
            if var is self.url:
                ttk.Button(f, text='Paste address', command=self.paste).pack(anchor='w', pady=(4, 0))
        ttk.Label(f, text='Save inside this folder (each website gets its own new subfolder)').pack(anchor='w', pady=(8, 0))
        row = ttk.Frame(f)
        row.pack(fill='x')
        ttk.Entry(row, textvariable=self.out).pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='Choose...', command=self.pick).pack(side='left', padx=(6, 0))
        for var, text in ((self.clean, 'Save only what the page needs: skip ads, trackers and scripts (recommended)'),
                          (self.arch, 'If a page is blocked, use the Internet Archive copy (older, no verification needed)'),
                          (self.hide, 'Background mode: hide the browser window (cannot pass "verify you are human" checks)')):
            ttk.Checkbutton(f, text=text, variable=var).pack(anchor='w', pady=(6, 0))
        row = ttk.Frame(f)
        row.pack(fill='x', pady=10)
        self.go = ttk.Button(row, text='Download', command=self.start)
        self.go.pack(side='left')
        self.halt = ttk.Button(row, text='Stop', command=lambda: setattr(self, 'stop', True), state='disabled')
        self.halt.pack(side='left', padx=6)
        self.state = ttk.Label(f, text='Tip: close this window while downloading to keep it running in the background.', wraplength=720)
        self.state.pack(anchor='w')
        self.logbox = tk.Text(f, height=14, wrap='word')
        self.logbox.pack(fill='both', expand=True, pady=(8, 0))

    def build_settings(self):
        f = self.t_set
        ttk.Label(f, text='Password', font=('Segoe UI', 12, 'bold')).pack(anchor='w')
        ttk.Label(f, wraplength=720, text='Locks the Saved sites tab and the viewer. If you forget it, press "Forgot password" on the lock screen: '
                  'that deletes every website this app downloaded and removes the password. It is a lock, not encryption: '
                  'the files in your folders are normal files.').pack(anchor='w', pady=(2, 8))
        self.pw_old, self.pw1, self.pw2 = (tk.StringVar() for _ in range(3))
        for text, var in (('Current password (only needed if a password is already set)', self.pw_old),
                          ('New password (at least 4 characters)', self.pw1), ('Repeat new password', self.pw2)):
            ttk.Label(f, text=text).pack(anchor='w', pady=(6, 0))
            ttk.Entry(f, textvariable=var, show='*').pack(fill='x')
        row = ttk.Frame(f)
        row.pack(fill='x', pady=10)
        ttk.Button(row, text='Save password', command=self.set_pw).pack(side='left')
        ttk.Button(row, text='Remove password', command=self.remove_pw).pack(side='left', padx=6)
        ttk.Separator(f).pack(fill='x', pady=10)
        ttk.Button(f, text='Delete all saved websites', command=self.wipe_ask).pack(anchor='w')
        self.pw_msg = ttk.Label(f, text='', wraplength=720)
        self.pw_msg.pack(anchor='w', pady=8)

    def render_saved(self):
        f = self.sv
        for w in f.winfo_children():
            w.destroy()
        if self.locked:
            ttk.Label(f, text='Your saved websites are locked.').pack(anchor='w')
            e = ttk.Entry(f, show='*')
            e.pack(fill='x', pady=6)
            e.focus_set()
            msg = ttk.Label(f, text='')

            def unlock(*_):
                if self.check(e.get()):
                    self.locked = False
                    self.render_saved()
                else:
                    msg.config(text='Wrong password.')
                    e.delete(0, 'end')
            e.bind('<Return>', unlock)
            ttk.Button(f, text='Unlock', command=unlock).pack(side='left')
            ttk.Button(f, text='Forgot password', command=self.forgot).pack(side='left', padx=6)
            msg.pack(side='left', padx=6)
            return
        self.lb = tk.Listbox(f, activestyle='dotbox')
        self.lb.pack(fill='both', expand=True)
        self.lb.bind('<Double-1>', lambda e: self.open_site())
        for rec in self.lib:
            self.lb.insert('end', f"{rec['url']}   ({rec['date']}, {rec['mb']} MB)")
        if not self.lib:
            self.lb.insert('end', 'Nothing saved yet.')
        row = ttk.Frame(f)
        row.pack(fill='x', pady=8)
        ttk.Button(row, text='Open', command=self.open_site).pack(side='left')
        ttk.Button(row, text='Show folder', command=self.show_folder).pack(side='left', padx=6)
        ttk.Button(row, text='Delete', command=self.delete_site).pack(side='left')
        if self.cfg.get('pw'):
            ttk.Button(row, text='Lock now', command=self.lock_now).pack(side='right')

    # ---------- password ----------
    def check(self, pw):
        d = self.cfg.get('pw')
        return bool(d) and hmac.compare_digest(hash_pw(pw, bytes.fromhex(d['salt'])), d['hash'])

    def save_cfg(self):
        self.cfg.update(url=self.url.get(), out=self.out.get(), gb=self.gb.get(), pages=self.pages.get(),
                        archive=self.arch.get(), clean=self.clean.get(), hidden=self.hide.get())
        write_json(SETTINGS, self.cfg)

    def set_pw(self):
        if self.cfg.get('pw') and not self.check(self.pw_old.get()):
            return self.pw_msg.config(text='The current password is wrong.')
        a = self.pw1.get()
        if len(a) < 4 or a != self.pw2.get():
            return self.pw_msg.config(text='Use at least 4 characters and type it the same twice.')
        salt = secrets.token_bytes(16)
        self.cfg['pw'] = {'salt': salt.hex(), 'hash': hash_pw(a, salt)}
        self.save_cfg()
        for v in (self.pw_old, self.pw1, self.pw2):
            v.set('')
        self.pw_msg.config(text='Password saved. Saved sites are locked now.')
        self.locked = True

    def remove_pw(self):
        if not self.cfg.get('pw'):
            return self.pw_msg.config(text='No password is set.')
        if not self.check(self.pw_old.get()):
            return self.pw_msg.config(text='The current password is wrong.')
        self.cfg.pop('pw', None)
        self.save_cfg()
        self.pw_old.set('')
        self.locked = False
        self.pw_msg.config(text='Password removed.')

    def lock_now(self):
        self.locked = True
        self.render_saved()

    def wipe(self):
        for rec in self.lib:
            safe_delete(rec.get('folder'))
        self.lib = []
        write_json(LIBRARY, self.lib)

    def forgot(self):
        if self.busy:
            return messagebox.showinfo('Download running', 'Press Stop first.')
        if not messagebox.askyesno('Forgot password', 'This permanently deletes ALL websites downloaded with this app '
                                   'and removes the password.\n\nContinue?', icon='warning'):
            return
        self.wipe()
        self.cfg.pop('pw', None)
        self.save_cfg()
        self.locked = False
        self.render_saved()

    def wipe_ask(self):
        if self.busy:
            return self.pw_msg.config(text='Press Stop first.')
        if self.cfg.get('pw') and not self.check(self.pw_old.get()):
            return self.pw_msg.config(text='Type your current password in the first box above.')
        if messagebox.askyesno('Delete everything', 'Delete ALL websites downloaded with this app? This cannot be undone.', icon='warning'):
            self.wipe()
            self.pw_msg.config(text='Deleted.')

    # ---------- library ----------
    def chosen(self):
        sel = self.lb.curselection() if self.lib else ()
        return self.lib[sel[0]] if sel else None

    def open_site(self):
        rec = self.chosen()
        if not rec:
            return
        if not os.path.isfile(os.path.join(rec['folder'], 'START_HERE.html')):
            return messagebox.showinfo('Missing', 'This folder is gone or was moved.')
        self.viewer.add(rec['id'], rec['folder'])
        webbrowser.open(self.viewer.url(rec['id']))

    def show_folder(self):
        rec = self.chosen()
        if rec and os.path.isdir(rec['folder']):
            try:
                os.startfile(rec['folder'])  # Windows
            except AttributeError:
                webbrowser.open('file://' + rec['folder'])

    def delete_site(self):
        rec = self.chosen()
        if rec and messagebox.askyesno('Delete', 'Delete this saved website and its files?\n\n' + rec['url']):
            safe_delete(rec['folder'])
            self.lib.remove(rec)
            write_json(LIBRARY, self.lib)
            self.render_saved()

    # ---------- downloading ----------
    def paste(self):
        try:
            self.url.set(self.root.clipboard_get().strip())
        except tk.TclError:
            pass

    def pick(self):
        d = filedialog.askdirectory()
        if d:
            self.out.set(d)

    def start(self):
        if self.busy:
            return
        url = self.url.get().strip()
        if url and not re.match(r'https?://', url, re.I):
            url = 'https://' + url
        try:
            url = urldefrag(url)[0]
            limit, pages = float(self.gb.get()) * 1e9, int(self.pages.get())
            if not urlparse(url).hostname or not self.out.get() or limit <= 0 or pages < 1:
                raise ValueError
        except ValueError:
            self.state.config(text='Enter a website, a GB number, a page count, and choose a folder.')
            return
        folder = os.path.join(self.out.get(), f'{site_of(url) or "site"}-{time.strftime("%Y%m%d-%H%M%S")}')
        try:
            os.makedirs(folder)
            open(os.path.join(folder, MARK), 'w').close()
        except OSError as e:
            self.state.config(text=f'Cannot use that folder: {e}')
            return
        self.save_cfg()
        hide, arch, clean = self.hide.get(), self.arch.get(), self.clean.get()
        self.busy, self.stop = True, False
        self.go.config(state='disabled')
        self.halt.config(state='normal')
        self.logbox.delete('1.0', 'end')

        def work():
            size = 0
            try:
                s = Saver(url, folder, limit, pages, lambda t: self.q.put(('log', t)), lambda t: self.q.put(('status', t)),
                          lambda: self.stop, headless=hide, archive=arch, clean=clean)
                s.run()
                size = s.total
            except ImportError:
                self.q.put(('status', 'Playwright is not installed. Run run.bat first.'))
            except Exception as e:
                self.q.put(('status', f'Could not save: {e}'))
            self.q.put(('done', (folder, url, size)))
        threading.Thread(target=work, daemon=True).start()

    def finished(self, folder, url, size):
        self.busy = False
        self.go.config(state='normal')
        self.halt.config(state='disabled')
        if os.path.isfile(os.path.join(folder, 'START_HERE.html')):
            self.lib.append({'id': secrets.token_hex(4), 'url': url, 'folder': folder,
                             'date': time.strftime('%Y-%m-%d'), 'mb': round(size / 1e6, 1)})
            write_json(LIBRARY, self.lib)
            if self.tray:
                self.tray.notify('Finished: ' + url, 'Website Downloader')
        else:
            safe_delete(folder)
            if self.tray:
                self.tray.notify('Nothing could be saved from ' + url, 'Website Downloader')
        if self.quit_after:
            self.hide_tray()
            self.root.destroy()

    # ---------- background / tray ----------
    def on_close(self):
        if self.busy:
            a = messagebox.askyesnocancel('Download running', 'Keep downloading in the background?\n\n'
                                          'Yes = hide this window and keep going\nNo = stop the download and quit\nCancel = go back')
            if a is None:
                return
            if a:
                return self.to_tray()
            self.stop = self.quit_after = True
            self.state.config(text='Stopping...')
            return
        self.root.destroy()

    def to_tray(self):
        try:
            import pystray
            from PIL import Image, ImageDraw
        except ImportError:
            self.root.iconify()  # no tray library: minimise instead, the download keeps going
            return
        img = Image.new('RGB', (64, 64), (11, 110, 105))
        ImageDraw.Draw(img).rectangle((20, 14, 44, 50), fill='white')
        menu = pystray.Menu(pystray.MenuItem('Open', lambda *a: self.q.put(('front', '')), default=True),
                            pystray.MenuItem('Stop and quit', lambda *a: self.q.put(('quit', ''))))
        self.tray = pystray.Icon('OfflineSiteSaver', img, 'Website Downloader (downloading)', menu)
        self.root.withdraw()
        self.tray.run_detached()

    def hide_tray(self):
        if self.tray:
            self.tray.stop()
            self.tray = None

    def poll(self):
        try:
            while True:
                kind, data = self.q.get_nowait()
                if kind == 'log':
                    self.logbox.insert('end', data + '\n')
                    self.logbox.see('end')
                elif kind == 'status':
                    self.state.config(text=data)
                elif kind == 'front':
                    self.hide_tray()
                    self.root.deiconify()
                    self.root.lift()
                    self.root.focus_force()
                elif kind == 'quit':
                    self.stop = self.quit_after = True
                    if not self.busy:
                        self.hide_tray()
                        self.root.destroy()
                        return
                elif kind == 'done':
                    self.finished(*data)
                    if self.quit_after:
                        return
        except queue.Empty:
            pass
        self.root.after(100, self.poll)


if __name__ == '__main__':
    App().root.mainloop()
