# Offline Site Saver

One repo, three ways to use it.

## 1. Run it from GitHub (works from iPad)
1. Repo > Actions > "Save a website" > Run workflow.
2. Enter the site's real address (not a proxy), a size and a page limit.
3. When it finishes, open the run and download the "saved-site" file. It is kept for 7 days. Unzip it and open site/START_HERE.html.
If a page is blocked, it falls back to the Internet Archive's copy when one exists (older, but needs no verification; untick the option to turn this off). It uses a headless browser on GitHub's servers, so JavaScript pages are saved as they look once loaded. It follows robots.txt and saves only the site you enter. It cannot pass "Verify you are human" checks, and many sites block automated browsers from GitHub's servers. For those, use option 2.

## 2. Desktop app (real browser window, you pass the checks)
Python 3.9+. On Windows double-click run.bat. Elsewhere: pip install -r requirements.txt, python -m playwright install chromium, python OfflineSiteSaverDesktop.py
It remembers your website, folder and limits (settings.json). A Chrome window opens. If the site asks you to verify you are human, do it there and the app carries on.

## 3. Web app on GitHub Pages
Settings > Pages > deploy from the main branch root. Open the page on your iPad or computer. It remembers your relay address, website, size, verification cookie and user agent on that device (tick Private mode to remember nothing), so after the first time you just open it. On iPad, add the page to your Home Screen so Safari does not clear remembered data after a week unused. Needs your own Cloudflare Worker relay (worker.js) for most sites. Change KEY in worker.js, and do not publish your real key in a public repo.

### Sites that say "verify you are human" (iPad)
The app cannot pass the check for you, and a copied cookie rarely works (it is hidden from scripts and tied to your IP). Instead you pass the check yourself, and the app saves from that verified tab:
1. Open the app, expand "Site says verify you are human", tap Copy bookmark code.
2. Bookmark the app page in Safari, edit the bookmark and paste the code as its address.
3. Open the protected site in Safari and pass the check.
4. Tap the bookmark, wait for Ready, tap Send. The app opens, finishes the save, and the copy appears in the Saved tab.
Up to 100 pages and 300 MB per run. Images hosted on other domains need the relay or stay online-only.

Limits for all three: saved copies are static snapshots (no logins, search, carts or streamed video). It does not solve CAPTCHAs, hide that it is automated, or use proxies.
