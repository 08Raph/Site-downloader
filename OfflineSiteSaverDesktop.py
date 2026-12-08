"""Offline Site Saver (Desktop): opens a real Chrome window so you can pass
"Verify you are human" checks yourself, then saves the site. See README.md."""
import json, os, queue, re, threading
import tkinter as tk
from tkinter import filedialog, ttk
from urllib.parse import urlparse, urldefrag
from saver_core import Saver

SETTINGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'settings.json')


class App:
    def __init__(self):
        self.root = r = tk.Tk()
        r.title('Offline Site Saver (Desktop)')
        r.geometry('720x640')
        self.q, self.stop, self.busy = queue.Queue(), False, False
        self.url, self.out = tk.StringVar(), tk.StringVar()
        self.gb, self.pages = tk.StringVar(value='5'), tk.StringVar(value='200')
        self.arch = tk.BooleanVar(value=True)
        self.load_settings()
        f = ttk.Frame(r, padding=12)
        f.pack(fill='both', expand=True)
        for text, var in (('Website (the real address, not a proxy)', self.url), ('Max GB', self.gb), ('Max pages', self.pages)):
            ttk.Label(f, text=text).pack(anchor='w', pady=(8, 0))
            ttk.Entry(f, textvariable=var).pack(fill='x')
        ttk.Label(f, text='Save into this folder (use an empty one)').pack(anchor='w', pady=(8, 0))
        row = ttk.Frame(f)
        row.pack(fill='x')
        ttk.Entry(row, textvariable=self.out).pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='Choose...', command=self.pick).pack(side='left', padx=(6, 0))
        ttk.Checkbutton(f, text='If a page is blocked, use the Internet Archive copy (older, no verification needed)',
                        variable=self.arch).pack(anchor='w', pady=(8, 0))
        row = ttk.Frame(f)
        row.pack(fill='x', pady=10)
        self.go = ttk.Button(row, text='Download', command=self.start)
        self.go.pack(side='left')
        self.halt = ttk.Button(row, text='Stop', command=self.on_stop, state='disabled')
        self.halt.pack(side='left', padx=6)
        self.state = ttk.Label(f, text='A browser window will open. If the site asks you to verify you are human, do it there.', wraplength=680)
        self.state.pack(anchor='w')
        self.logbox = tk.Text(f, height=16, wrap='word')
        self.logbox.pack(fill='both', expand=True, pady=(8, 0))
        r.after(100, self.poll)

    def load_settings(self):
        try:
            with open(SETTINGS, encoding='utf-8') as f:
                d = json.load(f)
            self.url.set(d.get('url', ''))
            self.out.set(d.get('out', ''))
            self.gb.set(d.get('gb', '5'))
            self.pages.set(d.get('pages', '200'))
            self.arch.set(bool(d.get('archive', True)))
        except Exception:
            pass

    def save_settings(self):
        try:
            with open(SETTINGS, 'w', encoding='utf-8') as f:
                json.dump({'url': self.url.get(), 'out': self.out.get(), 'gb': self.gb.get(),
                           'pages': self.pages.get(), 'archive': self.arch.get()}, f)
        except Exception:
            pass

    def pick(self):
        d = filedialog.askdirectory()
        if d:
            self.out.set(d)

    def on_stop(self):
        self.stop = True

    def poll(self):
        try:
            while True:
                kind, text = self.q.get_nowait()
                if kind == 'log':
                    self.logbox.insert('end', text + '\n')
                    self.logbox.see('end')
                elif kind == 'status':
                    self.state.config(text=text)
                else:
                    self.busy = False
                    self.go.config(state='normal')
                    self.halt.config(state='disabled')
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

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
        self.save_settings()
        arch = self.arch.get()
        self.busy, self.stop = True, False
        self.go.config(state='disabled')
        self.halt.config(state='normal')
        self.logbox.delete('1.0', 'end')

        def work():
            try:
                Saver(url, self.out.get(), limit, pages, lambda t: self.q.put(('log', t)),
                      lambda t: self.q.put(('status', t)), lambda: self.stop, archive=arch).run()
            except ImportError:
                self.q.put(('status', 'Playwright is not installed. Run run.bat first.'))
            except Exception as e:
                self.q.put(('status', f'Could not save: {e}'))
            self.q.put(('done', ''))
        threading.Thread(target=work, daemon=True).start()


if __name__ == '__main__':
    App().root.mainloop()
