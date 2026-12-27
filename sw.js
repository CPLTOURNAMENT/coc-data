/* Service worker: lets the site install like an app and open fast. Scores are always fetched fresh when online. */
const CACHE = "msk-v246";
const SHELL = ["./", "index.html", "extra.js", "notify.js", "pro.js", "social.js", "inbox.js", "fantasy.js", "clanguard.js", "pro-ui.js", "gl3d.js", "badge.js", "clock.js", "tracker.js", "tracker.css", "discord-admin.js", "events.js", "trophy.js", "ranking.js", "jersey.js", "office.js", "clanhub.js", "clans30.js", "clans35.js", "scout.js", "bnav.js", "cpl.js", "regions.js", "pagetest.js", "scout.css", "hof.js", "warad.js", "tpages.js", "allpages.js", "seasonbar.js", "test.js", "hq.js", "wrapped.js", "extra.css", "pro.css", "themes.css", "pro-ui.css", "brand.css", "fx.css", "home-pro.css", "pages-pro.css", "drawer.css", "drawer.js", "config.js", "manifest.webmanifest", "img/logo.jpg", "img/favicon.png", "img/icon-192.png", "scorestrip.js", "layouts.js", "index-main.js", "analytics.js", "modes.js", "economy.js", "leader.js", "myday.js", "warlive.js", "msktools.js", "clanops.js", "clanmore.js", "tournaments.js", "msk145.js", "clanlab.js", "officials.js", "more.js", "media.js", "widget.html", "livebar.js", "pro-extra.js", "pro-fx.js", "warhub-stub.js"];
const DATA = /\/(data|history|roster|events|privwars|internal|internal_records|clans|schedule|directory|status|clanprofiles|predictions|activity|raid|cwl|profiles|clangames|war_alerts|hall_of_fame)\.json$/;

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => Promise.allSettled(SHELL.map(u => c.add(new Request(u, { cache: "reload" }))))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== location.origin) return;
  if (DATA.test(url.pathname)) {                       // scores: network first, cached copy when offline
    e.respondWith(fetch(req).then(r => { const c = r.clone(); caches.open(CACHE).then(x => x.put(req, c)); return r; }).catch(() => caches.match(req)));
    return;
  }
  if (/\.(jpg|jpeg|png|webp|svg)$/.test(url.pathname)) { // images: cache first
    e.respondWith(caches.match(req).then(h => h || fetch(req).then(r => { const c = r.clone(); caches.open(CACHE).then(x => x.put(req, c)); return r; })));
    return;
  }
  const own = url.pathname.replace(/^\//, "");
  if (/\.(js|css)$/.test(url.pathname) && SHELL.includes(own)) { // our own scripts and styles: from the cache at once (all files of one version are cached together, so old and new never mix). A new CACHE name fetches them all again.
    e.respondWith(caches.match(req, { ignoreSearch: true }).then(h => h || fetch(req).then(r => { if (r.ok) { const c = r.clone(); caches.open(CACHE).then(x => x.put(req, c)); } return r; })));
    return;
  }
  e.respondWith(fetch(req).then(r => {                  // page and scripts: always the newest version first (no mixed old/new files), cached copy only when offline
    if (r.ok) { const c = r.clone(); caches.open(CACHE).then(x => x.put(req, c)); }
    return r;
  }).catch(() => caches.match(req, { ignoreSearch: true }).then(h => h || caches.match("index.html"))));
});
