"""Command-line / GitHub Action runner. Runs headless, so it cannot pass human checks."""
import argparse, sys, tempfile
from urllib.parse import urldefrag, urlparse
from saver_core import Saver


def main():
    ap = argparse.ArgumentParser(description='Save a website to a folder (headless browser).')
    ap.add_argument('url')
    ap.add_argument('--out', default='site')
    ap.add_argument('--gb', type=float, default=1)
    ap.add_argument('--pages', type=int, default=100)
    ap.add_argument('--no-archive', action='store_true', help='do not fall back to Internet Archive copies')
    a = ap.parse_args()
    url = a.url.strip()
    if url and '://' not in url:
        url = 'https://' + url
    url = urldefrag(url)[0]
    if not urlparse(url).hostname:
        sys.exit('Enter a real website address.')
    gb, pages = max(0.001, min(a.gb, 2)), max(1, min(a.pages, 1000))
    last = []
    s = Saver(url, a.out, gb * 1e9, pages, print, last.append, lambda: False,
              headless=True, profile=tempfile.mkdtemp(), archive=not a.no_archive)
    s.run()
    print(last[-1] if last else 'Finished.')


if __name__ == '__main__':
    main()
