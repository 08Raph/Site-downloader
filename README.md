# Offline Site Saver (web)
Upload index.html and sw.js to the same folder of a repo, then turn on Settings > Pages.

iPad: open the page in Safari, Share > Add to Home Screen, then download from that icon. Max 1 GB. A new download replaces the old one.
Computer: Chrome or Edge, choose a folder.
Only sites that allow CORS, or share your page address, can be saved.

Relay: create a Cloudflare Worker, paste worker.js, change KEY, deploy. In the app enter https://YOUR-WORKER.workers.dev/?key=YOUR-KEY
Do not put your real key in a public repo.

Human verification ("Verify you are human", Cloudflare, CAPTCHAs): the app cannot pass these checks by itself and does not try to. It now detects them, stops, and tells you, instead of saving the check page.
If you pass the check yourself in a normal browser, copy the cf_clearance cookie value and that browser's user agent into the two optional fields (relay required). The cookie is only sent to the site you are saving. Many sites tie the cookie to your IP address, so it may still be refused. Redeploy worker.js after updating it.

Remembering settings: untick "Private mode" and the app remembers the website, size and relay address on that device. Saved sites stay on the device until you delete them. The verification cookie is never remembered.
