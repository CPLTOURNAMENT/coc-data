/* Service worker: lets the site install like an app and open fast. Scores are always fetched fresh when online. */
const CACHE = "msk-v161";
const SHELL = ["./", "index.html", "extra.js", "notify.js", "pro.js", "social.js", "inbox.js", "fantasy.js", "clanguard.js", "pro-ui.js", "gl3d.js", "badge.js", "clock.js", "tracker.js", "tracker.css", "discord-admin.js", "events.js", "trophy.js", "office.js", "clanhub.js", "scout.js", "bnav.js", "recruit.js", "internal.js", "tournaments.js", "cpl.js", "regions.js", "pagetest.js", "scout.css", "modules.js", "hof.js", "warad.js", "tpages.js", "heroplanner.js", "alliance.js", "warplan.js", "warlog.js", "mcnav.js", "test.js", "hq.js", "wrapped.js", "worldcup.html", "worldcup.css", "worldcup.js", "wars.html", "wars.js", "wars.css", "extra.css", "pro.css", "themes.css", "pro-ui.css", "brand.css", "fx.css", "drawer.css", "drawer.js", "config.js", "manifest.webmanifest", "img/logo.jpg", "img/favicon.png", "img/icon-192.png", "academy.html", "cpl.html", "internal.html", "leagues.html", "myclan.html", "page-academy.css", "page-academy.js", "page-cpl.css", "page-cpl.js", "page-internal.css", "page-internal.js", "page-leagues.css", "page-leagues.js", "page-myclan.css", "page-myclan.js", "topchrome.js", "scorestrip.js", "joinbar.js", "layouts.js"];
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
