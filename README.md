# Offline Site Saver

One repo, three ways to use it.

## What's new
- **Folders and a backup reminder** in the Saved and Videos tabs.
- **Videos tab, resume playback, upload progress, auto-lock choice, encrypted backup (Settings), and lighter video downloads.**
- **Upload videos:** Saved tab > Upload video (mp4, m4v, mov, webm, mp3). They stay on this device, are never sent to GitHub, and are encrypted if you set a password. Play them or use Save to device.
- **Two ways to rename a saved site:** Rename keeps the website address next to the name; Rename and hide website shows only your name.
- **Video fixes:** large videos now play with a password on, and video servers that refused downloads get the site's name (paste the new worker.js into Cloudflare).
- **No more ad-blocker / security warnings or blank pages.** "You're using an ad blocker" and "security" warnings are left out of saved copies (and removed when you open older ones). Pages that hide themselves inside frames, or that are built from script-made parts like YouTube, no longer save as blank pages. If a page refuses the bookmark's hidden frame, its plain version is saved instead. A direct download of a JavaScript-built site now tells you to use the bookmark.
- **Terms / age / cookie pop-ups no longer trap you.** When a site's "Do you agree?" pop-up blurs the page, the saved copy now leaves out the pop-up, its dark or blurred backdrop and the scroll lock. Sites saved before this update are fixed when you open them, and the viewer has an **Unblock** button if one slips through. Your live tab is not changed.
- **Random timing (jitter).** Requests never go out at a steady rate: each gap is random (40% to 160% of the chosen speed) with an occasional longer pause. Web app: pick a Speed in the Download tab. The bookmark and the desktop app do the same.
- **The bookmark saves everything, with the real look.** No more Photos / Videos / Other ticks: it always saves pages, photos, videos, styles, fonts and icons. Pages are saved as Safari shows them, including styles added by scripts, shadow parts, typed form values and drawings. Pages built by JavaScript are opened in a hidden frame first (Page look setting in the bookmark box: Automatic, Open every page, or Fast).
- **After Send, the app finishes the job.** Photos, videos and files the bookmark could not read (other servers) are downloaded by the app through your relay, including files from the site itself that were missing.
- **Direct links save more of the look:** SVG icons, embedded files and shadow parts are now saved and linked. Files that failed get one more slower try at the end, and the speed drops by itself when a site says slow down.
- **Password lock.** Settings > set a local password. The Saved tab and the viewer stay locked until you enter it (web app also relocks after 5 minutes away). On the lock screen, **Forgot password** deletes every saved website and removes the password. It is a lock, not encryption.
- **Viewer with a back arrow and an X.** Open a saved site and use the arrow to go to the previous page and the X to close it and return to the app. (Links to pages that were not saved tell you so instead of leaving the app.)
- **Only what the page needs.** Ads, trackers, analytics, cookie-banner scripts, tracking pixels and all scripts are skipped, so saves are smaller and faster. Untick "Save only what the page needs" to save everything.
- **Background downloading.** Desktop: close the window while a download runs and it keeps going in the system tray (a notification appears when it finishes); or tick Background mode to hide the browser window. Web app: keeps the screen awake, plays silence so the browser is less likely to pause the tab, and notifies you when done. See the limits below.
- Desktop app now keeps a **library** of saved sites (Open, Show folder, Delete); each site gets its own subfolder.

## Honest limits of background mode
- **iPad / iPhone web app:** Safari can still pause a tab it decides to suspend (low battery, memory, locking the device). The keep-awake and silent-audio tricks help but cannot guarantee it. For a download that must finish while the iPad is off, use option 1 (GitHub) below.
- **Desktop hidden-browser mode** cannot pass "verify you are human" checks. Do the first save of a protected site with the window visible.


## 1. Run it from GitHub (works from iPad)
1. Repo > Actions > "Save a website" > Run workflow.
2. Enter the site's real address (not a proxy), a size and a page limit.
3. When it finishes, open the run and download the "saved-site" file. It is kept for 7 days. Unzip it and open site/START_HERE.html.
If a page is blocked, it falls back to the Internet Archive's copy when one exists (older, but needs no verification; untick the option to turn this off). It uses a headless browser on GitHub's servers, so JavaScript pages are saved as they look once loaded. It follows robots.txt and saves only the site you enter. It cannot pass "Verify you are human" checks, and many sites block automated browsers from GitHub's servers. For those, use option 2.

