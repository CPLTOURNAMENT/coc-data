/* mcnav.js: grouped My clan navigation (main tabs + sub-tabs) and the new War / CWL / Players / Members / Vote pages.
   Data: warplan.json, warlog.json, roster.json, profiles.json (all written by the existing sync jobs). */
(function () {
  "use strict";
  const X = window.X = window.X || { views: {} }; X.views = X.views || {};
  const E = v => String(v == null ? "" : v).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const NAV = [
    ["Overview", [["myclan", "Overview"]]],
    ["War", [["warplan", "War plan"], ["warlog", "War logs"], ["warroom", "War room"], ["warpredict", "Prediction"], ["warstrategy", "Strategies"]]],
    ["CWL", [["cwlplan", "CWL plan"], ["cwllogs", "CWL logs"], ["cwlroom", "CWL room"], ["cwlbonus", "CWL bonus"], ["cwlpredict", "Prediction"], ["cwlstrategy", "Strategies"], ["heroplanner", "Readiness"]]],
    ["Chat", [["chat", "Chat"]]],
    ["Vote", [["vote", "Vote"]]],
    ["Clan games", [["speedrun", "Clan games"]]],
    ["Capital raids", [["raids", "Capital raids"]]],
    ["Donations & activity", [["activity", "Donations & activity"]]],
    ["Players", [["ranks", "Performance points"], ["profile", "Profiles"]]],
    ["Clan members", [["members", "Clan members"]]],
    ["Clan family", [["alliance", "Clan family"]]],
    ["Clan hub", [["clanhub", "Clan hub"], ["register", "Register your clan"]]],
    ["My profile", [["account", "My profile"]]]
  ];
  const NEW = ["warpredict", "warstrategy", "cwlplan", "cwllogs", "cwlroom", "cwlpredict", "cwlstrategy", "vote", "ranks", "members", "chat"];
  X.hiddenPages = (X.hiddenPages || []).concat(NEW);

  X.mcNav = (k, staff, signed) => {
    const ok = h => h !== "register" || staff || !signed;
    const groups = NAV.map(([n, l]) => [n, l.filter(x => ok(x[0]))]);
    const cur = groups.find(g => g[1].some(x => x[0] === k)) || groups[0];
    const a = (h, n, on) => `<a href="#${h}"${on ? ' class="on" aria-current="page"' : ""} style="white-space:nowrap">${n}</a>`;
    const row = s => `<div style="display:flex;gap:14px;overflow-x:auto;scrollbar-width:none;padding:2px 0">${s}</div>`;
    const tb = document.getElementById("mc-tabs");
    if (tb) {
      tb.style.display = "block";
      tb.innerHTML = row(groups.map(g => a(g[1][0][0], g[0], g === cur)).join("")) + (cur[1].length > 1 ? row(cur[1].map(x => a(x[0], x[1], x[0] === k)).join("")) : "");
      tb.querySelectorAll(".on").forEach(el => { el.parentNode.scrollLeft = el.offsetLeft - el.parentNode.offsetLeft - 40; });
    }
    const top = document.getElementById("mc-nav"); if (top) top.innerHTML = "";
    const side = document.getElementById("wc-ev-nav"); if (side) side.innerHTML = groups.map(g => a(g[1][0][0], g[0], g === cur)).join("");
    const more = document.getElementById("wc-side-nav"), mk = document.getElementById("wc-more-k"); if (more) more.hidden = true; if (mk) mk.hidden = true;
    const t = cur[1].find(x => x[0] === k); if (t) document.title = t[1] + " · MSK My clan";
  };

  const D = {}, redraw = () => { if (NEW.includes(location.hash.slice(1))) try { render(); } catch (e) { } };
  ["warplan", "warlog", "roster", "profiles"].forEach(f => fetch(f + ".json?t=" + Date.now()).then(r => r.ok ? r.json() : {}).catch(() => ({})).then(j => { D[f] = j; if (f !== "chat") redraw(); }));

  const page = (t, p, body) => `<div class="page-title"><h1>${t}</h1><p>${p}</p></div>${body}`;
  const empty = m => `<div class="list"><div class="empty">${m}</div></div>`;
  const rows = a => `<div class="list">${a.map(([l, r]) => `<div class="sc-ev"><span style="flex:1">${l}</span><b>${r}</b></div>`).join("")}</div>`;
  const sec = (h, b) => `<section><h2>${h}</h2>${b}</section>`;
  const wars = cwl => X.clanScopeBy((D.warplan || {}).wars || [], w => w.ct).filter(w => !!w.cwl === cwl);
  const clans = () => { const c = (D.roster || {}).clans || {}; const ct = myCt(), own = "#" + ct;  // own clan only, staff too
    if (!ct) return [];
    if (c[own]) return [[own, c[own]]];
    if (P.ct !== ct) loadPrivate(ct);
    return P.doc ? [[own, { name: P.doc.name, players: Object.fromEntries((P.doc.members || []).map(m => [m.t, { n: m.n, h: m.h, role: m.r, active: m.a !== false }])) }]] : []; };
  /* real clans that are not in roster.json: the private member list, Firestore clanPrivate/<TAG> */
  const P = { ct: "", doc: null, done: false };
  async function loadPrivate(ct) {
    Object.assign(P, { ct, doc: null, done: false });
    try { const s = await so().db().collection("clanPrivate").doc(ct).get(); P.doc = s.exists ? s.data() : null; } catch (e) { }
    P.done = true; redraw();
  }
  /* say why the list is empty */
  const why = () => {
    const s = so();
    if (s.ready && !s.ready()) { s.boot && s.boot(); return "Loading your account…"; }
    if (!(s.user && s.user())) return "Sign in to see your clan.";
    if (!myCt()) return 'Your account is not linked to a clan yet. <a href="#account">Open My profile</a> or ask your captain to approve you.';
    return P.done ? "Your clan's member list is not published yet." : "Loading your clan…";
  };

  /* Auto attack plan: strongest attacker first, each takes the highest free base at or below their Town Hall. */
  function plan(w) {
    const free = w.enemy.bases.filter(b => b.s < 3).sort((a, b) => b.th - a.th || a.pos - b.pos);
    return w.ours.filter(m => m.atk.length < w.apm).sort((a, b) => b.th - a.th || a.pos - b.pos).map(m => {
      if (!free.length) return [E(m.n), "No open base"];
      let i = free.findIndex(b => b.th <= m.th); if (i < 0) i = free.length - 1;
      const b = free.splice(i, 1)[0], d = m.th - b.th;
      return [`${E(m.n)} <small>TH${m.th}</small>`, `#${b.pos} TH${b.th} · ${d > 0 ? "go for 3★" : d === 0 ? "safe 2★, try 3★" : "take 2★"}`];
    });
  }
  const strategy = (cwl, t) => () => !D.warplan ? page(t, "", empty("Loading…")) : page(t, "Suggested targets from Town Hall levels and the stars already taken. Leaders can change them in the war plan.",
    wars(cwl).filter(w => w.state !== "warEnded").map(w => sec(`${E(w.clan)} vs ${E(w.enemy.name)}`, rows(plan(w)))).join("") || empty("No open war right now."));

  /* Rough estimate: Town Hall totals of the two line-ups only. */
  const predict = (cwl, t) => () => !D.warplan ? page(t, "", empty("Loading…")) : page(t, "A rough estimate from Town Hall levels only. It does not know hero levels or player skill.",
    wars(cwl).map(w => {
      const avg = a => a.reduce((s, x) => s + x.th, 0) / (a.length || 1), diff = avg(w.ours) - avg(w.enemy.bases);
      const p = Math.round(Math.max(10, Math.min(90, 50 + diff * 25)));
      return sec(`${E(w.clan)} vs ${E(w.enemy.name)}`, rows([["Win chance", p + "%"], ["Our average TH", avg(w.ours).toFixed(1)], ["Enemy average TH", avg(w.enemy.bases).toFixed(1)]]));
    }).join("") || empty("No war to predict right now."));

  X.views.warstrategy = strategy(false, "War strategies"); X.views.cwlstrategy = strategy(true, "CWL strategies");
  X.views.warpredict = predict(false, "War prediction"); X.views.cwlpredict = predict(true, "CWL prediction");
  X.views.cwlplan = () => page("CWL plan", "Line-up for this CWL round.", wars(true).map(w => sec(`${E(w.clan)} vs ${E(w.enemy.name)}`,
    rows(w.ours.slice().sort((a, b) => a.pos - b.pos).map(m => [`${m.pos}. ${E(m.n)}`, "TH" + m.th])))).join("") || empty("No CWL round right now.")) + `<p><a class="btn" href="#warplan">Claim targets in the war plan</a></p>`;
  X.views.cwlroom = () => page("CWL room", "Attacks used in the current round.", wars(true).map(w => sec(E(w.clan),
    rows(w.ours.map(m => [E(m.n), `${m.atk.length}/${w.apm}`])))).join("") || empty("No CWL round right now."));

  /* per player totals from profiles.json; kind "cwl" or everything */
  function stats(tag, only) {
    const s = { wars: 0, stars: 0, dest: 0, n: 0, miss: 0 };
    ((((D.profiles || {}).players || {})[tag] || {}).atk || []).filter(w => !only || w.kind === only).forEach(w => {
      s.wars++; s.miss += w.miss || 0; (w.a || []).forEach(a => { s.n++; s.stars += a.s; s.dest += a.d; });
    });
    s.pts = Math.round(s.stars * 10 + s.dest / 10 - s.miss * 10);
    return s;
  }
  const board = only => clans().map(([, c]) => {
    const l = Object.entries(c.players).filter(([, p]) => p.active).map(([t, p]) => [p, stats(t, only)]).filter(x => x[1].wars).sort((a, b) => b[1].pts - a[1].pts);
    return sec(E(c.name), l.length ? rows(l.map(([p, s], i) => [`${i + 1}. ${E(p.n)} <small>${s.stars}★ · ${s.n} attacks · ${s.miss} missed</small>`, s.pts])) : empty("No attacks recorded yet."));
  }).join("") || empty(why());
  X.views.cwllogs = () => page("CWL logs", "CWL attacks recorded for each member.", board("cwl"));
  X.views.ranks = () => page("Players ranks", "Points: 10 per star, plus destruction % ÷ 10, minus 10 per missed attack.",
    `<p><a class="btn ghost sm" href="index.html#cplpoints">CPL</a> <a class="btn ghost sm" href="index.html#trophy">Trophy</a> <a class="btn ghost sm" href="index.html#leagues">Leagues</a></p>` + board());
  X.views.members = () => page("Clan members", "Members of your own clan.", clans().map(([, c]) => {
    const l = Object.values(c.players).filter(p => p.active).sort((a, b) => b.h - a.h);
    return sec(`${E(c.name)} <small>${l.length}</small>`, rows(l.map(p => [`${E(p.n)} <small>${E(p.role)}</small>`, "TH" + p.h])));
  }).join("") || empty(why()));

  /* Vote: one poll per clan, one vote per account (Firestore clanVotes, see firestore.rules) */
  const PICKS = ["In", "Maybe", "Out"];
  let V = null, vk = "", msg = "";
  const so = () => X.social || {}, myCt = () => { const m = (so().me && so().me()) || {}; return String((["captain", "vice"].includes(m.role) ? m.clan : m.chatOk && m.chatClan) || "").replace("#", ""); };
  async function loadVotes(ct) {
    try { V = (await so().db().collection("clanVotes").where("ct", "==", ct).limit(60).get()).docs.map(d => d.data()); }
    catch (e) { V = []; msg = "Could not load the votes."; }
    redraw();
  }
  if (window.X.social && X.social.onAuth) X.social.onAuth(() => { P.ct = ""; redraw(); });  // draw again once sign-in has loaded
  X.views.vote = () => {
    const ct = myCt(), u = so().user && so().user(), head = ["Vote", "Are you in for the next CWL?"];
    if (!u || !ct || !(so().db && so().db())) return page(...head, empty("Sign in as an approved clan member to vote."));
    if (vk !== ct + u.uid) { vk = ct + u.uid; V = null; msg = ""; loadVotes(ct); }
    if (!V) return page(...head, empty("Loading…"));
    const mine = (V.find(v => v.uid === u.uid) || {}).pick;
    return page(...head, `<p>${PICKS.map(p => `<button type="button" class="btn sm${p === mine ? "" : " ghost"}" data-vote="${p}">${p}</button>`).join(" ")}</p>` + rows(PICKS.map(p => [p, V.filter(v => v.pick === p).length])) + `<p class="note">${E(msg)}</p>`);
  };
  document.addEventListener("click", async e => {
    const b = e.target.closest("[data-vote]"); if (!b) return;
    const ct = myCt(), uid = so().user().uid;
    try { await so().db().collection("clanVotes").doc(ct + "_" + uid).set({ ct, uid, pick: b.dataset.vote }); msg = "Vote saved."; }
    catch (err) { msg = "Vote not saved. Publish the new firestore.rules first."; }
    loadVotes(ct);
  });
})();
