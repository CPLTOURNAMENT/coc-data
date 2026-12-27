/* clanhub.js: clan registration with a declaration, the captain / vice captain hub (swap captaincy, 3-month plan), the Clans directory
   (registered clans, max 1000, + 250 bot clans), country flags, admin-only pages, the "Register your clan" banner and chat alerts.
   Loaded after social.js and office.js. Needs the Firebase block in config.js (see README "Clan hub").
   Firebase documents: clans/{tag without #}  { tag, name, declared, verified, captain:{uid,name,playerTag}, viceUids:[], vices:[{uid,name,playerTag}], plan:{ "YYYY-MM":{play,slot} }, createdAt }
                       users/{uid}            role, clan, playerTag, wantClan, wantPt (a member asking to be vice captain of a clan) */
(function () {
  "use strict";
  const X = window.X = window.X || { views: {} };
  X.views = X.views || {};
  const E = v => String(v == null ? "" : v).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const q = s => document.querySelector(s);
  const SO = () => X.social || {};
  const CF = () => X.cfg || window.TCPL || {};
  const cfgOn = () => !!(CF().firebase && CF().firebase.apiKey);
  const lget = k => { try { return localStorage.getItem(k) || ""; } catch (e) { return ""; } };
  const lset = (k, v) => { try { v ? localStorage.setItem(k, v) : localStorage.removeItem(k); } catch (e) { } };
  const role = () => (X.role ? X.role() : "") || "";
  const rerender = () => { try { if (typeof render === "function" && typeof D !== "undefined" && D) render(); } catch (e) { } };
  const key = t => String(t).replace("#", "").toUpperCase();
  const tagOf = v => { let t = String(v || "").toUpperCase().replace(/\s+/g, "").replace(/O/g, "0"); if (!t.startsWith("#")) t = "#" + t; return /^#[0289PYLQGRJCUV]{3,12}$/.test(t) ? t : ""; };
  const ptagOf = v => { v = String(v || "").trim().toUpperCase().replace(/O/g, "0"); if (!v) return ""; if (v[0] !== "#") v = "#" + v; return /^#[0289PYLQGRJCUV]{4,12}$/.test(v) ? v : ""; };
  const ROLE_N = { admin: "Admin", coadmin: "Co-admin", captain: "Captain", vice: "Vice captain", member: "Member" };

  X.isAdmin = () => role() === "admin";

  /* ---------- data: clans.json (members, country) and directory.json (every clan on the site) ---------- */
  let CJ = null, DIR = null;
  const getJ = u => fetch(u + "?t=" + Date.now(), { cache: "no-store" }).then(r => r.ok ? r.json() : null).catch(() => null);
  getJ("clans.json").then(j => { CJ = j; });
  getJ("directory.json").then(j => { DIR = j; paintDir(); });

  /* ---------- country flag (a small picture, because Windows does not draw flag emoji) ---------- */
  /* no country (or "INT") = the United Nations flag: light blue field, white world map inside two olive branches */
  const GLOBE = `<svg class="flag globe un" width="20" height="15" viewBox="0 0 24 18" aria-label="United Nations" role="img"><title>United Nations</title><rect width="24" height="18" rx="1.5" fill="#5b92e5"/><g fill="none" stroke="#fff" stroke-width=".9"><circle cx="12" cy="9" r="4.6"/><ellipse cx="12" cy="9" rx="2" ry="4.6"/><path d="M7.4 9h9.2M8.4 6.6h7.2M8.4 11.4h7.2"/></g><g fill="none" stroke="#fff" stroke-width="1.5" stroke-linecap="round"><path d="M6 13.6C3.4 11.6 2.6 8 4.2 4.8"/><path d="M18 13.6c2.6-2 3.4-5.6 1.8-8.8"/><path d="M6 13.6c2.2 1.8 4 2.4 6 2.4s3.8-.6 6-2.4" stroke-width="1.1"/></g></svg> `;
  const flagImg = cc => cc === "INT" ? GLOBE : /^[A-Za-z]{2}$/.test(cc || "") ? `<img class="flag" src="https://flagcdn.com/24x18/${cc.toLowerCase()}.png" width="20" height="15" alt="${E(cc.toUpperCase())}" title="${E(cc.toUpperCase())}" loading="lazy"> ` : "";
  /* bot clans: the real clan badge of their clan level (img/clanlv, set in bots.py and sent as r.b); an old tier badge with the number is only the fallback */
  const lvBadge = (L, px, url) => { const s = px || 24; if (/^img\/clanlv\//.test(url || "")) return `<img class="clogo clv" src="${E(url)}" width="${s}" height="${s}" alt="Clan level ${E(L)}" title="Clan level ${E(L)}" loading="lazy" style="object-fit:contain" onerror="this.onerror=null;this.src='img/ui/achievement-tier${Math.max(2, Math.min(8, Math.floor((L - 8) / 2) + 2))}.svg'"> `; const t = Math.max(2, Math.min(8, Math.floor((L - 8) / 2) + 2)); return `<span class="lvb" style="width:${s}px;height:${s}px;--s:${s}px"><img src="img/ui/achievement-tier${t}.svg" alt="" width="${s}" height="${s}" loading="lazy"><b>${L}</b></span>`; };
  X.lvBadge = lvBadge;
  X.unFlag = () => GLOBE;
  X.dirLevel = (tag, lvl) => { const r = DIR && DIR.clans && DIR.clans.find(x => x.t === tag); return (r && r.lv) || (lvl ? 8 + (lvl - 1) * 3 : 10); };
  const badgeFor = (r, px) => r && (r.bot || /^#BOT/.test(r.t || "")) ? lvBadge(r.lv || X.dirLevel(r.t, r.lvl), px, r.b) : logoImg(r && r.b, px);
  const logoImg = (u, px) => u ? `<img class="clogo" src="${E(u)}" width="${px || 22}" height="${px || 22}" alt="" loading="lazy"> ` : "";
  const newCode = () => { const A = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789", r = new Uint8Array(6); (window.crypto || {}).getRandomValues ? crypto.getRandomValues(r) : r.forEach((_, i) => r[i] = Math.random() * 256); return "MSK-" + [...r].map(x => A[x % A.length]).join(""); };
  function vBox(c, tag) {
    const cj = CJ && CJ.clans && CJ.clans[key(tag)];
    if (!c.vcode) return `<section><h2>Verify your clan <small>not verified yet</small></h2><div class="list" style="padding:14px"><p>Prove that you are the real leader: get a code, put it in your clan description in the game, and the site checks it.</p><div class="actions"><button class="btn" id="hub-vcode" type="button">Get my code</button></div></div></section>`;
    if (cj && cj.vok) return `<section><h2>Clan verified <small>✔</small></h2><div class="list" style="padding:14px"><p class="posv">✔ The code was found in the clan description. Your clan can play. You can remove the code from the description now, or keep it.</p></div></section>`;
    return `<section><h2>Verify your clan <small>pending</small></h2><div class="list" style="padding:14px"><p>Your clan is <b>not verified yet</b>, so it is not added to tournaments. Do this in the game:</p><ol class="vsteps"><li>Open your clan → <b>Edit clan</b> (leader or co-leader).</li><li>Add this code anywhere in the <b>clan description</b>:</li></ol><p><code class="vcode" data-keeptag>${E(c.vcode)}</code> <button class="btn ghost sm" id="hub-vcopy" type="button">Copy</button></p><p class="note">The check runs with the next sync (about 15 minutes). Only a leader or co-leader can edit the description, so this proves that you own the clan.</p></div></section>`;
  }
  const showTag = () => role() === "admin";                  // clan tags are shown to the admin only
  let tagBy = null, tagD = null;
  X.flag = name => {
    try {
      if (tagD !== D) { tagD = D; tagBy = {}; D.tournaments.forEach(t => t.teams.forEach(x => { if (x.tag) tagBy[x.name] = x.tag; })); }
      const tg = tagBy[name]; if (!tg) return "";
      const c = CJ && CJ.clans && CJ.clans[tg.replace("#", "")];
      let cc = c && c.cc;
      if (!cc && DIR) { const r = DIR.clans.find(x => x.t === tg.toUpperCase()); cc = r && r.cc; }
      return flagImg(cc);
    } catch (e) { return ""; }
  };

  /* ---------- "Register your clan" banner: stays on top of the home page until this person has a clan ---------- */
  X.regAd = () => {
    if (lget("msk_reg") === "1") return "";
    const left = DIR ? Math.max(0, (DIR.cap || 1000) - (DIR.real || 0)) : "";
    return `<a class="regad" href="#register" aria-label="Register your clan">
      <span class="regad-g" aria-hidden="true"></span>
      <span class="regad-t"><small>MSK TOURNAMENTS · FREE</small><b>Register your clan</b><i>Be the captain. Play the Leagues, CPL, the Academy, the World Cup and the MSK Trophy.</i></span>
      <span class="regad-l"><span>✔ 2 minutes</span><span>✔ Your whole clan is added</span><span>✔ Captain badge</span>${left !== "" ? `<span>✔ ${left} places left</span>` : ""}</span>
      <span class="regad-b">Register now ➜</span></a>`;
  };

  /* ---------- admin-only pages: Test tournament and the Excel preview. The admin office needs a staff login. ---------- */
  const gate0 = X.gate;                                   // fantasy.js already has a gate (pages switched off by the admin)
  X.gate = r => {
    const g0 = gate0 ? gate0(r) : ""; if (g0) return g0;
    const need = r.page === "test" ? "admin" : r.page === "admin" ? "staff" : "";
    if (!need) return "";
    const rl = role();
    if (rl === "admin" || (need === "staff" && rl === "coadmin")) return "";
    const user = SO().user && SO().user();
    if (!user && lget("msk_in") === "1") return `<div class="list"><div class="empty">Checking your login…</div></div>`;
    return `<div class="page-title"><h1>${need === "admin" ? "Admin only" : "Staff only"}</h1><p>This page is for the ${need === "admin" ? "admin" : "admin and the co-admins"}.</p></div><div class="list" style="padding:14px">${user ? `<p>You are signed in as <b>${E(user.email || "")}</b>, which has no access here.</p>` : `<p>Sign in with the admin Google account.</p><div class="actions"><button class="btn" id="gate-in" type="button">Sign in with Google</button></div>`}</div>`;
  };
  document.addEventListener("click", e => { if (e.target.closest("#gate-in") && SO().signIn) SO().signIn(); });

  /* ---------- the Clans directory ---------- */
  let dq = "", df = "all", dn = 60;
  X.dirBox = () => `<section id="dir"><h2>All clans <small>${DIR ? `${(DIR.real || 0) + (DIR.bots || 0)} registered of ${DIR.cap}${role() === "admin" ? " · " + DIR.bots + " bot clans" : ""}` : ""}</small></h2>
    <div class="controls"><input id="dir-q" type="search" placeholder="Search a clan name" value="${E(dq)}" autocomplete="off">${role() === "admin" ? `<div class="seg">${[["all", "All"], ["real", "Real clans"], ["bot", "Bots"]].map(([v, n]) => `<button type="button" data-df="${v}" aria-pressed="${df === v}">${n}</button>`).join("")}</div>` : ""}</div>
    <div id="dir-b" class="list"><div class="empty">Loading…</div></div></section>`;
  function paintDir() {
    const b = q("#dir-b"); if (!b) return;
    if (!DIR) { b.innerHTML = `<div class="empty">The clan list is not ready yet. It appears after the next sync.</div>`; return; }
    const t = dq.trim().toLowerCase();
    if (role() !== "admin") df = "all";
    const rows = DIR.clans.filter(r => (df === "all" || (df === "bot") === !!r.bot) && (!t || r.n.toLowerCase().includes(t) || (showTag() && r.t.toLowerCase().includes(t))))
      .sort((x, y) => (y.lv || 0) - (x.lv || 0) || String(x.n).localeCompare(String(y.n)));          // every clan (registered and bot) in clan level order, highest first
    b.innerHTML = rows.slice(0, dn).map(r => `<a class="dir-r" href="#clan-${E(r.t.replace("#", ""))}">${badgeFor(r, 26)}<b>${E(r.n)}</b> ${flagImg(r.cc)}${r.bot ? (role() === "admin" ? `<span class="chip bot">BOT</span>` : "") : ""}${showTag() ? `<small>${E(r.t)}</small>` : ""}<span class="dir-m">${r.lv ? "Lv " + r.lv + " · " : ""}${r.m || 0}/50${r.tn ? ` · League ${E(r.tn)}` : ""}</span></a>`).join("") || `<div class="empty">No clan found.</div>`;
    if (rows.length > dn) b.insertAdjacentHTML("beforeend", `<div style="padding:10px;text-align:center"><button class="btn ghost sm" id="dir-more" type="button">Show more (${rows.length - dn} left)</button></div>`);
  }
  document.addEventListener("input", e => { if (e.target.id === "dir-q") { dq = e.target.value; dn = 60; paintDir(); } });
  document.addEventListener("click", e => {
    const f = e.target.closest("[data-df]"); if (f) { df = f.dataset.df; dn = 60; document.querySelectorAll("[data-df]").forEach(b => b.setAttribute("aria-pressed", String(b === f))); paintDir(); }
    if (e.target.closest("#dir-more")) { dn += 120; paintDir(); }
  });

  /* ---------- Firebase helpers ---------- */
  const DB = () => SO().db && SO().db();
  const TS = () => SO().ts();
  const ME = () => (SO().me && SO().me()) || null;
  const USER = () => SO().user && SO().user();
  const docCache = {};
  async function clanDoc(tag, fresh) {
    const k = key(tag); if (!fresh && docCache[k] !== undefined) return docCache[k];
    try { const d = await DB().collection("clans").doc(k).get(); docCache[k] = d.exists ? d.data() : null; } catch (e) { docCache[k] = null; }
    return docCache[k];
  }
  /* the name shown for a captain / vice captain is the in-game name (never the Google name or the e-mail) */
  const ignOf = (clan, pt) => { try { const c = CJ && CJ.clans && CJ.clans[key(clan)], m = c && (c.members || []).find(x => String(x.t).toUpperCase() === String(pt).toUpperCase()); if (m && m.n) return String(m.n).slice(0, 30); } catch (e) { } return "Player " + String(pt || "").slice(0, 12); };
  const verify = (clan, pt) => (X.verifyLead ? X.verifyLead(clan, pt) : Promise.resolve({ st: "unknown" }));

  /* ---------- the hub page (registration and the captain's tools) ---------- */
  let page = "", msg = "", bootDone = false;
  const mount = name => { page = name; setTimeout(async () => { if (SO().boot) await SO().boot(); bootDone = true; drawHub(); }, 0); return `<div id="hub"><div class="list"><div class="empty">Loading…</div></div></div>`; };
  const say = (m, bad) => {                              // an error is shown in place, so the typed tags stay in the form
    const el = q("#hub-msg");
    if (bad && el) { el.innerHTML = `<p class="neg">${E(m)}</p>`; return; }
    msg = (bad ? "! " : "") + m; drawHub();
  };
  const note = () => { const m = msg; msg = ""; return m ? `<p class="${m[0] === "!" ? "neg" : "posv"}">${E(m.replace(/^! /, ""))}</p>` : ""; };
  const signBox = why => `<div class="list" style="padding:14px"><p>${E(why)}</p><div class="actions"><button class="btn" id="hub-in" type="button">Sign in with Google</button></div></div>`;
  document.addEventListener("click", e => { if (e.target.closest("#hub-in") && SO().signIn) SO().signIn(); });

  function drawHub() {
    const box = q("#hub"); if (!box) return;
    if (!cfgOn()) { box.innerHTML = `<div class="list" style="padding:14px"><p><b>Login is not available right now.</b> Please try again later.</p></div>`; return; }
    if (!DB()) { box.innerHTML = `<div class="list"><div class="empty">${bootDone ? "Could not load the login (Firebase). Check your internet and open this page again." : "Starting the login. Please wait a moment…"}</div></div>`; return; }
    (page === "register" ? drawRegister : drawClanHub)(box);
  }
  if (SO().onAuth) SO().onAuth(() => { const u = USER(), m = ME(); if (!u) lset("msk_reg", ""); else if (m) lset("msk_reg", m.clan ? "1" : ""); drawHub(); rerender(); startWatch(); });
  else setTimeout(() => SO().onAuth && SO().onAuth(() => { drawHub(); rerender(); startWatch(); }), 400);
  if (lget("msk_in") === "1") setTimeout(() => SO().boot && SO().boot(), 300);

  const DECL = "I declare that I am the leader or a co-leader of this clan and that the tags I typed are correct. I will be the captain of this clan on this site, and I agree to follow the tournament rules.";

  async function drawRegister(box) {
    const u = USER(), me = ME() || {};
    if (!u) { box.innerHTML = `<div class="page-title"><h1>Register your clan</h1><p>Sign in, type two tags, confirm the declaration. Done.</p></div><p><a class="btn ghost" href="#chat">Already in a clan? Join my clan</a></p>` + signBox("Sign in with Google to register your clan.") + note(); return; }
    if (me.clan && ["captain", "vice"].includes(me.role)) { lset("msk_reg", "1"); box.innerHTML = `<div class="page-title"><h1>Register your clan</h1></div><div class="list" style="padding:14px"><p class="posv">You are already the ${E(ROLE_N[me.role].toLowerCase())} of <b>${E(me.clan)}</b>.</p><div class="actions"><a class="btn" href="leagues.html">Join a league</a><a class="btn ghost" href="#clanhub">Open my clan hub</a></div></div>`; return; }
    const full = DIR && DIR.real >= (DIR.cap || 1000);
    box.innerHTML = `<div class="page-title"><h1>Register your clan</h1><p>The first person from a clan who registers becomes the captain. Your clan's name, country and members are read from the game.</p></div>
      <div class="list" style="padding:14px;max-width:560px;margin-bottom:12px"><p>👥 <b>Already a member of a registered clan?</b></p><p class="note">Ask your clan <b>captain or vice captain</b> to approve you: type your player tag and your clan tag, and send the request.</p><a class="btn" href="#chat">Join my clan</a></div>
      <div class="list" style="padding:14px;max-width:560px">
      <p>Signed in as <b>${E((ME() && ME().ign) || u.displayName || "")}</b></p>
      <div id="hub-msg">${note()}</div>
      ${full ? `<p class="neg">The site has reached ${DIR.cap} clans. Registration is closed for now.</p>` : `
      <div class="adm-row" style="grid-template-columns:1fr">
        <label>Clan tag<input id="rg-tag" placeholder="#2PQ8LRY" autocomplete="off" autocapitalize="characters"></label>
        <div id="rg-pv" class="note"></div>
        <label>Clan name (optional, the real name is read from the game)<input id="rg-nm" placeholder="Filled in automatically" autocomplete="off" maxlength="30"></label>
        <label>My player tag (leader or co-leader)<input id="rg-pt" placeholder="#9PQ2LRY" autocomplete="off" autocapitalize="characters"></label>
      </div>
      <label class="decl"><input type="checkbox" id="rg-ok"> <span>${E(DECL)}</span></label>
      <div class="actions"><button class="btn" id="rg-go" type="button">Confirm and register</button></div>
      <p class="note">Your player tag is checked against the clan's member list. Only the leader or a co-leader can be captain. A new clan is read from the game within about an hour. If you are not the leader or a co-leader, an admin can remove the registration.</p>`}
      </div>`;
    const tg = box.querySelector("#rg-tag");
    if (tg) tg.oninput = () => {                          // the real name and the member count, when the clan is already known to the site
      const t = tagOf(tg.value), c = t && CJ && CJ.clans && CJ.clans[key(t)], pv = box.querySelector("#rg-pv");
      pv.innerHTML = c ? `<b>${E(c.name)}</b> ${flagImg(c.cc)} · ${(c.members || []).length} members found ✔` : t ? "A new clan: its real name and its members are read from the game within the next sync." : "";
      if (c) box.querySelector("#rg-nm").value = c.name;
    };
    const go = box.querySelector("#rg-go");
    if (go) go.onclick = async () => {
      const tag = tagOf(q("#rg-tag").value), pt = ptagOf(q("#rg-pt").value), nm = q("#rg-nm").value.trim();
      if (!tag) return say("That is not a clan tag. Example: #2PQ8LRY", true);
      if (!pt) return say("Type your player tag from your game profile. Example: #9PQ2LRY", true);
      if (!q("#rg-ok").checked) return say("Tick the declaration to continue.", true);
      const cc = String(((CJ && CJ.clans && CJ.clans[key(tag)]) || {}).cc || ((DIR && (DIR.clans || []).find(x => x.t === tag)) || {}).cc || "").toUpperCase();
      let country = "";                                    // from the game; a brand new clan has none yet (the Join box reads it later)
      if (/^[A-Z]{2}$/.test(cc)) try { country = new Intl.DisplayNames(["en"], { type: "region" }).of(cc) || ""; } catch (e) { }
      go.disabled = true;
      try {
        if (await clanDoc(tag, true)) { go.disabled = false; return say(`${tag} is already registered. Ask its captain, or apply as vice captain in the clan hub.`, true); }
        const vr = await verify(tag, pt);
        if (vr.st === "no") { go.disabled = false; return say(vr.why + " Only the clan leader or a co-leader can register the clan. In an emergency ask an admin.", true); }
        const b = DB().batch(), ign = ignOf(tag, pt), cap = { uid: u.uid, name: ign, playerTag: pt };
        b.set(DB().collection("clans").doc(key(tag)), { tag, name: nm || ((CJ && CJ.clans && CJ.clans[key(tag)]) || {}).name || tag, declared: true, country, verified: "pending", vcode: newCode(), captain: cap, viceUids: [], vicePts: [], vices: [], plan: {}, createdAt: TS() });
        b.update(DB().collection("users").doc(u.uid), { role: "captain", clan: tag, playerTag: pt, ign });
        await b.commit();
        Object.assign(ME() || {}, { role: "captain", clan: tag, playerTag: pt, ign }); delete docCache[key(tag)];
        lset("msk_reg", "1"); if (country && X.regionOf(country)) { lset("msk_country", country); lset("msk_region", X.regionOf(country)); } location.hash = "#clanhub"; rerender();
      } catch (e) { go.disabled = false; say("Could not register. Check the Firestore rules (see the README) and try again.", true); }
    };
  }

  const MONTHS = () => { const d = new Date(), o = []; for (let i = 0; i < 3; i++) { const x = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + i, 1)); o.push(x.getUTCFullYear() + "-" + String(x.getUTCMonth() + 1).padStart(2, "0")); } return o; };
  const slotLocal = (ym, s) => { try { const [y, m] = ym.split("-").map(Number); return new Date(Date.UTC(y, m - 1, 11, s)).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "UTC" }); } catch (e) { return ""; } };
  const mName = ym => { const [y, m] = ym.split("-").map(Number); return new Date(Date.UTC(y, m - 1, 1)).toLocaleDateString("en-GB", { month: "long", year: "numeric", timeZone: "UTC" }); };

  /* ---------- the 3-month calendar. War time is always 12:00 - 18:00 UTC.
     CPL wars: odd days 11-27. Events use the even days in two 10-day blocks (12-20 and 22-30): Four Squares / Triseries / Knockout fill one block, so the
     other block is free for a second event. The World Cup and the Mini World Cup fill both blocks; the World Cup runs over 2 months (qualification, then the cup). ---------- */
  const DAYS = { league: [11, 13, 15, 17, 19, 21, 23, 25, 27], b1: [12, 14, 16, 18, 20], b2: [22, 24, 26, 28, 30] };
  const SIZES = [5, 10, 15, 20, 25, 30, 40, 50], BLK = { wc: 2, wc15: 2 };
  const blk = k => BLK[k] || 1;
  const warLocal = ym => { const [y, mo] = ym.split("-").map(Number); return window.TCPL.range(Date.UTC(y, mo - 1, 11, 12), Date.UTC(y, mo - 1, 11, 18), true); };
  const evDays = (b1, b2) => [...(b1 ? DAYS.b1 : []), ...(b2 || (b1 && blk(b1) === 2) ? DAYS.b2 : [])];
  function gridHtml(ym, cpl, b1, b2, stage) {
    const [y, m] = ym.split("-").map(Number), first = (new Date(Date.UTC(y, m - 1, 1)).getUTCDay() + 6) % 7, n = new Date(Date.UTC(y, m, 0)).getUTCDate();
    const c = new Set(cpl ? DAYS.league : []), e = new Set(stage ? [...DAYS.b1, ...DAYS.b2] : evDays(b1, b2));
    let h = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"].map(d => `<i class="cg-h">${d}</i>`).join("") + "<i></i>".repeat(first);
    for (let d = 1; d <= n; d++) h += `<i class="cg-d ${c.has(d) ? "cg-c" : e.has(d) ? "cg-e" : ""}">${d}</i>`;
    return h;
  }
  function fixturesHtml(ym, cpl, b1, b2, stage) {
    const [y, m] = ym.split("-").map(Number), EV = X.EVT || {}, rows = [], put = (d, t) => rows.push([d, t]);
    if (cpl) DAYS.league.forEach((d, i) => put(d, "League " + cpl + " · war " + (i + 1)));
    const run = (k, days) => days.forEach((d, i) => put(d, ((EV[k] || [k])[0]) + " · war " + (i + 1)));
    if (stage) run("wc", [...DAYS.b1, ...DAYS.b2]);
    else if (b1 && blk(b1) === 2) run(b1, [...DAYS.b1, ...DAYS.b2]);
    else { if (b1) run(b1, DAYS.b1); if (b2) run(b2, DAYS.b2); }
    rows.sort((a, b) => a[0] - b[0]);
    if (!rows.length) return `<p class="note">Choose tournaments to see your war dates.</p>`;
    return `<ul class="cm-fx">${rows.map(([d, t]) => { const dt = new Date(Date.UTC(y, m - 1, d)); return `<li><b>${E(dt.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }))}</b> ${E(t)}</li>`; }).join("")}</ul>`;
  }
  const pm = ym => { const [y, m] = ym.split("-").map(Number), d = new Date(Date.UTC(y, m - 2, 1)); return d.getUTCFullYear() + "-" + String(d.getUTCMonth() + 1).padStart(2, "0"); };
  const nm1 = ym => { const [y, m] = ym.split("-").map(Number), d = new Date(Date.UTC(y, m, 1)); return d.getUTCFullYear() + "-" + String(d.getUTCMonth() + 1).padStart(2, "0"); };
  const getB = (p, jn, first) => ({ b1: "b1" in p ? p.b1 || "" : ("ev" in p ? p.ev || "" : (first ? jn.ev || "" : "")), b2: "b2" in p ? p.b2 || "" : "" });
  function calSection(c, canEdit) {
    const plan = c.plan || {}, jn = c.join || {}, cal = (X.sc || {}).calendar || {}, EV = X.EVT || {};
    const cards = MONTHS().map((ym, i) => {
      const p = plan[ym] || {}, cpl = "cpl" in p ? +p.cpl : (i === 0 ? +jn.cpl || 0 : 0), B = getB(p, jn, i === 0);
      const prev = plan[pm(ym)] || {}, stage = !!p.wcStage || (getB(prev, {}, false).b1 === "wc");
      const evs = Object.keys(EV).filter(k => cal[k] === ym), known = cal.league === ym || evs.length, list = known && evs.length ? evs : Object.keys(EV);
      const opt = (sel, only1) => `<option value="">None</option>${list.filter(k => !only1 || blk(k) === 1).map(k => `<option value="${E(k)}" ${sel === k ? "selected" : ""}>${E(EV[k][0])}${blk(k) === 2 ? " (whole month)" : ""}</option>`).join("")}`;
      const dis = canEdit ? "" : "disabled", two = blk(B.b1) === 2;
      return `<div class="cm" data-ym="${ym}" data-stage="${stage ? 1 : 0}"><h3>${E(mName(ym))}${stage ? ` <span class="cm-st">World Cup stage</span>` : ""}</h3>
        <div class="cg">${gridHtml(ym, cpl, B.b1, B.b2, stage)}</div>
        <p class="note">${known ? "" : "The admin has not published this month yet. You can already choose. "}Wars: ${E(warLocal(ym))}. <span class="cg-key"><i class="cg-d cg-c">League</i><i class="cg-d cg-e">Event</i></span></p>
        <label>League (11 – 27, every 2nd day)<select class="cm-cpl" ${dis}><option value="0">None</option>${SIZES.map(n => `<option value="${n}" ${cpl === n ? "selected" : ""}>League ${n}v${n}</option>`).join("")}</select></label>
        ${stage ? `<p class="note"><b>World Cup stage:</b> your qualification month is done, the World Cup itself is played this month (all event days are taken).</p>` : `
        <label>MSK Trophy · days 12 – 20<select class="cm-b1" ${dis}>${opt(B.b1, false)}</select></label>
        <label>MSK Trophy · days 22 – 30<select class="cm-b2" ${dis || two ? "disabled" : ""}>${opt(two ? B.b1 : B.b2, true)}</select></label>
        <p class="note cm-wcn" ${B.b1 === "wc" ? "" : "hidden"}>World Cup: this month is the qualification, next month is the World Cup (booked for you).</p>`}
        <label class="cm-skip"><input type="checkbox" class="cm-sk" ${p.play === false ? "checked" : ""} ${dis}> We skip this month</label>
        <details class="cm-fxw" open><summary>War dates</summary><div class="cm-fxb">${fixturesHtml(ym, cpl, B.b1, B.b2, stage)}</div></details>
        ${canEdit ? `<div class="actions"><button class="btn sm cm-save" type="button">Save ${E(mName(ym).split(" ")[0])}</button></div>` : ""}</div>`;
    }).join("");
    return `<section><h2>Calendar <small>choose your tournaments · captain or vice captain · each month is saved on its own</small></h2><div class="cmw">${cards}</div><p class="note">At the next sync your clan is added to the tournaments you chose. A short event (Four Squares, Triseries, Knockout) takes 10 days, so you can add a second one in the other block. The next month opens when a month is over.</p></section>`;
  }
  const cmRead = cm => { const q = s => cm.querySelector(s), stage = cm.dataset.stage === "1", b1 = q(".cm-b1") ? q(".cm-b1").value : "", two = blk(b1) === 2; return { stage, cpl: +q(".cm-cpl").value || 0, b1, b2: two ? b1 : (q(".cm-b2") ? q(".cm-b2").value : ""), play: !q(".cm-sk").checked }; };
  document.addEventListener("change", e => {
    const cm = e.target.closest && e.target.closest(".cm"); if (!cm) return;
    const b1 = cm.querySelector(".cm-b1"), b2 = cm.querySelector(".cm-b2");
    if (b1 && b2) {
      const two = blk(b1.value) === 2; if (two) b2.value = ""; if (!two && b2.value && b2.value === b1.value) b2.value = ""; b2.disabled = two;
      const w = cm.querySelector(".cm-wcn"); if (w) w.hidden = b1.value !== "wc";
    }
    const s = cmRead(cm);
    cm.querySelector(".cg").innerHTML = gridHtml(cm.dataset.ym, s.cpl, s.b1, s.b2, s.stage);
    cm.querySelector(".cm-fxb").innerHTML = fixturesHtml(cm.dataset.ym, s.cpl, s.b1, s.b2, s.stage);
  });

  async function drawClanHub(box) {
    const u = USER(), me = ME() || {};
    if (!u) { box.innerHTML = `<div class="page-title"><h1>Clan hub</h1></div>` + signBox("Sign in to manage your clan.") + note(); return; }
    const staff = ["admin", "coadmin"].includes(role());
    const lead = ["captain", "vice"].includes(me.role) && me.clan;
    let html = `<div class="page-title"><h1>Clan hub</h1><p>Captain and vice captains: manage your clan on MSK Tournaments.</p></div><div id="hub-msg">${note()}</div>`;
    if (lead) html += `<div class="list" style="padding:14px;max-width:560px;margin-bottom:12px"><p><b>Your clan's league</b></p><p class="note">Next step: join a league for your clan, or check its status.</p><div class="actions"><a class="btn" href="leagues.html">Join a league</a></div></div>`;
    if (!lead && me.chatOk && me.chatClan) {
      const cm0 = CJ && CJ.clans && CJ.clans[key(me.chatClan)];
      html += `<section><h2>${logoImg(cm0 && cm0.badge, 32)}${E((cm0 && cm0.name) || me.chatClan)}</h2><div class="list" style="padding:14px"><p>You are an <b>approved member</b> of this registered clan. Only this clan's details are shown to you.</p><div class="actions"><a class="btn sm" href="#clan-${E(key(me.chatClan))}">Open the clan page</a><a class="btn ghost sm" href="#chat">Clan chat</a><a class="btn ghost sm" href="#warplan">War plan</a></div></div></section>`;
    } else if (!lead) {
      html += `<section><h2>Join a clan as vice captain</h2><div class="list" style="padding:14px;max-width:560px">${me.wantClan ? `<p class="posv">You asked to be vice captain of <b>${E(me.wantClan)}</b>. The captain has to approve it.</p><div class="actions"><button class="btn ghost sm" id="vc-cancel" type="button">Cancel the request</button></div>` : `
        <p class="note">If the captain already appointed you, type the same tags and you become vice captain at once. Otherwise the captain has to approve you. You must be the clan's leader or a co-leader in the game.</p>
        <div class="adm-row" style="grid-template-columns:1fr"><label>Clan tag<input id="vc-tag" placeholder="#2PQ8LRY" autocomplete="off" autocapitalize="characters"></label><label>My player tag<input id="vc-pt" placeholder="#9PQ2LRY" autocomplete="off" autocapitalize="characters"></label></div>
        <div class="actions"><button class="btn" id="vc-go" type="button">Ask to be vice captain</button><a class="btn ghost" href="#register">Register a new clan instead</a></div>`}</div></section>`;
    } else {
      const c = await clanDoc(me.clan, true);
      if (!c) html += me.role === "captain"
        ? `<section><h2>${E(me.clan)} <small>no clan page yet</small></h2><div class="list" style="padding:14px;max-width:560px"><p>You are the captain of <b>${E(me.clan)}</b>, but the clan page was not made yet (you became captain before the new registration). One tap makes it. After that you can add vice captains and choose the 3-month plan.</p><div class="adm-row" style="grid-template-columns:1fr"><label>Clan name (as in the game)<input id="mk-nm" maxlength="30" value="${E(((CJ && CJ.clans && CJ.clans[key(me.clan)]) || {}).name || "")}" placeholder="Clan name"></label></div><div class="actions"><button class="btn" id="mk-go" type="button">Create my clan page</button></div></div></section>`
        : `<div class="list" style="padding:14px"><p>The captain of <b>${E(me.clan)}</b> has to open the Clan hub once to create the clan page.</p></div>`;
      else {
        const isCap = c.captain && c.captain.uid === u.uid, vices = c.vices || [];
        const cm = CJ && CJ.clans && CJ.clans[key(me.clan)], ccode = (cm && cm.cc) || ((DIR && DIR.clans.find(x => x.t === me.clan.toUpperCase())) || {}).cc;
        const vr = c.captain && c.captain.playerTag ? await verify(me.clan, c.captain.playerTag) : { st: "unknown" };
        html += `<section><h2>${logoImg(cm && cm.badge, 32)}${E((cm && cm.name) || c.name || me.clan)} ${flagImg(ccode)} ${showTag() ? `<small>${E(me.clan)}</small>` : ""}</h2><div class="list" style="padding:14px">
          <p>You are the <b>${isCap ? "Captain" : "Vice captain"}</b>.</p>
          <p class="note">Captain: <b>${E(c.captain ? c.captain.name + " ©" : "–")}</b> ${vr.st === "ok" ? `<span class="posv">✔ ${E(vr.role)} in the game</span>` : vr.st === "no" ? `<span class="neg">✖ ${E(vr.why)}</span>` : `<span class="note">· checked after the next sync</span>`}</p>
          <p class="note">Vice captains: ${vices.length ? vices.map(v => `<b>${E(v.name)} (VC)</b>${v.uid ? "" : " (waiting for the member to sign in)"}`).join(" · ") : "none yet (up to 2)"}</p>
          <div class="actions"><a class="btn ghost sm" href="#clan-${E(key(me.clan))}">Open the clan page</a><a class="btn ghost sm" href="#chat">Clan chat</a></div></div></section>`;
        const vb = vBox(c, me.clan), top = `<div id="hub-msg">${note()}</div>`;
        if (cm && cm.vok) html += vb; else html = html.replace(top, () => top + vb);   // not verified yet: first thing on the page
        const mem = (cm && cm.members) || [], RN = { leader: "Leader", coLeader: "Co-leader", admin: "Elder", member: "Member" };
        const isVice = m => vices.some(v => v.playerTag === m.t), isCapM = m => c.captain && c.captain.playerTag === m.t;
        const lab = m => isCapM(m) ? "Captain" : isVice(m) ? "Vice captain" : RN[m.r] || "Member";
        if (isCap) {
          let req = [];
          try { req = (await DB().collection("users").where("wantClan", "==", me.clan).limit(10).get()).docs.map(d => ({ id: d.id, ...d.data() })); } catch (e) { }
          html += `<section><h2>Vice captain requests (${req.length})</h2><div class="list">${req.map(r => `<div class="pn-r" data-u="${E(r.id)}"><div><b>${E(r.name)}</b> <span class="note">${E(r.wantPt || "")}</span></div><div class="actions"><button class="btn sm hv-ok" type="button">Approve</button><button class="btn ghost sm hv-no" type="button">Reject</button></div></div>`).join("") || `<div class="empty">No requests.</div>`}</div></section>`;
          html += `<section><h2>Vice captains and captaincy</h2><div class="list" style="padding:14px">${vices.map(v => `<div class="pn-r" data-v="${E(v.uid || "")}" data-vt="${E(v.playerTag || "")}"><div><b>${E(v.name)}</b> <span class="note">${v.uid ? "vice captain" : "appointed. The member signs in and accepts it in the Clan hub."}</span></div><div class="actions">${v.uid ? `<button class="btn sm hv-swap" type="button">Make captain (swap)</button>` : ""}<button class="btn ghost sm hv-rm" type="button">Remove</button></div></div>`).join("") || `<p class="note">No vice captain yet. Appoint one from the member list below (leaders and co-leaders), or a member asks from this page and you approve.</p>`}<p class="note">Swap: the chosen vice captain becomes the captain, and you become a vice captain.</p></div></section>`;
        }
        html += `<section><h2>Clan members <small>${mem.length ? mem.length + " / 50 · read from the game" : ""}</small></h2><div class="list">${mem.map(m => `<div class="dir-r">${X.avatar ? X.avatar(m.t, 24) : ""}<b>${E(m.n)}</b><span class="dir-m">${E(lab(m))} · TH${m.th || "?"}</span>${isCap && !isVice(m) && !isCapM(m) && (m.r === "leader" || m.r === "coLeader") && vices.length < 2 ? `<button class="btn ghost sm hv-ap" type="button" data-t="${E(m.t)}" data-n="${E(m.n)}">Appoint vice captain</button>` : ""}</div>`).join("") || `<div class="empty">The members appear after the next sync (a few minutes up to an hour). Nothing to do.</div>`}</div></section>`;
        {
          let chq = [];
          try { chq = (await DB().collection("users").where("chatClan", "==", me.clan.toUpperCase()).limit(80).get()).docs.map(d => ({ id: d.id, ...d.data() })); } catch (e) { }
          const byT = t => mem.find(m => String(m.t).toUpperCase() === String(t).toUpperCase()), wait = chq.filter(x => x.chatReq && !x.chatOk), okc = chq.filter(x => x.chatOk);
          box._chq = chq;
          html += `<section><h2>Chat approvals <small>${wait.length ? wait.length + " waiting" : "nobody waiting"}</small></h2><div class="list" style="padding:6px 14px"><p class="note">A member can write in the chat only after the captain or a vice captain approves the player tag. Check that the name in the game is the person you know.</p>
            ${wait.map(x => { const m = byT(x.chatTag); return `<div class="pn-r" data-u="${E(x.id)}"><div><b>${E(x.name || "Member")}</b> <span class="note">asks to chat · ${m ? "in the game: <b>" + E(m.n) + "</b> (" + E(RN[m.r] || "Member") + ")" : "<span class=neg>this player tag is not in your clan list</span>"}</span></div><div class="actions"><button class="btn sm cq-ok" type="button" ${m ? "" : "disabled"}>Approve</button><button class="btn ghost sm cq-no" type="button">Reject</button></div></div>`; }).join("")}
            ${okc.map(x => `<div class="pn-r" data-u="${E(x.id)}"><div><b>${E(x.chatName || x.name || "Member")}</b> <span class="posv">✔ can chat</span></div><div class="actions"><button class="btn ghost sm cq-rm" type="button">Remove</button></div></div>`).join("")}
            ${!wait.length && !okc.length ? `<p class="note">No requests yet. Members ask for approval in the Chat page.</p>` : ""}</div></section>`;
        }
        box._c = c;
      }
    }
    if (staff) {
      let all = [];
      try { all = (await DB().collection("clans").limit(300).get()).docs.map(d => d.data()); } catch (e) { }
      html += `<section><h2>All registered clans (${all.length}) <small>staff</small></h2><div class="list">${all.map(c => `<div class="pn-r" data-t="${E(c.tag)}"><div><b>${E(c.name)}</b> <span class="note">${E(c.tag)} · captain ${E(c.captain ? c.captain.name : "–")}  · ${!c.vcode ? "legacy (no code)" : (CJ && CJ.clans && CJ.clans[key(c.tag)] || {}).vok ? "✔ verified" : "⏳ pending code"}</span><div class="note">${Object.entries(c.plan || {}).map(([k, v]) => `${E(k)}: ${v.play === false ? "skip" : "play" + (v.cpl ? " League " + v.cpl : "") + (v.ev ? " " + v.ev : "")}`).join(" · ") || "no plan yet"}</div></div>${role() === "admin" ? `<button class="btn ghost sm ad-rm" type="button">Remove clan</button>` : ""}</div>`).join("") || `<div class="empty">None yet.</div>`}</div></section>`;
    }
    if (role() === "admin") html += `<section><h2>Danger zone <small>admin only</small></h2><div class="list" style="padding:14px"><p>Delete <b>all registered clans</b> (and the applications). Bot clans are not touched. Members who were captains or vice captains become members again. <b>This cannot be undone.</b></p><div class="actions"><input id="da-txt" placeholder="Type DELETE ALL" autocomplete="off"><button class="btn danger" id="da-go" type="button">Delete all registered clans</button></div></div></section>`;
    box.innerHTML = html;
    wireHub(box, u, me);
  }

  function wireHub(box, u, me) {
    const db = DB(), c = box._c, $ = s => box.querySelector(s);
    const vc = $("#hub-vcode");
    if (vc) vc.onclick = async () => { try { await db.collection("clans").doc(key(me.clan)).update({ vcode: newCode() }); delete docCache[key(me.clan)]; say("Your code is ready ✔"); } catch (e) { say("Could not save. Publish the new firestore.rules and try again.", true); } };
    const pv = $("#hub-priv");
    if (pv) pv.onclick = async () => { const nx = !(c && c.priv); try { await db.collection("clans").doc(key(me.clan)).update({ priv: nx }); delete docCache[key(me.clan)]; say(nx ? "Clan is now private 🔒" : "Clan is now public 🌍"); drawClanHub(box); } catch (e) { say("Could not save. Publish the new firestore.rules and try again.", true); } };
    const vy = $("#hub-vcopy");
    if (vy) vy.onclick = () => { const t = (document.querySelector(".vcode") || {}).textContent || ""; try { navigator.clipboard.writeText(t).then(() => say("Copied ✔")); } catch (e) { } };
    const chUpd = async (b, data) => { const id = b.closest("[data-u]").dataset.u; try { await db.collection("users").doc(id).update(data); say("Done ✔"); drawClanHub(box); } catch (e) { say("Could not save. Publish the new firestore.rules and try again.", true); } };
    box.querySelectorAll(".cq-ok").forEach(b => b.onclick = () => { const x = (box._chq || []).find(z => z.id === b.closest("[data-u]").dataset.u), m = ((CJ && CJ.clans && CJ.clans[key(me.clan)] || {}).members || []).find(z => String(z.t).toUpperCase() === String(x.chatTag).toUpperCase()); chUpd(b, { chatOk: true, chatReq: false, chatName: (m && m.n) || x.name || "Member" }); });
    box.querySelectorAll(".cq-no").forEach(b => b.onclick = async () => { if (await X.yesno("Reject this chat request?")) chUpd(b, { chatReq: false, chatTag: "", chatClan: "" }); });
    box.querySelectorAll(".cq-rm").forEach(b => b.onclick = async () => { if (await X.yesno("Remove this member from chat?")) chUpd(b, { chatOk: false, chatReq: false, chatTag: "", chatClan: "", chatName: "" }); });
    const da = $("#da-go");
    if (da) da.onclick = async () => {
      if (($("#da-txt").value || "").trim() !== "DELETE ALL") return say("Type DELETE ALL in the box to confirm.", true);
      const ap = DB().collection("orgApproval").doc("delete-all"), my = (X.social.user() || {}).uid, was = (await ap.get()).data();
      if (!was || was.uid === my || Date.now() - was.at > 36e5) { await ap.set({ uid: my, at: Date.now() }); return say("Your approval is saved. A second admin must do the same within 1 hour.", true); }
      if (!await X.yesno("Delete ALL registered clans? This cannot be undone.")) return;
      da.disabled = true;
      try {
        const snap = await db.collection("clans").limit(500).get(); let n = 0;
        for (const d of snap.docs) {
          const c = d.data(), bt = db.batch(); bt.delete(d.ref);
          [c.captain && c.captain.uid, ...(c.viceUids || [])].filter(Boolean).forEach(id => bt.update(db.collection("users").doc(id), { role: "member", clan: "" }));
          await bt.commit(); n++;
        }
        const ap = await db.collection("applications").limit(500).get();
        for (const d of ap.docs) await d.ref.delete();
        Object.keys(docCache).forEach(k => delete docCache[k]); say(n + " clans and " + ap.size + " applications deleted ✔ Now run reset_clans.py for the files (see README).");
        drawClanHub(box);
      } catch (e) { da.disabled = false; say("Stopped. " + (e && e.message ? e.message : "Check the rules."), true); }
    };
    const mk = $("#mk-go");
    if (mk) mk.onclick = async () => {
      const nm = ($("#mk-nm").value || "").trim() || me.clan;
      try {
        await db.collection("clans").doc(key(me.clan)).set({ tag: me.clan.toUpperCase(), name: nm, declared: true, verified: "pending", vcode: newCode(), captain: { uid: u.uid, name: me.ign || ignOf(me.clan, me.playerTag), playerTag: me.playerTag || "" }, viceUids: [], vicePts: [], vices: [], plan: {}, createdAt: TS() });
        delete docCache[key(me.clan)]; lset("msk_reg", "1"); say("Clan page created ✔");
      } catch (e) { say("Could not create it. Publish the new firestore.rules (README v21) and try again.", true); }
    };
    const go = $("#vc-go");
    if (go) go.onclick = async () => {
      const tag = tagOf($("#vc-tag").value), pt = ptagOf($("#vc-pt").value);
      if (!tag || !pt) return say("Type the clan tag and your player tag.", true);
      const cd = await clanDoc(tag, true); if (!cd) return say("That clan is not registered yet. The leader must register it first.", true);
      if ((cd.vices || []).length >= 2) return say("This clan already has 2 vice captains.", true);
      const vr = await verify(tag, pt); if (vr.st === "no") return say(vr.why + " Only a leader or a co-leader can be vice captain.", true);
      if ((cd.vicePts || []).includes(pt)) {                                  // the captain already appointed this player: accept it
        try {
          const vices = (cd.vices || []).map(x => x.playerTag === pt ? { uid: u.uid, name: ignOf(tag, pt), playerTag: pt } : x), bt = db.batch();
          bt.update(db.collection("users").doc(u.uid), { role: "vice", clan: tag, playerTag: pt, wantClan: "", wantPt: "", ign: ignOf(tag, pt) });
          bt.update(db.collection("clans").doc(key(tag)), { vices, viceUids: [...(cd.viceUids || []), u.uid] });
          await bt.commit(); Object.assign(ME() || {}, { role: "vice", clan: tag, playerTag: pt, ign: ignOf(tag, pt) }); delete docCache[key(tag)]; lset("msk_reg", "1"); say("You are the vice captain of this clan ✔"); rerender();
        } catch (e) { say("Could not accept it. Publish the new firestore.rules and try again.", true); }
        return;
      }
      try { await db.collection("users").doc(u.uid).update({ wantClan: tag, wantPt: pt }); Object.assign(ME() || {}, { wantClan: tag, wantPt: pt }); say("Sent ✔ The captain of " + tag + " will see your request here."); } catch (e) { say("Could not send. Try again.", true); }
    };
    const cn = $("#vc-cancel");
    if (cn) cn.onclick = async () => { try { await db.collection("users").doc(u.uid).update({ wantClan: "", wantPt: "" }); Object.assign(ME() || {}, { wantClan: "", wantPt: "" }); say("Request cancelled."); } catch (e) { say("Could not cancel.", true); } };
    box.querySelectorAll(".hv-ok,.hv-no").forEach(b => b.onclick = async () => {
      const id = b.closest("[data-u]").dataset.u;
      try {
        if (b.classList.contains("hv-no")) { if (!await X.yesno("Reject this vice-captain request?")) return; await db.collection("users").doc(id).update({ wantClan: "", wantPt: "" }); return say("Rejected."); }
        if ((c.vices || []).length >= 2) return say("You already have 2 vice captains.", true);
        const ud = (await db.collection("users").doc(id).get()).data(), v = { uid: id, name: ud.name || "Member", playerTag: ud.wantPt || "" };
        const bt = db.batch();
        bt.update(db.collection("users").doc(id), { role: "vice", clan: me.clan, playerTag: v.playerTag, wantClan: "", wantPt: "" });
        bt.update(db.collection("clans").doc(key(me.clan)), { vices: [...(c.vices || []), v], viceUids: [...(c.viceUids || []), id], vicePts: [...(c.vicePts || []), v.playerTag] });
        await bt.commit(); delete docCache[key(me.clan)]; say("Approved ✔ " + v.name + " is now a vice captain.");
      } catch (e) { say("Could not save. Check the Firestore rules.", true); }
    });
    box.querySelectorAll(".hv-ap").forEach(b => b.onclick = async () => {              // the captain appoints a leader / co-leader of the clan as vice captain
      if ((c.vices || []).length >= 2) return say("A clan has 2 vice captains at most.", true);
      try {
        const vices = [...(c.vices || []), { uid: "", name: b.dataset.n, playerTag: b.dataset.t }];
        await db.collection("clans").doc(key(me.clan)).update({ vices, vicePts: vices.map(x => x.playerTag) });
        delete docCache[key(me.clan)]; say(b.dataset.n + " is appointed ✔ When this member signs in and opens the Clan hub, they accept it with the clan tag and their player tag.");
      } catch (e) { say("Could not appoint. Publish the new firestore.rules and try again.", true); }
    });
    box.querySelectorAll(".hv-rm,.hv-swap").forEach(b => b.onclick = async () => {
      const row = b.closest("[data-vt]"), id = row.dataset.v, vt = row.dataset.vt, v = (c.vices || []).find(x => x.playerTag === vt); if (!v) return;
      if (!await X.yesno(b.classList.contains("hv-rm") ? "Remove this vice captain?" : "Swap this vice captain?")) return;
      try {
        const bt = db.batch(), rest = (c.vices || []).filter(x => x.playerTag !== vt);
        if (b.classList.contains("hv-rm")) {
          if (id) bt.update(db.collection("users").doc(id), { role: "member", clan: "" });
          bt.update(db.collection("clans").doc(key(me.clan)), { vices: rest, viceUids: rest.map(x => x.uid).filter(Boolean), vicePts: rest.map(x => x.playerTag) });
        } else {
          const old = c.captain, me2 = { uid: u.uid, name: old.name, playerTag: old.playerTag };
          bt.update(db.collection("users").doc(id), { role: "captain" });
          bt.update(db.collection("users").doc(u.uid), { role: "vice" });
          bt.update(db.collection("clans").doc(key(me.clan)), { captain: { uid: v.uid, name: v.name, playerTag: v.playerTag }, vices: [...rest, me2], viceUids: [...rest.map(x => x.uid).filter(Boolean), u.uid], vicePts: [...rest.map(x => x.playerTag), me2.playerTag] });
        }
        await bt.commit(); delete docCache[key(me.clan)];
        if (b.classList.contains("hv-swap")) Object.assign(ME() || {}, { role: "vice" });
        say(b.classList.contains("hv-swap") ? "Done ✔ " + v.name + " is the captain now." : "Removed.");
      } catch (e) { say("Could not save. Check the Firestore rules.", true); }
    });
    box.querySelectorAll(".cm-save").forEach(btn => btn.onclick = async () => {
      const cm = btn.closest(".cm"), ym = cm.dataset.ym, s = cmRead(cm), ck = db.collection("clans").doc(key(me.clan));
      const ent = (play, cpl, b1, b2, stage) => ({ play, cpl, b1, b2, ev: b1 || b2 || "", evs: [...new Set([b1, b2].filter(Boolean))], wcStage: !!stage, slot: 12 });
      try {
        const cur = ((await ck.get()).data() || {}).plan || {}, patch = { [ym]: s.stage ? Object.assign({}, cur[ym] || {}, { play: s.play, cpl: s.cpl, slot: 12 }) : ent(s.play, s.cpl, s.b1, s.b2, false) };
        const nx = nm1(ym), had = (cur[ym] || {}).b1 === "wc";
        if (!s.stage && s.b1 === "wc") patch[nx] = Object.assign({}, ent(true, +(cur[nx] || {}).cpl || 0, "wc", "wc", true), { play: (cur[nx] || {}).play !== false });
        else if (!s.stage && had) patch[nx] = Object.assign({}, cur[nx] || {}, ent((cur[nx] || {}).play !== false, +(cur[nx] || {}).cpl || 0, "", "", false));
        await ck.set({ plan: patch }, { merge: true }); delete docCache[key(me.clan)];
        say(mName(ym) + " saved ✔ Your clan joins these tournaments at the next sync." + (patch[nx] && s.b1 === "wc" ? " " + mName(nx) + " is booked for the World Cup." : ""));
      } catch (e) { say("Could not save. Publish the new firestore.rules and try again.", true); }
    });
    box.querySelectorAll(".ad-rm").forEach(b => b.onclick = async () => {
      const t = b.closest("[data-t]").dataset.t;
      if (!await X.yesno("Remove " + t + " and reset its captain?")) return;
      try {
        const cd = await db.collection("clans").doc(key(t)).get(), d = cd.data(), bt = db.batch();
        bt.delete(cd.ref);
        [d.captain && d.captain.uid, ...(d.viceUids || [])].filter(Boolean).forEach(id => bt.update(db.collection("users").doc(id), { role: "member", clan: "" }));
        await bt.commit(); delete docCache[key(t)]; say("Removed.");
      } catch (e) { say("Could not remove.", true); }
    });
  }
  const confirm0 = m => { try { return window.confirm(m); } catch (e) { return false; } };

  const reg0 = X.views.register;
  X.views.register = () => cfgOn() ? mount("register") : (reg0 ? reg0() : "");
  X.views.clanhub = () => mount("clanhub");
  X.hiddenPages = (X.hiddenPages || []).concat(["clanhub"]);

  /* ---------- a clan page for clans that are not in a tournament yet (registered clans, bot clans) ---------- */
  /* the member list of any bot clan (all 250), read from bots.json the first time a bot clan page is opened */
  /* one small file per bot clan (botclans/BOT….json, about 10 KB); the old whole bots.json (4 MB) is only the fallback. BS[tag]: 0 loading, 1 ready, 2 failed */
  const BJ = { bots: {} }, BS = {};
  const loadBots = T => {
    if (BS[T] !== undefined) return; BS[T] = 0;
    const done = j => { const b = j && j.bots && j.bots[T]; if (b) { BJ.bots[T] = b; BS[T] = 1; } else BS[T] = 2; if (/^#?(clan|p)-/.test(location.hash.replace(/^#/, "#"))) render(); };
    getJ("botclans/" + T.replace("#", "") + ".json").then(j => j && j.bots ? done(j) : getJ("bots_" + (1 + T.replace("#", "").toUpperCase().split("").reduce(function (s, c) { return s + c.charCodeAt(0); }, 0) % 6) + ".json").then(done));
  };
  const ROLE = { leader: "Leader", coLeader: "Co-leader", admin: "Elder" };
  const HN = ["Barbarian King", "Archer Queen", "Minion Prince", "Grand Warden", "Royal Champion", "Dragon Duke"];
  const CAPS = { 19: [115, 115, 100, 90, 60, 30], 18: [105, 105, 90, 80, 50, 20], 17: [100, 100, 85, 75, 45, 10], 16: [95, 95, 80, 70, 45, 0], 15: [90, 90, 70, 65, 40, 0], 14: [85, 85, 60, 60, 30, 0], 13: [75, 75, 50, 50, 25, 0], 12: [65, 65, 40, 40, 0, 0], 11: [50, 50, 30, 20, 0, 0] };
  const SKIN = ["Original Hall", "Barbarian Hall", "Archer Hall", "Wizard Hall"];
  const LAB = ["Clan Wars", "Clan War League", "Friendly", "Active Donator", "Clan Games", "Veteran", "Trophy Pushing", "Competitive"];
  const LVN = ["", "Very weak", "Weak", "Below normal", "Normal", "Upper normal", "Strong", "Very strong"];
  const WF = { always: "Always", twice: "Twice a week", once: "Once a week" };
  const n0 = v => Number(v || 0).toLocaleString("en-US");
  /* last seen follows an IST day (quiet nights, a busy evening, more online at the weekend); it changes every 15 minutes, same for everybody */
  const hash = s => { let h = 2166136261; for (const c of String(s)) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; };
  const rnd01 = s => { let t = (hash(s) + 0x6D2B79F5) >>> 0; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const lastSeen = tag => {
    const now = new Date(), ist = new Date(now.getTime() + 19800000), h = ist.getUTCHours(), we = ist.getUTCDay() === 0 || ist.getUTCDay() === 6;
    const bk = Math.floor(now.getTime() / 9e5), r = k => rnd01(tag + "|" + bk + "|" + k), ri = (k, a, z) => a + Math.floor(r(k) * (z - a + 1));
    const on = h >= 18 ? (we ? .34 : .26) : h >= 12 ? (we ? .17 : .12) : h >= 8 ? (we ? .12 : .08) : h >= 5 ? .05 : .02, x = r(0);
    if (x < on) return "Active recently";
    if (x < on + .08) return ri(1, 5, 55) + "m ago";
    if (h >= 18) return x < .72 ? ri(2, 1, 3) + "h ago" : x < .93 ? ri(2, 4, 12) + "h ago" : ri(2, 1, 3) + "d ago";
    if (h < 6) return x < .85 ? ri(2, 3, 6) + "h ago" : x < .96 ? ri(2, 7, 14) + "h ago" : ri(2, 1, 3) + "d ago";
    return x < .85 ? ri(2, 1, 8) + "h ago" : ri(2, 1, 3) + "d ago";
  };
  const botClan = T => BJ && BJ.bots && BJ.bots[T];
  const thMix = ms => { const th = {}; ms.forEach(m => { if (m.th) th[m.th] = (th[m.th] || 0) + 1; }); return Object.keys(th).sort((x, y) => y - x).map(k => `<span class="chip muted">${X.thImg ? X.thImg(k, 22) : ""}TH${k} × ${th[k]}</span>`).join(" "); };
  /* the full clan profile of a bot clan, like a real clan page: description, requirements, war record, war log and the member list */
  const botProfile = T => {
    loadBots(T);
    if (BS[T] === 0) return `<section id="botprof"><h2>Clan profile</h2><div class="list"><div class="empty">Loading the clan profile…</div></div></section>`;
    const b = botClan(T); if (!b) return "";
    const ms = (b.members || []).slice().sort((x, y) => (y.tr || 0) - (x.tr || 0) || (y.th || 0) - (x.th || 0));
    if (!b.ver) return `<section id="botprof"><h2>Members <small>${ms.length}</small></h2><p class="note">${thMix(ms)}</p><div class="mlist">${ms.map(m => `<a class="mrow" href="#p-${E(String(m.t).replace("#", ""))}">${X.avatar ? X.avatar(m.t, 30) : ""}<span>${E(m.n)}</span><em class="rl">${ROLE[m.r] || "Member"}</em><small>${X.thImg ? X.thImg(m.th, 18) : ""}TH${m.th || "?"}</small></a>`).join("")}</div></section>`;
    const C = X.card, wl = b.wlog || [], created = b.cr ? new Date(b.cr).toLocaleDateString("en-GB", { month: "short", year: "numeric" }) : "–";
    const cards = [C("Clan level", b.clanLevel), C("Members", ms.length + " / 50"), C("Clan points", n0(b.pts)), C("War wins", b.ww, b.wl + " lost"), C("Win streak", b.wst),
      C("War league", E(b.cwl)), C("Capital hall", "Level " + b.ch), C("Location", flagImg(b.cc) + E(b.loc)), C("Chat language", E(b.lang)), C("War frequency", WF[b.wf] || "Always"),
      C("Required town hall", (X.thImg ? X.thImg(b.reqTh, 22) : "") + " TH" + b.reqTh), C("Required trophies", n0(b.reqTr)), C("Created", created)].join("");
    const res = { 1: ["W", "#16A34A"], 0: ["L", "#DC2626"], 2: ["D", "#8A94A6"] };
    const log = wl.slice(0, 20).map(e => `<div class="adm-row" style="gap:10px"><b style="color:${res[e[0]][1]};min-width:20px">${res[e[0]][0]}</b><span style="flex:1;min-width:0">vs ${E(e[6])} <small class="note">${e[5]}v${e[5]}</small></span><span>${e[1]} – ${e[2]} ★</span><small class="note">${e[3]}% – ${e[4]}%</small></div>`).join("");
    const rows = ms.map((m, i) => `<tr><td>${i + 1}</td><td class="l"><a class="pl-a" href="#p-${E(String(m.t).replace("#", ""))}">${X.avatar ? X.avatar(m.t, 26) : ""}<span><b>${E(m.n)}</b><small class="note">${ROLE[m.r] || "Member"}</small></span></a></td><td>${X.thImg ? X.thImg(m.th, 20) : ""} ${m.th}</td><td>${n0(m.tr)} <small class="note">${E(String(m.lg || "").replace(" League", ""))}</small></td><td>${n0(m.dn)}</td><td>${n0(m.rc)}</td><td>${m.wp ? "In" : "Out"}</td><td class="note">${lastSeen(m.t)}</td></tr>`).join("");
    return `<section id="botprof"><h2>Clan profile</h2><p>${E(b.desc || "")}</p><div class="grid">${cards}</div></section>
      <section><h2>War log <small>${b.ww + b.wl} wars</small></h2><div class="list">${log || `<div class="empty">No wars yet.</div>`}</div></section>
      <section><h2>Members <small>${ms.length}</small></h2><p class="note">${thMix(ms)}</p><div class="tw"><table class="bt"><thead><tr><th>#</th><th class="l">Player</th><th>TH</th><th>Trophies</th><th>Donated</th><th>Received</th><th>War</th><th>Last seen</th></tr></thead><tbody>${rows}</tbody></table></div></section>`;
  };
  /* the full player profile of a bot member (#p-BOT...): town hall, league, trophies, heroes, donations, labels */
  const botPlayer = T => {
    loadBots(T.slice(0, 10));
    if (BS[T.slice(0, 10)] === 0) return "loading";
    const b = botClan(T.slice(0, 10)), m = b && (b.members || []).find(x => String(x.t).toUpperCase() === T);
    if (!m || !m.hr) return null;
    const C = X.card, caps = CAPS[m.th] || CAPS[11], ck = T.slice(1, 10), weeks = m.tn || 0;
    const heroes = HN.map((nm, i) => caps[i] ? `<div class="hb"><span>${nm}</span><b>${m.hr[i]}</b><small>/ ${caps[i]}</small><i style="width:${Math.min(100, Math.round(m.hr[i] / caps[i] * 100))}%"></i></div>` : "").join("");
    const body = `<div class="grid">${C("Town Hall", (X.thImg ? X.thImg(m.th, 26) : "") + " TH" + m.th, m.sd >= 0 ? "Defender: " + SKIN[m.sd] : "")}${C("XP level", m.xp)}${C("Trophies", n0(m.tr), "Best " + n0(m.bt))}${C("League", E(m.lg))}
      ${C("War stars", n0(m.ws))}${C("Donated", n0(m.dn), "Received " + n0(m.rc))}${C("War preference", m.wp ? "In" : "Out")}${C("Last seen", lastSeen(m.t))}${C("In the clan", weeks < 1 ? "New" : weeks + (weeks === 1 ? " week" : " weeks"))}</div>
      <section><h2>Heroes</h2><div class="hbs">${heroes}</div></section>
      <section><h2>Labels</h2><p>${(m.lb || []).map(i => `<span class="chip muted">${E(LAB[i] || "")}</span>`).join(" ")}</p></section>`;
    const page = `<div class="page-title"><h1 class="lgh">${X.avatar ? X.avatar(T, 64) : ""}<span>${E(m.n)}</span></h1><p>${E(T)} · ${ROLE[m.r] || "Member"} ${role() === "admin" ? `<span class="chip bot">BOT</span>` : ""}</p></div>
      <p><a href="#clan-${E(ck)}"><b>${E(b.name)}</b></a> ${flagImg(b.cc)}</p>${body}<p><a class="btn ghost sm" href="#clan-${E(ck)}">Back to the clan</a></p>`;
    return { page, body: `<section id="botplr"><h2>Player profile</h2>${body}</section>` };
  };
  const baseClan = X.views.clan;
  X.views.clan = tag => {
    const isBot0 = /^#?BOT/i.test(String(tag));
    const h = baseClan ? baseClan(tag) : "";
    if (!isBot0 && !/Clan not found/.test(h)) return h;
    const T = "#" + String(tag).toUpperCase(), r = DIR && DIR.clans.find(x => x.t === T), c = CJ && CJ.clans && CJ.clans[T.slice(1)];
    if (!r && !c) return h;
    const name = (c && c.name) || (r && r.n) || T, cc = (c && c.cc) || (r && r.cc) || "", n = c ? (c.members || []).length : (r && r.m) || 0;
    let det = X.clanDetails ? X.clanDetails(T) : "";
    if (r && r.bot) det = botProfile(T) || det;
    return `<div class="page-title"><h1 class="lgh">${r && r.bot ? lvBadge(r.lv || X.dirLevel(r.t, r.lvl), 44, r.b) : logoImg((c && c.badge) || (r && r.b), 40)}<span>${E(name)}</span> ${flagImg(cc)}</h1><p>${showTag() ? E(T) + " " : ""}${r && r.bot ? (role() === "admin" ? `<span class="chip bot">BOT · ${LVN[r.lvl] || ""}</span>` : "") : ""} ${r && r.tn ? `· League ${E(r.tn)}` : "· not in a tournament yet"}</p></div>
      ${r && r.bot && BS[T] !== 2 ? "" : `<div class="grid">${X.card ? X.card("Level", (c && c.level) || (r && r.lv) || "–") + X.card("Members", n + " / 50") : ""}</div>`}
      ${det || `<div class="list"><div class="empty">${r && r.bot ? "The member list appears when the clan plays a tournament." : "The members appear after the next sync (a few minutes up to an hour)."}</div></div>`}
      <p><a class="btn ghost sm" href="#teams">Back to the Clans list</a></p>`;
  };

  /* ---------- who may open the details of a REGISTERED clan: admin, co-admin, that clan's captain / vice captain and the members they approved
     (an approved member who has left the clan loses it). Rank lists and the clan list still show the clan name. ---------- */
  const canSeeClan = T => {
    const r = role(); if (r === "admin" || r === "coadmin") return true;
    const m = ME(); if (!m || !SO().user || !SO().user()) return false;
    const U = String(T).toUpperCase();
    if (["captain", "vice"].includes(m.role) && String(m.clan || "").toUpperCase() === U) return true;
    if (m.chatOk && String(m.chatClan || "").toUpperCase() === U) {
      const c = CJ && CJ.clans && CJ.clans[U.replace("#", "")];
      if (c && c.members && c.members.length) return c.members.some(x => String(x.t).toUpperCase() === String(m.chatTag || "").toUpperCase());
      return true;
    }
    return false;
  };
  const isRegClan = T => { const r = DIR && DIR.clans && DIR.clans.find(x => x.t === T); return !!(r && r.reg && !r.bot) ? r : null; };
  const lockedClan = (r, T) => `<div class="page-title"><h1 class="lgh">${logoImg(r.b, 40)}<span>${E(r.n)}</span> ${flagImg(r.cc)}</h1></div>
    <div class="list" style="padding:14px"><p>🔒 <b>Clan details are private.</b></p><p class="note">Only the admins, this clan's captain / vice captain and the members they approved can open the clan details. Members who left the clan lose access. The clan still appears in the rank lists.</p>${SO().user && SO().user() ? "" : `<div class="actions"><button class="btn" type="button" id="soc-in" onclick="X.social&&X.social.signIn()">Sign in with Google</button></div>`}</div><p><a class="btn ghost sm" href="#teams">Back to the Clans list</a></p>`;
  const baseClan2 = X.views.clan;
  X.views.clan = tag => {
    const T = "#" + String(tag).toUpperCase(), r = DIR && DIR.clans && DIR.clans.find(x => x.t === T);
    const g = isRegClan(T); if (g && !canSeeClan(T)) return lockedClan(g, T);
    const h = baseClan2 ? baseClan2(tag) : "";
    return /^#BOT/.test(T) && h && !/Clan not found|id="botprof"/.test(h) ? h + botProfile(T) : h;
  };
  if (SO().onAuth) SO().onAuth(() => { try { if (/^#?clan-/.test(location.hash)) render(); } catch (e) { } });

  /* ---------- Members page with no war stats yet: the roster of the clans (bot clans only for the admin), best town hall first ---------- */
  X.playersFill = h => {
    const mark = `<div class="list"><div class="empty">Member stats appear after the first war is read from the API.</div></div>`;
    if (!h.includes(mark) || !CJ || !CJ.clans) return h;
    const isA = role() === "admin", rows = [];
    Object.entries(CJ.clans).forEach(([k, c]) => { (c.members || []).forEach(m => rows.push({ m, c })); });
    if (!rows.length) return h;
    rows.sort((a, b) => (b.m.th || 0) - (a.m.th || 0) || (b.m.xp || 0) - (a.m.xp || 0) || String(a.m.n).localeCompare(String(b.m.n)));
    const top = rows.slice(0, 100);
    return h.replace(mark, `<p class="note">War stats (stars, 3★, average) fill in after the first war. Until then this is the member roster, best town hall first.</p><div class="mlist">${top.map((x, i) => `<a class="mrow" href="#p-${E(String(x.m.t).replace("#", ""))}"><b style="min-width:26px">${i + 1}</b>${X.avatar ? X.avatar(x.m.t, 30) : ""}<span>${E(x.m.n)} <small>${E(x.c.name)}</small></span><em class="rl">${ROLE[x.m.r] || "Member"}</em><small>${X.thImg ? X.thImg(x.m.th, 18) : ""}TH${x.m.th || "?"}</small></a>`).join("")}</div>${rows.length > 100 ? `<p class="note">Showing the top 100 of ${rows.length} members.</p>` : ""}`);
  };

  /* ---------- a member page for members without war data (a clan member who has not played yet) ---------- */
  const basePlayer = X.views.player;
  X.views.player = tag => {
    const T = "#" + String(tag).replace(/^#/, "").toUpperCase();
    if (/^#BOT/.test(T)) {
      const bp = botPlayer(T), h0 = basePlayer ? basePlayer(tag) : "";
      if (bp === "loading") return /Member not found/.test(h0) ? `<div class="page-title"><h1>Loading…</h1></div>` : h0;
      if (bp) return /Member not found/.test(h0) ? bp.page : h0.replace(/(<\/p><\/div>)/, "$1" + bp.body.replace(/\$/g, "$$$$"));
    }
    const h = basePlayer ? basePlayer(tag) : "";
    if (!/Member not found/.test(h)) return h;
    let hit = null;
    if (CJ && CJ.clans) for (const [ck, c] of Object.entries(CJ.clans)) { const m = (c.members || []).find(x => String(x.t).toUpperCase() === T); if (m) { hit = { m, c, ck }; break; } }
    if (!hit) return h;
    const { m, c, ck } = hit, RN = { leader: "Leader", coLeader: "Co-leader", admin: "Elder", member: "Member" };
    return `<div class="page-title"><h1 class="lgh">${X.avatar ? X.avatar(T, 64) : ""}<span>${E(m.n)}</span></h1><p>${E(T)} ${/^#BOT/.test(T) && role() === "admin" ? `<span class="chip bot">BOT</span>` : ""}</p></div>
      <div class="grid">${X.card("Town Hall", (X.thImg ? X.thImg(m.th, 26) : "") + " TH" + (m.th || "?"))}${X.card("Clan role", RN[m.r] || "Member")}${X.card("XP level", m.xp || "–")}</div>
      <p><a href="#clan-${E(ck)}"><b>${E(c.name)}</b></a> ${flagImg(c.cc)} ${showTag() ? `<small class="note">${E("#" + ck)}</small>` : ""}</p>
      <div class="list"><div class="empty">No war stats yet. They appear after this member's first war in a tournament.</div></div>
      <p><a class="btn ghost sm" href="#clan-${E(ck)}">Back to the clan</a></p>`;
  };

  /* ---------- players on a clan page: the captain and vice captains show their site role instead of leader / co-leader ---------- */
  async function roleFix() {
    const m = /^#clan-(\w+)$/.exec(location.hash); if (!m) return;
    const tag = "#" + m[1].toUpperCase(), r = DIR && DIR.clans.find(x => x.t === tag);
    if (!r || !r.reg || !cfgOn()) return;
    if (SO().boot) await SO().boot();
    const c = await clanDoc(tag); if (!c) return;
    const lab = pt => c.captain && c.captain.playerTag === pt ? "Captain" : (c.vices || []).some(v => v.playerTag === pt) ? "Vice captain" : "";
    document.querySelectorAll("[data-pt]").forEach(el => {
      const l = lab(el.dataset.pt); if (!l) return;
      const s = el.querySelector(".rl, small"); if (s) { s.textContent = el.classList.contains("ld") && showTag() ? l + " · " + el.dataset.pt : l; s.classList.add("rl-site"); }
      if (!el.dataset.mk) {
        el.dataset.mk = "1"; const mk = l === "Captain" ? " ©" : " (VC)";
        const nmEl = el.querySelector(":scope > span"); if (nmEl) nmEl.textContent += mk;
        else if (el.firstChild && el.firstChild.nodeType === 3) el.firstChild.nodeValue = el.firstChild.nodeValue.replace(/\s+$/, "") + mk + " ";
      }
    });
  }

  /* ---------- clan tags and player tags are shown to the admin only: everybody else gets them removed from the text (the #clan-TAG address stays) ---------- */
  const TAGRE = /#(?:(?=[0-9]*[PYLQGRJCUV])[0289PYLQGRJCUV]{4,12}|BOT[0-9A-Z]{3,12})\b/g;
  function scrub() {
    if (showTag()) return;
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, { acceptNode: n => { const p = n.parentNode; return !p || /^(SCRIPT|STYLE|TEXTAREA|INPUT)$/.test(p.nodeName) || (p.closest && p.closest("[data-keeptag],#hub-msg,.msg-ex")) || !n.nodeValue.includes("#") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT; } });
    const list = []; while (w.nextNode()) list.push(w.currentNode);
    list.forEach(n => { const v = n.nodeValue.replace(TAGRE, ""); if (v !== n.nodeValue) n.nodeValue = v.replace(/\s+·\s*$/, "").replace(/\(\s*\)/g, ""); });
    document.querySelectorAll("[title*='#'],[aria-label*='#']").forEach(el => ["title", "aria-label"].forEach(a => { const v = el.getAttribute(a); if (v && TAGRE.test(v)) el.setAttribute(a, v.replace(TAGRE, "")); TAGRE.lastIndex = 0; }));
  }
  let scT = 0; new MutationObserver(() => { clearTimeout(scT); scT = setTimeout(scrub, 120); }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });

  /* ---------- chat alerts: a dot on the Chat menu, a notification when the tab is in the background ---------- */
  const unread = {}; let watching = "", unsub = [];
  const prevBadge = X.badge;
  X.badge = k => (k === "chat" && Object.values(unread).some(Boolean) ? ` <span class="ndot" title="New chat messages"></span>` : "") + (prevBadge ? prevBadge(k) || "" : "");
  function startWatch() {
    const u = USER(), db = DB(); if (!u || !db) return;
    const me = ME() || {}, rooms = ["general", "help", ...(me.clan ? ["c_" + key(me.clan)] : [])], sig = u.uid + rooms.join();
    if (watching === sig) return; unsub.forEach(f => { try { f(); } catch (e) { } }); unsub = []; watching = sig;
    rooms.forEach(room => {
      let first = true;
      unsub.push(db.collection("rooms").doc(room).collection("messages").orderBy("createdAt", "desc").limit(1).onSnapshot(s => {
        const d = s.docs[0] && s.docs[0].data(); if (!d || !d.createdAt) { first = false; return; }
        const t = d.createdAt.seconds, seen = +lget("msk_seen_" + room) || 0, mine = d.uid === u.uid;
        if (location.hash === "#chat" && !document.hidden) { lset("msk_seen_" + room, String(t)); if (unread[room]) { unread[room] = 0; rerender(); } first = false; return; }
        if (!mine && t > seen) {
          const was = unread[room]; unread[room] = 1;
          if (!first) {
            try { if (document.hidden && "Notification" in window && Notification.permission === "granted") new Notification("MSK chat · " + (room === "general" ? "General" : room === "help" ? "Help" : "Clan"), { body: d.name + ": " + d.text, icon: "img/icon-192.png" }); else if (typeof toast === "function") toast("💬 " + d.name + ": " + String(d.text).slice(0, 60)); } catch (e) { }
          }
          if (!was) rerender();
        }
        first = false;
      }, () => { }));
    });
  }
  document.addEventListener("click", e => { if (e.target.closest("#nt-on") && "Notification" in window) Notification.requestPermission().then(() => rerender()); });

  /* "Report a problem" and "Register a clan" stay on the site: report opens the Help chat with the page already typed in */
  function fillReport() {
    const txt = lget("msk_report"); if (!txt) return; let n = 0;
    const t = setInterval(() => {
      if (++n > 40) return clearInterval(t);
      const hb = q('[data-room="help"]'); if (hb && !hb.classList.contains("on")) { hb.click(); return; }
      const inp = q("#ch-text"); if (inp) { inp.value = txt; inp.focus(); lset("msk_report", ""); clearInterval(t); }
    }, 200);
  }
  const after0 = X.after;
  X.after = () => {
    try { if (after0) after0(); } catch (e) { console.error(e); }
    try {
      paintDir(); roleFix();
      if (location.hash === "#chat") {
        fillReport();
        const b = q("#soc");
        if (b && !q("#nt-bar") && "Notification" in window && Notification.permission === "default") b.insertAdjacentHTML("beforebegin", `<div class="ntbar" id="nt-bar">🔔 Get a notification when someone writes in the chat. <button class="btn sm" id="nt-on" type="button">Turn on</button></div>`);
        ["general", "help", ...((ME() || {}).clan ? ["c_" + key(ME().clan)] : [])].forEach(r => lset("msk_seen_" + r, String(Math.floor(Date.now() / 1000) + 5)));
        if (Object.values(unread).some(Boolean)) { Object.keys(unread).forEach(k => unread[k] = 0); setTimeout(rerender, 0); }
      }
    } catch (e) { console.error(e); }
  };
  if (X.verifyLead === undefined) setTimeout(() => { }, 0);
})();