## 2. Desktop app (real browser window, you pass the checks)
Python 3.9+. On Windows double-click run.bat. To make a Windows .exe, double-click build_exe.bat (needs Google Chrome on the PC that runs it). Elsewhere: pip install -r requirements.txt, python -m playwright install chromium, python OfflineSiteSaverDesktop.py
It remembers your website, folder and limits (settings.json). A Chrome window opens. If the site asks you to verify you are human, do it there and the app carries on.

## 3. Web app on GitHub Pages
Settings > Pages > deploy from the main branch root. Open the page on your iPad or computer. It remembers your relay address, website, size, verification cookie and user agent on that device (tick Private mode to remember nothing), so after the first time you just open it. On iPad, add the page to your Home Screen so Safari does not clear remembered data after a week unused. Needs your own Cloudflare Worker relay (worker.js) for most sites. Change KEY in worker.js, and do not publish your real key in a public repo.

### Sites that say "verify you are human" (iPad)
The app cannot pass the check for you, and a copied cookie rarely works (it is hidden from scripts and tied to your IP). Instead you pass the check yourself, and the app saves from that verified tab:
1. Open the app, expand "Site says verify you are human", tap Copy bookmark code.
2. Bookmark the app page in Safari, edit the bookmark and paste the code as its address.
3. Open the protected site in Safari and pass the check.
4. Tap the bookmark, wait for Ready, tap Send. The app opens, finishes the save, and the copy appears in the Saved tab.
If Send does not link up (some sites block the hand-off, and the iPad Home Screen app keeps its data separate from Safari), tap Save as file in the bookmark box, save it to Files, then tap Import package file in the app, in whichever copy you use. That always works.

What it saves: everything (pages, photos, videos, styles, fonts, icons). Files on other servers that will not open from the site's tab are fetched by the app through your relay after you tap Send.

Speed: the bookmark box has a Speed setting. Automatic (default) learns how fast each website allows: the first time it is refused it measures its speed, drops below it and never goes above that limit again, and it remembers the limit for that website next time. Gentle, Normal and Fast are fixed presets. "I choose the numbers" lets you set Requests per second and At the same time yourself. It also follows the site's robots.txt Crawl-delay. If a site says "slow down", it waits and shows a Skip the wait button; tick "Don't wait when the site says slow down" to never wait (refused files are tried again at the end). Tap to pick: while the bookmark runs, turn on Tap to pick in its box, then tap any link, photo or video on the page to download it next.

Missing in the offline viewer: open a saved website and tap Missing. Everything not saved yet gets an orange dashed outline. Tap the ones you want (they turn yellow), then tap Download: the app downloads just those (plus what a picked page needs to show), fixes the links, and reopens the site. This uses your normal download settings (relay etc.), so it needs internet.

Videos: many sites load their videos with a JavaScript player, which does not run offline. The app now finds those video addresses in the page, downloads them, and shows them in a simple player at the top of the saved page. Tapping a link (like a video preview) to a page that was not saved now offers Download it, which saves that page and its video and reopens the site. Streamed videos (HLS/.m3u8, blob:) cannot be saved.

Numbered pages: if the page you start from has numbered pages (1 2 3 ... Next), the app and the bookmark treat them as part of it and download the whole series first, following Next to the end. You can turn this off in the settings.

After updating the app, copy the bookmark code again and paste it into your bookmark.
No page or size limit (very large sites can still run Safari out of memory). Images hosted on other domains need the relay or stay online-only.

Limits for all three: saved copies are static snapshots (no logins, search, carts or streamed video). It does not solve CAPTCHAs, hide that it is automated, or use proxies.

## Password
Set one in Settings (8+ characters) to encrypt saved sites on the device with AES-256. Upload crypto.js along with index.html and sw.js. A forgotten password cannot be recovered.
