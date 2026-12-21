/* Phone app service worker (installable app + offline reading). Served at /sw.js so its scope is the whole site.
   - Pages: network first; the last good copy of each page is kept so the app still opens without a connection.
   - /static and photo thumbnails: served from the cache, refreshed in the background.
   - Never cached: anything that is not a GET, the login/logout/admin pages, the kiosk (/display) and the API.
   Changes (POST) always need the Pi; the page shows "offline" and keeps the form until the connection is back. */
const VERSION = "__VERSION__";
const PAGES = "pages-v1", ASSETS = "assets-" + VERSION;
const PRECACHE = ["/static/offline.html", "/static/mobile.css", "/static/pwa.js", "/static/icons/icon-192.png"];
const NEVER = [/^\/login/, /^\/logout/, /^\/admin/, /^\/display/, /^\/api\//, /^\/healthz/, /^\/sw\.js/];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(ASSETS).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(
    keys.filter((k) => k.startsWith("assets-") && k !== ASSETS).map((k) => caches.delete(k))
  )).then(() => self.clients.claim()));
});

self.addEventListener("message", (e) => {
  if (e.data === "signed-out") caches.delete(PAGES);   // the login page asks for this: no family pages left behind
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin || NEVER.some((r) => r.test(url.pathname))) return;

  if (url.pathname.startsWith("/static/") || url.pathname.startsWith("/media/thumbs/")) {
    e.respondWith(caches.open(ASSETS).then(async (c) => {
      const hit = await c.match(req, { ignoreSearch: url.pathname.startsWith("/static/") });
      const fresh = fetch(req).then((r) => { if (r.ok) c.put(req, r.clone()); return r; }).catch(() => hit);
      return hit || fresh;
    }));
    return;
  }

  if (req.mode === "navigate") {
    e.respondWith(fetch(req).then((r) => {
      // Keep only real pages: a redirect (to /login, say) or an error page must not replace the last good copy.
      if (r.ok && !r.redirected && r.type === "basic") {
        const copy = r.clone();
        caches.open(PAGES).then((c) => c.put(url.pathname + url.search, copy));
      }
      return r;
    }).catch(async () => {
      const c = await caches.open(PAGES);
      return (await c.match(url.pathname + url.search)) || (await c.match(url.pathname, { ignoreSearch: true }))
        || (await caches.match("/static/offline.html", { ignoreSearch: true }));
    }));
  }
});
