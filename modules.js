/* modules.js: #speedrun (Clan Games Speed-Run Leaderboard, clangames.json) and #warroom (Smart War Attack Reminder Bot, war_alerts.json).
   Data files are written by clangames_sync.py and warbot_sync.py. */
(function () {
  "use strict";
  const X = window.X = window.X || { views: {} }; X.views = X.views || {};
  const E = v => String(v == null ? "" : v).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const N = n => Number(n || 0).toLocaleString("en-IN");
  const getJ = u => fetch(u + "?t=" + Date.now(), { cache: "no-store" }).then(r => r.ok ? r.json() : null).catch(() => null);
  let CG, WA, pick = "";
  const redraw = () => { try { render(); } catch (e) { } };
  Promise.all([getJ("clangames.json"), getJ("war_alerts.json")]).then(([a, b]) => { CG = a || {}; WA = b || {}; redraw(); banner(); });
  const dur = s => { s = Math.max(0, Math.round(s)); return Math.floor(s / 3600) + "h " + String(Math.floor(s % 3600 / 60)).padStart(2, "0") + "m"; };
  const ago = t => new Date(t * 1000).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" }) + " UTC";

  /* ---------- #speedrun ---------- */
  function badges(p, i, C, goal) {
    const b = [];
    if (p.rank === 1) b.push("🥇 Flash King");
    else if (p.rank === 2 || p.rank === 3) b.push("🥈 Speed Runner");
    if (p.done && CG.start && (Date.parse(p.done) - Date.parse(CG.start)) < 864e5) b.push("⚡ Day-1 Finisher");
    if (p.e >= CG.maxp) b.push("✅ Max Contributor");
    if (p.e > 0 && p.e <= 100 && C.total >= goal) b.push("⚠️ Moocher alert");
    return b;
  }
  X.views.speedrun = () => {
    if (!CG) return `<div class="page-title"><h1>Clan Games speed-run</h1></div><div class="empty">Loading…</div>`;
    const tags = X.clanScope(Object.keys(CG.clans || {}));
    if (!tags.length) return `<div class="page-title"><h1>Clan Games speed-run</h1><p>Clan Games run from the 22nd to the 28th each month.</p></div><div class="empty">No data yet. It appears when the first Clan Games sync has run (clangames_sync.py).</div>`;
    if (!tags.includes(pick)) pick = tags[0];
    const C = CG.clans[pick], goal = CG.goal || 50000, max = CG.maxp || 4000, P = Object.entries(C.players).map(([t, p]) => Object.assign({ t }, p));
    const pct = Math.min(100, Math.round(100 * C.total / goal)), by = P.slice().sort((a, b) => (a.rank || 99) - (b.rank || 99) || b.e - a.e);
    const feed = P.filter(p => p.done).sort((a, b) => a.done < b.done ? 1 : -1).slice(0, 8);
    const hist = {}; Object.values(CG.history || {}).forEach(s => ((s[pick] || {}).done || []).forEach(n => hist[n] = (hist[n] || 0) + 1));
    const seasons = Object.keys(CG.history || {}).length;
    return `<div class="page-title"><h1>Clan Games speed-run</h1><p>Season ${E(CG.season)}. Points ${E(CG.phase === "before" ? "start counting when the games begin" : "update every few minutes")}.</p></div>
    <section><div class="controls"><select id="sr-clan">${tags.map(t => `<option value="${E(t)}" ${t === pick ? "selected" : ""}>${E(CG.clans[t].name)}</option>`).join("")}</select></div>
      <div class="list" style="padding:14px"><b>${N(C.total)} / ${N(goal)} points</b> <small>(${N(Math.max(0, goal - C.total))} to go)</small><div class="sc-bar" style="grid-template-columns:1fr"><i style="width:${pct}%"></i></div></div></section>
    <section><h2>Live race feed</h2><div class="list">${feed.map(p => `<div class="sc-ev"><b>${E(p.n)}</b><span>hit ${N(max)} points ${CG.start ? "in " + dur((Date.parse(p.done) - Date.parse(CG.start)) / 1000) : ""}</span></div>`).join("") || `<div class="empty">Nobody has reached ${N(max)} yet.</div>`}</div></section>
    <section><h2>Leaderboard</h2><div class="list">${by.map(p => `<div class="sc-ev"><b>${p.rank ? "#" + p.rank : "-"}</b><span style="flex:1">${E(p.n)} ${badges(p, 0, C, goal).map(x => `<small class="sc-tag">${x}</small>`).join(" ")}</span><span>${N(p.e)}/${N(max)}</span></div>`).join("")}</div></section>
    <section><h2>Consistency <small>${seasons ? "last " + seasons + " seasons" : "builds up after the first season"}</small></h2><div class="list">${Object.entries(hist).sort((a, b) => b[1] - a[1]).slice(0, 10).map(([n, c]) => `<div class="sc-ev"><b>${c}/${seasons}</b><span>${E(n)}</span></div>`).join("") || `<div class="empty">No finished season yet.</div>`}</div></section>`;
  };
  document.addEventListener("change", e => { if (e.target.id === "sr-clan") { pick = e.target.value; redraw(); } });

  /* ---------- #warroom ---------- */
  const SN = { 1: "Gentle", 2: "Urgent", 3: "Critical" };
  X.views.warroom = () => {
    if (!WA) return `<div class="page-title"><h1>War room</h1></div><div class="empty">Loading…</div>`;
    const now = Date.now() / 1000, wars = X.clanScopeBy(WA.wars || [], w => w.tag).filter(w => w.end > now), repo = (window.TCPL || {}).repo;
    return `<div class="page-title"><h1>War room</h1><p>Attack reminders go out 6, 3 and 1 hour before a war ends.</p></div>
    <section><h2>Wars in progress</h2>${wars.map(w => `<div class="list wr wr${w.stage}"><div class="sc-ev"><b>${E(w.clan)}</b><span style="flex:1">${w.cwl ? "CWL" : "War"} · ${dur(w.end - now)} left · ${SN[w.stage] || "On track"}</span></div>
      <div style="padding:8px 14px">${w.miss.length ? w.miss.map(m => `<span class="sc-tag">${E(m.n)} ${m.used}/${w.apm}</span>`).join(" ") : "Everybody has attacked."}</div></div>`).join("") || `<div class="empty">No war in progress.</div>`}</section>
    <section><h2>Alerts sent</h2><div class="list">${X.clanScopeBy(WA.log || [], l => l.ct).slice(0, 10).map(l => `<div class="sc-ev"><b>${ago(l.t)}</b><span>${E(l.clan)}: ${SN[l.stage]} reminder, ${l.n} players</span></div>`).join("") || `<div class="empty">None yet.</div>`}</div></section>
    <section><h2>Missed attacks</h2><div class="list">${X.clanScopeBy(WA.missed || [], m => m.ct).slice(0, 25).map(m => `<div class="sc-ev"><b>${ago(m.t)}</b><span>${E(m.n)} (${E(m.clan)}) missed ${m.missed}${m.cwl ? " · CWL" : ""}</span></div>`).join("") || `<div class="empty">Nobody has missed an attack.</div>`}</div></section>
    <section><h2>For leaders</h2><div class="list" style="padding:14px"><p>Quiet hours, per-clan webhooks and Discord IDs are set in <code>warbot_settings.json</code>.</p>${repo ? `<p><a class="btn" target="_blank" rel="noopener" href="https://github.com/${E(repo)}/actions/workflows/warbot.yml">Send a reminder now</a></p>` : ""}</div></section>`;
  };
  /* the orange "players still have attacks" bar at the top of every page is switched off; the same info stays on the War room page (#warroom) */
  function banner() { const b = document.getElementById("wr-banner"); if (b) b.remove(); }
  setInterval(banner, 30000);
})();
