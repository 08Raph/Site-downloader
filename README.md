# Offline Site Saver (web)
Upload index.html and sw.js to the same folder of a repo, then turn on Settings > Pages.

iPad: open the page in Safari, Share > Add to Home Screen, then download from that icon. Max 1 GB. A new download replaces the old one.
Computer: Chrome or Edge, choose a folder.
Only sites that allow CORS, or share your page address, can be saved.

Relay: create a Cloudflare Worker, paste worker.js, change KEY, deploy. In the app enter https://YOUR-WORKER.workers.dev/?key=YOUR-KEY
Do not put your real key in a public repo.
