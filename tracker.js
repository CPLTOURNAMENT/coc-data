/* tracker.js: four clan-management pages for the TCPL site.
   #activity  Donation ratio + inactivity alerts      (activity.json)
   #raids     Clan Capital Raid weekend tracker       (raid.json)
   #cwlbonus  Smart CWL bonus distributor             (cwl.json)
   #profile   Player profile + achievement badges     (profiles.json, Firestore 5v5 data)
   Data files are written by tracker_sync.py (.github/workflows/tracker.yml). */
(function () {
  "use strict";
  const X = window.X = window.X || { views: {} }; X.views = X.views || {};
  const E = v => String(v == null ? "" : v).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const N = n => Number(n || 0).toLocaleString("en-IN");
  const norm = t => "#" + String(t || "").trim().toUpperCase().replace(/^#/, "").replace(/O/g, "0");
  const DAY = 864e5, NOW = () => Date.now();
  const ls = (k, v) => { try { if (v === undefined) return JSON.parse(localStorage.getItem(k)); localStorage.setItem(k, JSON.stringify(v)); } catch (e) { } };
  const soc = () => X.social || {}, me = () => (soc().me && soc().me()) || {};
  const getJ = u => fetch(u + "?t=" + Date.now(), { cache: "no-store" }).then(r => r.ok ? r.json() : null).catch(() => null);
  const D = { act: { clans: {} }, raid: { clans: {} }, cwl: { clans: {} }, prof: { players: {} }, ok: false };
  const ST = { clan: ls("tk_clan") || "", raidSeason: -1, actFilter: "all", actSort: "last", q: "", cwlN: 10, cwlM: 100, cwlMode: "prop", cwlLead: true, demo: false, open: null };
  const rr = () => { try { if (/^(activity|raids|cwlbonus|profile)/.test(location.hash.replace(/^#/, ""))) render(); } catch (e) { } };
  Promise.all([getJ("activity.json"), getJ("raid.json"), getJ("cwl.json"), getJ("profiles.json")]).then(([a, r, c, p]) => {
    D.act = a || D.act; D.raid = r || D.raid; D.cwl = c || D.cwl; D.prof = p || D.prof; D.ok = true; rr();
  });

  /* ---------------------------------------------------------------- shared helpers */
  const allTags = () => [...new Set([...Object.keys(D.act.clans || {}), ...Object.keys(D.raid.clans || {}), ...Object.keys(D.cwl.clans || {})])];
  // the clan trackers show only the signed-in person's own registered clan (admins and co-admins see every clan)
  const mineTag = () => { const m = me(); return norm(["captain", "vice"].includes(m.role) ? m.clan : (m.chatOk ? m.chatClan : "")); };
  const clanTags = () => { const a = allTags(); try { if (X.staff && X.staff()) return a; } catch (e) { } const t = mineTag(); return t ? a.filter(x => x === t) : []; };
  const clanName = t => ((D.act.clans || {})[t] || {}).name || ((D.raid.clans || {})[t] || {}).name || t;
  const curClan = () => { const L = clanTags(), mine = norm(me().clan); if (L.includes(ST.clan)) return ST.clan; return L.includes(mine) ? mine : L[0] || ""; };
  const isLead = c => { try { return !!(X.staff && X.staff()) || (["captain", "vice"].includes(me().role) && norm(me().clan) === c); } catch (e) { return false; } };
  const ago = ts => { if (!ts) return "never"; const m = Math.max(0, NOW() - ts * 1000), h = Math.floor(m / 36e5); return h < 1 ? Math.max(1, Math.floor(m / 6e4)) + " min ago" : h < 48 ? h + " h ago" : Math.floor(h / 24) + " days ago"; };
  const upd = () => D.ok ? "" : `<p class="note">Loading data…</p>`;
  const stamp = j => j && j.updated ? `<span class="note tk-up">Updated ${E(ago(Date.parse(j.updated) / 1000))}</span>` : `<span class="note tk-up">Waiting for the first sync (GitHub Actions: Update trackers)</span>`;
  const clanPick = (L, c) => L.length > 1 ? `<label class="tk-pick">Clan <select id="tk-clan">${L.map(t => `<option value="${E(t)}" ${t === c ? "selected" : ""}>${E(clanName(t))}</option>`).join("")}</select></label>` : "";
  const empty = (t, s) => `<div class="page-title"><h1>${t}</h1></div><div class="list"><div class="empty">${s}<br><span class="note">The job fills this page after its first run. Add your clan on the Clan hub, add the COC_API_TOKEN secret, then run <b>Update trackers</b> in GitHub Actions.</span></div></div>`;
  const kpi = a => `<div class="tk-kpi">${a.map(([v, l, c]) => `<div class="${c || ""}"><b>${v}</b><small>${l}</small></div>`).join("")}</div>`;
  const roleN = r => ({ leader: "Leader", coLeader: "Co-leader", admin: "Elder", member: "Member" }[r] || "Member");
  const leaveOf = () => ls("tk_leave") || {};
  const onLeave = t => (leaveOf()[t] || 0) > NOW();

  /* ---------------------------------------------------------------- donation ratio + activity */
  const ratio = m => m.rec ? m.don / m.rec : (m.don > 0 ? 99 : 0);
  const DS = {
    top: ["Top Donor", "tk-g"], bal: ["Balanced", "tk-g"], low: ["Low Donor", "tk-y"], leech: ["Leecher Alert", "tk-r"], none: ["No donations", "tk-n"]
  };
  const dstat = m => { const r = ratio(m); return !m.don && !m.rec ? "none" : (r >= 1.5 || m.don > 5000) ? "top" : r >= .5 ? "bal" : r >= .2 ? "low" : m.rec > 1000 ? "leech" : "low"; };
  const inactDays = (m, c) => { const x = (NOW() - m.last * 1000) / DAY, tr = (NOW() - ((D.act.clans[c] || {}).first || 0) * 1000) / DAY; return { days: Math.floor(x), seen: tr }; };
  const alertOf = (t, m, c) => { if (onLeave(t)) return "leave"; const a = inactDays(m, c); return a.days >= 5 && a.seen >= 5 ? "red" : a.days >= 3 && a.seen >= 3 ? "yellow" : "ok"; };
  const missedMonth = t => { const p = (D.prof.players || {})[t], ym = new Date().toISOString().slice(0, 7); return p ? p.atk.filter(r => r.done && new Date((r.end || 0) * 1000).toISOString().slice(0, 7) === ym).reduce((s, r) => s + r.miss, 0) : 0; };
  const reliability = (t, m, c) => {
    if (!m) return null;
    const d = inactDays(m, c).days, act = d <= 1 ? 100 : d === 2 ? 80 : d === 3 ? 60 : d === 4 ? 40 : 0;
    const war = Math.max(0, 100 - 40 * missedMonth(t)), don = { top: 100, bal: 90, low: 55, leech: 10, none: 60 }[dstat(m)];
    return Math.round(.4 * act + .3 * war + .3 * don);
  };
  const findMember = t => { for (const c of Object.keys(D.act.clans || {})) { const m = D.act.clans[c].members[t]; if (m) return { m, c }; } return null; };
  X.reliability = t => { const f = findMember(norm(t)); return f ? reliability(norm(t), f.m, f.c) : null; };
  X.relChip = t => { const r = X.reliability(t); return r == null ? "" : `<span class="tk-chip ${r >= 75 ? "tk-g" : r >= 45 ? "tk-y" : "tk-r"}" title="Reliability score">⚑ ${r}</span>`; };

  X.views.activity = () => {
    const L = clanTags(), c = curClan(), cl = (D.act.clans || {})[c];
    if (!cl) return empty("Donations &amp; activity", "No clan data yet.");
    const lead = isLead(c), rows = Object.entries(cl.members).map(([t, m]) => ({ t, m, s: dstat(m), r: ratio(m), a: alertOf(t, m, c), d: inactDays(m, c).days }));
    const cnt = k => rows.filter(x => x.s === k).length, red = rows.filter(x => x.a === "red"), yel = rows.filter(x => x.a === "yellow");
    let list = rows.filter(x => ST.actFilter === "all" || (ST.actFilter === "alert" ? (x.a === "red" || x.a === "yellow") : x.s === ST.actFilter));
    if (ST.q) list = list.filter(x => (x.m.n + x.t).toLowerCase().includes(ST.q.toLowerCase()));
    const so = { last: (a, b) => b.d - a.d, don: (a, b) => b.m.don - a.m.don, rec: (a, b) => b.m.rec - a.m.rec, ratio: (a, b) => a.r - b.r, name: (a, b) => a.m.n.localeCompare(b.m.n) }[ST.actSort];
    list.sort(so);
    const flt = [["all", "All"], ["top", "Top"], ["bal", "Balanced"], ["low", "Low"], ["leech", "Leecher"], ["alert", "Alerts"]];
    const al = x => x.a === "red" ? `<span class="tk-chip tk-r">🔴 ${x.d}d inactive</span>` : x.a === "yellow" ? `<span class="tk-chip tk-y">🟡 ${x.d}d inactive</span>` : x.a === "leave" ? `<span class="tk-chip tk-n">🏖 On leave</span>` : `<span class="tk-chip tk-g">● ${x.d < 1 ? "Active today" : x.d + "d ago"}</span>`;
    const row = x => `<div class="tk-row tk-act ${x.a === "red" ? "tk-bad" : x.a === "yellow" ? "tk-warn" : ""}">
      <div class="tk-name"><b>${E(x.m.n)}</b><small>${E(roleN(x.m.r))} · TH${x.m.th || "?"} · ${E(x.t)}</small></div>
      <div class="tk-num"><b>${N(x.m.don)}</b><small>Donated</small></div><div class="tk-num"><b>${N(x.m.rec)}</b><small>Received</small></div>
      <div class="tk-num"><b>${x.r >= 99 ? "∞" : x.r.toFixed(2)}</b><small>Ratio</small></div>
      <div class="tk-st"><span class="tk-chip ${DS[x.s][1]}">${DS[x.s][0]}${x.s === "top" ? " · Generous Giant" : ""}</span>${al(x)}<span class="tk-chip tk-n" title="Reliability score">⚑ ${reliability(x.t, x.m, c)}</span></div>
      ${lead ? `<div class="tk-act-b"><button class="btn ghost sm" data-leave="${E(x.t)}" type="button">${onLeave(x.t) ? "End leave" : "On leave"}</button></div>` : ""}</div>`;
    const archive = Object.entries(D.act.archive || {}).filter(([, v]) => v[c]).sort().reverse().slice(0, 6);
    const arc = archive.map(([k, v]) => { const L2 = Object.values(v[c]).sort((a, b) => b.don - a.don); return `<div class="tk-arc"><b>${E(k.replace("-lm", " (last Monday)"))}</b><span>${N(L2.reduce((s, m) => s + m.don, 0))} donated · ${N(L2.reduce((s, m) => s + m.rec, 0))} received</span><small>Top: ${L2.slice(0, 3).map(m => E(m.n) + " " + N(m.don)).join(" · ") || "-"}</small></div>`; }).join("");
    return `<div class="page-title"><h1>Donations &amp; activity</h1><p>${E(cl.name)} · donation ratio = donated ÷ received. Activity is read from daily changes in donations, trophies, war stars, attack wins and Clan Capital raids.</p></div>
      <div class="tk-bar">${clanPick(L, c)}${stamp(D.act)}</div>
      ${kpi([[rows.length, "Members"], [cnt("top"), "Top donors", "tk-g"], [cnt("leech"), "Leechers", cnt("leech") ? "tk-r" : ""], [yel.length, "Yellow alerts", yel.length ? "tk-y" : ""], [red.length, "Red alerts", red.length ? "tk-r" : ""]])}
      ${lead && (red.length || yel.length) ? `<section><h2>Leader dashboard <small>kick / replace candidates</small></h2><div class="list">${red.map(x => `<div class="tk-cand tk-bad"><b>${E(x.m.n)}</b><span>${x.d} days without any activity · Kick or replace candidate</span></div>`).join("")}${yel.map(x => `<div class="tk-cand tk-warn"><b>${E(x.m.n)}</b><span>${x.d} days inactive · warn before the next war or CWL</span></div>`).join("")}</div>
        <p class="note">Inactive players (5+ days) get an automatic warning when you pick the next war or CWL roster. Press <b>On leave</b> on a member to pause his alerts for 7 days (exams, travel).</p></section>` : (red.length || yel.length) ? `<p class="note">${red.length + yel.length} member(s) are inactive. Alert details are shown to the clan leaders.</p>` : ""}
      <section><h2>Members <small>${list.length}</small></h2>
        <div class="controls tk-f"><input id="tk-q" type="search" placeholder="Search member or #tag" value="${E(ST.q)}"><select id="tk-sort">${[["last", "Longest inactive"], ["don", "Most donated"], ["rec", "Most received"], ["ratio", "Lowest ratio"], ["name", "Name"]].map(([k, n]) => `<option value="${k}" ${ST.actSort === k ? "selected" : ""}>${n}</option>`).join("")}</select></div>
        <div class="tk-chips">${flt.map(([k, n]) => `<button type="button" class="tk-fc ${ST.actFilter === k ? "on" : ""}" data-af="${k}">${n}</button>`).join("")}</div>
        <div class="list tk-list">${list.map(row).join("") || `<div class="empty">No member in this filter.</div>`}</div></section>
      <section><h2>Season archive <small>saved every season reset and every last Monday</small></h2><div class="list" style="padding:6px 14px">${arc || `<div class="empty">The first archive is saved at the next season reset.</div>`}</div></section>
      <section><h2>How it works</h2><ul class="tk-ul"><li><b>Top Donor</b>: ratio 1.5 or more, or over 5,000 donations. <b>Balanced</b>: 0.5 to 1.49. <b>Low Donor</b>: 0.2 to 0.49 (yellow). <b>Leecher</b>: under 0.2 and over 1,000 received (red).</li>
        <li><b>Yellow alert</b>: 3 days without a signal. <b>Red alert</b>: 5 days. Signals: donations changed, trophies changed, war stars up, attack wins up, Clan Capital raid attacks.</li>
        <li><b>Reliability score</b> (⚑) = 40% recent activity + 30% war attacks used + 30% donation balance.</li>
        <li>New clans start counting from the first sync, so alerts begin after 3 days of tracking.</li></ul></section>`;
  };

  /* ---------------------------------------------------------------- capital raids */
  const rseasons = c => ((D.raid.clans || {})[c] || {}).seasons || [];
  const badgeOf = (c, season) => {
    const out = {};
    (D.prof.players ? Object.entries(D.prof.players) : []).forEach(([t, p]) => Object.entries(p.aw2 || {}).forEach(([id, a]) => {
      if (["raid_mvp", "one_shot", "capital_builder"].includes(a.b) && id.endsWith(":" + season.start)) (out[a.b] = out[a.b] || []).push({ n: p.n, t: a.t });
    }));
    return out;
  };
  X.views.raids = () => {
    const L = clanTags().filter(t => rseasons(t).length), c = L.includes(curClan()) ? curClan() : L[0];
    if (!c) return empty("Capital raid weekend", "No raid weekend data yet.");
    const S = rseasons(c), idx = ST.raidSeason >= 0 && ST.raidSeason < S.length ? ST.raidSeason : S.length - 1, s = S[idx], lead = isLead(c);
    const cn = (D.raid.clans[c] || {}).name || clanName(c), act = ((D.act.clans || {})[c] || {}).members || {};
    const byTag = {}; s.members.forEach(m => byTag[m.t] = m);
    const all = s.members.slice();
    if (s.state === "ongoing") Object.entries(act).forEach(([t, m]) => { if (!byTag[t]) all.push({ t, n: m.n, at: 0, lim: 6, loot: 0 }); });
    const done = all.filter(m => m.at >= m.lim && m.lim > 0), prog = all.filter(m => m.at > 0 && m.at < m.lim), none = all.filter(m => m.at === 0);
    const board = all.slice().sort((a, b) => b.loot - a.loot || (b.at ? b.loot / b.at : 0) - (a.at ? a.loot / a.at : 0));
    const avg = m => m.at ? Math.round(m.loot / m.at) : 0, mx = Math.max(1, ...board.map(m => m.loot));
    const left = s.state === "ongoing" && s.end ? Math.max(0, s.end * 1000 - NOW()) : 0, hrs = Math.floor(left / 36e5);
    const bd = badgeOf(c, s), BN = { raid_mvp: ["🏆 Raid MVP", "Top Capital Gold this weekend"], one_shot: ["🎯 One-Shot King", "All 6 attacks, 4,500+ Capital Gold per attack"], capital_builder: ["🏗 Capital Builder", "4 weekends in a row, every attack used"] };
    const trend = S.slice(-8), tmax = Math.max(1, ...trend.map(x => x.loot)), tav = Math.max(1, ...trend.map(x => x.attacks ? x.loot / x.attacks : 0));
    const W = 560, H = 150, bw = W / trend.length;
    const svg = `<svg viewBox="0 0 ${W} ${H + 24}" class="tk-svg" role="img" aria-label="Capital Gold trend">${trend.map((x, i) => { const h = Math.round(x.loot / tmax * H); return `<rect x="${i * bw + 10}" y="${H - h}" width="${bw - 20}" height="${h}" rx="6" class="${S.indexOf(x) === idx ? "tk-bar-on" : "tk-bar-off"}"/><text x="${i * bw + bw / 2}" y="${H + 16}" text-anchor="middle">${new Date(x.start * 1000).toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: "UTC" })}</text><text x="${i * bw + bw / 2}" y="${Math.max(12, H - h - 4)}" text-anchor="middle" class="tk-v">${N(x.loot)}</text>`; }).join("")}
      <polyline fill="none" class="tk-line" points="${trend.map((x, i) => `${i * bw + bw / 2},${H - Math.round((x.attacks ? x.loot / x.attacks : 0) / tav * (H - 20))}`).join(" ")}"/></svg>`;
    const sec = (title, arr, cls) => `<div class="tk-st3 ${cls}"><b>${title} <em>${arr.length}</em></b><span>${arr.map(m => E(m.n) + (m.at ? ` ${m.at}/${m.lim}` : "")).join(", ") || "-"}</span></div>`;
    return `<div class="page-title"><h1>Capital raid weekend</h1><p>${E(cn)} · rank by total Capital Gold, ties by average loot per attack.</p></div>
      <div class="tk-bar">${clanPick(L, c)}<label class="tk-pick">Weekend <select id="tk-rs">${S.map((x, i) => `<option value="${i}" ${i === idx ? "selected" : ""}>${new Date(x.start * 1000).toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: "UTC" })} ${x.state === "ongoing" ? "(live)" : ""}</option>`).join("")}</select></label>${stamp(D.raid)}</div>
      ${kpi([[N(s.loot), "Total clan loot"], [N(s.medals), "Raid medals"], [s.districts, "Districts destroyed"], [s.raids, "Raids completed"], [s.state === "ongoing" ? (hrs >= 48 ? Math.floor(hrs / 24) + "d" : hrs + "h") : "Ended", s.state === "ongoing" ? "Time left" : "Status"]])}
      <section><h2>Attack status</h2><div class="tk-st3w">${sec("Completed", done, "tk-g")}${sec("In progress", prog, "tk-y")}${sec("Not started", none, "tk-r")}</div>
        ${s.state === "ongoing" && lead && (prog.length + none.length) ? `<div class="tk-act-row"><button class="btn sm" id="tk-rem" type="button">Copy reminder</button><button class="btn ghost sm" id="tk-hook" type="button">Send to Discord</button><span class="note">${hrs <= 1 ? "Last hour! " : ""}Reminder lists ${prog.length + none.length} member(s) who have attacks left.</span></div>` : ""}</section>
      <section><h2>Leaderboard</h2><div class="list tk-list">${board.map((m, i) => `<div class="tk-row tk-raid"><span class="tk-rk">${i + 1}</span><div class="tk-name"><b>${E(m.n)}</b><small>${m.at}/${m.lim} attacks</small></div><div class="tk-barw"><i style="width:${Math.round(m.loot / mx * 100)}%"></i></div><div class="tk-num"><b>${N(m.loot)}</b><small>Capital Gold</small></div><div class="tk-num"><b>${N(avg(m))}</b><small>Avg / attack</small></div></div>`).join("") || `<div class="empty">No attacks yet.</div>`}</div></section>
      <section><h2>Weekend badges</h2><div class="list" style="padding:6px 14px">${Object.keys(BN).map(k => `<div class="tk-bdg-r"><b>${BN[k][0]}</b><span>${bd[k] ? bd[k].map(x => E(x.n) + " · " + E(x.t)).join("<br>") : `<span class="note">${E(BN[k][1])}${s.state === "ongoing" ? " · decided when the weekend ends" : ""}</span>`}</span></div>`).join("")}</div></section>
      <section><h2>Trend <small>Capital Gold per weekend, line = average per attack</small></h2><div class="list" style="padding:12px">${svg}</div></section>`;
  };

  /* ---------------------------------------------------------------- CWL bonus */
  const demoCwl = () => {
    const names = ["Arun", "Bala", "Cheran", "Deepa", "Elan", "Farook", "Gowtham", "Hari", "Indra", "Jeeva", "Karthi", "Lakshmi", "Mani", "Naveen", "Oviya"];
    let s = 7; const rnd = () => (s = (s * 9301 + 49297) % 233280) / 233280;
    const members = {}; names.forEach((n, i) => { const th = 14 + (i % 4), rounds = []; for (let r = 1; r <= 7; r++) { if (rnd() < .06) { rounds.push({ r, a: [], ended: true }); continue; } const dth = th + Math.floor(rnd() * 4) - 2; rounds.push({ r, a: [{ s: Math.round(rnd() * 3), d: Math.round(40 + rnd() * 60), dth }], ended: true }); } members["#DEMO" + i] = { n: n + " (demo)", th, rounds, miss: rounds.filter(r => !r.a.length).length }; });
    return { season: "demo", state: "ended", rounds: 7, members };
  };
  const cwlOf = c => ST.demo ? demoCwl() : (D.cwl.clans || {})[c];
  const scoreMember = m => {
    let st = 0, ds = 0, up = 0, dip = 0, att = 0;
    m.rounds.forEach(r => r.a.forEach(a => { att++; st += a.s; ds += a.d; if (a.dth && a.dth > m.th && a.s >= 2) up++; if (a.dth && m.th - a.dth >= 2 && a.s > 0) dip++; }));
    const miss = m.miss || 0, total = st * 10 + ds / 10 + up * 15 - dip * 10 - miss * 50;
    return { att, st, ds, up, dip, miss, total: Math.round(total * 10) / 10, parts: { stars: st * 10, dest: Math.round(ds / 10 * 10) / 10, up: up * 15, dip: -dip * 10, miss: -miss * 50 } };
  };
  const cwlRows = c => {
    const w = cwlOf(c); if (!w || !w.members) return null;
    const act = ((D.act.clans || {})[c] || {}).members || {}, ex = ls("tk_cwlx_" + c) || {}, link = ls("tk_link") || {};
    const rows = Object.entries(w.members).map(([t, m]) => ({ t, m, ...scoreMember(m), role: (act[t] || {}).r || "" })).sort((a, b) => b.total - a.total);
    const seen = {};
    rows.forEach(r => {
      const g = link[r.t] || r.t; r.group = g;
      r.out = ST.cwlLead && ["leader", "coLeader"].includes(r.role) ? "Leader / Co-leader excluded" : ex[r.t] ? "Excluded by leader" : onLeave(r.t) ? "On leave" : seen[g] ? "Second account (one bonus per player)" : "";
      if (!r.out) seen[g] = 1;
    });
    const winners = rows.filter(r => !r.out).slice(0, ST.cwlN); winners.forEach(r => r.win = true);
    const M = Math.max(0, +ST.cwlM || 0), tot = winners.reduce((s, r) => s + Math.max(0, r.total), 0);
    if (M && winners.length) {
      if (ST.cwlMode === "equal") winners.forEach((r, i) => r.medals = Math.floor(M / winners.length) + (i < M % winners.length ? 1 : 0));
      else { winners.forEach(r => { const x = tot ? M * Math.max(0, r.total) / tot : M / winners.length; r.medals = Math.floor(x); r.frac = x - r.medals; }); let left = M - winners.reduce((s, r) => s + r.medals, 0); winners.slice().sort((a, b) => b.frac - a.frac).forEach(r => { if (left > 0) { r.medals++; left--; } }); }
    }
    return { w, rows, winners };
  };
  X.views.cwlbonus = () => {
    const L = clanTags(), c = curClan(), R = cwlRows(c), lead = isLead(c) || ST.demo;
    if (!R) return `<div class="page-title"><h1>CWL bonus distributor</h1><p>Fair bonus medals from stars, destruction, uphill attacks and missed attacks.</p></div>
      <div class="tk-bar">${clanPick(L, c)}${stamp(D.cwl)}</div><div class="list"><div class="empty">No Clan War League data yet. It appears once a CWL starts (days 1 to 10 of the month) and the tracker job has run.<br><button class="btn sm" id="tk-demo" type="button" style="margin-top:12px">Preview with demo data</button></div></div>`;
    const { w, rows, winners } = R, mx = Math.max(1, ...rows.map(r => r.total));
    const row = (r, i) => `<div class="tk-row tk-cwl ${r.win ? "tk-win" : ""} ${r.out ? "tk-out" : ""}" data-open="${E(r.t)}">
      <span class="tk-rk">${i + 1}</span><div class="tk-name"><b>${E(r.m.n)}</b><small>TH${r.m.th} · ${r.att} attacks · ${r.st}★ · ${r.ds}%${r.miss ? ` · <em class="neg">${r.miss} missed</em>` : ""}</small></div>
      <div class="tk-barw"><i style="width:${Math.max(2, Math.round(Math.max(0, r.total) / mx * 100))}%"></i></div>
      <div class="tk-num"><b>${r.total}</b><small>Bonus score</small></div>
      <div class="tk-st">${r.win ? `<span class="tk-chip tk-g">✔ Eligible for Bonus${r.medals ? " · " + r.medals + " medals" : ""}</span>` : r.out ? `<span class="tk-chip tk-n">${E(r.out)}</span>` : `<span class="tk-chip tk-n">Below the cut</span>`}</div>
      ${ST.open === r.t ? `<div class="tk-det"><span>Stars +${r.parts.stars}</span><span>Destruction +${r.parts.dest}</span><span>Uphill +${r.parts.up}</span><span>Dip ${r.parts.dip}</span><span>Missed ${r.parts.miss}</span>${lead && !ST.demo ? `<button class="btn ghost sm" data-ex="${E(r.t)}" type="button">${(ls("tk_cwlx_" + c) || {})[r.t] ? "Include again" : "Exclude from bonus"}</button>` : ""}</div>` : ""}</div>`;
    return `<div class="page-title"><h1>CWL bonus distributor</h1><p>${E(clanName(c))} · season ${E(w.season || "?")} · ${w.rounds || 0} rounds${ST.demo ? " · <b>DEMO DATA</b>" : ""}</p></div>
      <div class="tk-bar">${clanPick(L, c)}${stamp(D.cwl)}${ST.demo ? `<button class="btn ghost sm" id="tk-demo-off" type="button">Close demo</button>` : ""}</div>
      ${kpi([[rows.length, "Players"], [winners.length, "Eligible"], [rows.reduce((s, r) => s + r.st, 0), "Total stars"], [rows.reduce((s, r) => s + r.miss, 0), "Missed attacks", rows.some(r => r.miss) ? "tk-r" : ""]])}
      <section><h2>Bonus settings <small>${lead ? "leader controls" : "read only"}</small></h2><div class="list tk-set">
        <label>Winners <input id="cw-n" type="number" min="1" max="50" value="${ST.cwlN}" ${lead ? "" : "disabled"}></label>
        <label>Bonus medals to share <input id="cw-m" type="number" min="0" value="${ST.cwlM}" ${lead ? "" : "disabled"}></label>
        <label>Split <select id="cw-mode" ${lead ? "" : "disabled"}><option value="prop" ${ST.cwlMode === "prop" ? "selected" : ""}>By score</option><option value="equal" ${ST.cwlMode === "equal" ? "selected" : ""}>Equal</option></select></label>
        <label class="tk-chk"><input id="cw-lead" type="checkbox" ${ST.cwlLead ? "checked" : ""} ${lead ? "" : "disabled"}> Exclude Leaders &amp; Co-Leaders from bonus</label>
        ${lead ? `<label class="tk-wide">Mini accounts (one bonus per player). One per line: <code>#MINI = #MAIN</code><textarea id="cw-link" rows="2" placeholder="#2ABC = #9XYZ">${E(Object.entries(ls("tk_link") || {}).map(([a, b]) => a + " = " + b).join("\n"))}</textarea></label>` : ""}
        ${winners.some(r => r.medals) ? `<div class="tk-wide"><button class="btn sm" id="cw-copy" type="button">Copy bonus list</button></div>` : ""}</div></section>
      <section><h2>Ranking <small>tap a player for the breakdown</small></h2><div class="list tk-list">${rows.map(row).join("")}</div></section>
      <section><h2>Public score rules</h2><p class="note" style="margin:0 0 8px">Everyone in the clan can read this. No arguments, the maths is the same for all.</p><div class="tk-formula"><b>Bonus score</b> = (Stars × 10) + (Destruction % ÷ 10) + Uphill bonus − Penalties</div>
        <ul class="tk-ul"><li><b>Uphill bonus</b>: +15 for an attack on a base 1 or more Town Halls higher with 2 or more stars.</li><li><b>Dip penalty</b>: −10 for taking stars from a base 2 or more Town Halls lower.</li><li><b>Missed attack</b>: −50 for each CWL round with no attack.</li><li>Ties are decided by destruction %. Only one bonus per player, even with a main and a mini account.</li></ul></section>`;
  };

  /* ---------------------------------------------------------------- profile + badges */
  const BADGES = [
    { k: "three_star", n: "3-Star Specialist", i: "⭐", d: "Last 5 wars in a row (Regular War or CWL) with every attack at 100% (3 stars)." },
    { k: "war_machine", n: "War Machine", i: "⚙️", d: "No missed attack in any Regular War or CWL this month." },
    { k: "raid_mvp", n: "Raid MVP", i: "🏆", d: "Most Capital Gold of the clan in a raid weekend." },
    { k: "one_shot", n: "One-Shot King", i: "🎯", d: "Used all 6 raid attacks and averaged 4,500+ Capital Gold per attack." },
    { k: "capital_builder", n: "Capital Builder", i: "🏗", d: "Finished all raid attacks 4 weekends in a row and contributes Capital Gold." },
    { k: "speed_runner", n: "Speed Runner", i: "⚡", d: "One of the first 3 in the clan to reach 4,000 Clan Games points in a month." },
    { k: "champ5", n: "5v5 Champion", i: "🥇", d: "Member of the winning squad in an internal 5v5 tournament." }
  ];
  const X2 = { champ: {}, loaded: {} };
  const fsLoad = tag => {
    const d = soc().db && soc().db(); if (!d || X2.loaded[tag]) return; X2.loaded[tag] = 1;
    const ym = new Date().toISOString().slice(0, 7);
    if (!X2.champ.done) { X2.champ.done = 1; getJ("internal_records.json").then(j => { X2.champ.tags = {}; Object.values((j && j.items) || {}).forEach(t => { const sq = t.champion != null && (t.squads || [])[t.champion]; (sq ? sq.m : []).forEach(p => { X2.champ.tags[p.t] = (X2.champ.tags[p.t] || 0) + 1; }); }); rr(); }).catch(() => { }); }
  };
  const badgesFor = (tag, p) => {
    const have = {}, aw = Object.values((p || {}).aw2 || {});
    const cnt = k => aw.filter(a => a.b === k);
    if (p && p.streak3 >= 5) have.three_star = { c: 1, t: "Current streak: " + p.streak3 + " wars" };
    if (p && p.warmachine && p.monthwars) have.war_machine = { c: 1, t: p.monthwars + " wars this month, 0 missed" };
    ["raid_mvp", "one_shot", "capital_builder", "speed_runner"].forEach(k => { const a = cnt(k); if (a.length) have[k] = { c: a.length, t: "Last: " + a[a.length - 1].d + " · " + a[a.length - 1].t }; });
    if ((X2.champ.tags || {})[tag]) have.champ5 = { c: X2.champ.tags[tag], t: "5v5 tournament winner" };
    return have;
  };
  const allPlayers = () => {
    const m = {}; Object.entries(D.prof.players || {}).forEach(([t, p]) => m[t] = { t, n: p.n || t, th: p.th, clan: p.clan || "" });
    Object.values(D.act.clans || {}).forEach(c => Object.entries(c.members).forEach(([t, x]) => { if (!m[t]) m[t] = { t, n: x.n, th: x.th, clan: c.name }; }));
    const all = Object.values(m).sort((a, b) => a.n.localeCompare(b.n));
    if (X.staff && X.staff()) return all;
    const own = new Set(clanTags().flatMap(c => Object.keys(((D.act.clans || {})[c] || {}).members || {})));
    return all.filter(x => own.has(x.t));   // other clans' players stay hidden
  };
  const heroBars = p => (p.heroes || []).map(h => `<div class="pf-h"><span>${E(h.n)}</span><div class="tk-barw"><i style="width:${h.m ? Math.round(h.l / h.m * 100) : 0}%"></i></div><b>${h.l}<small>/${h.m}</small></b></div>`).join("") || `<p class="note">Hero levels appear after the next deep sync.</p>`;
  X.views.profile = tag => {
    const pl = allPlayers();
    if (tag && !(X.staff && X.staff()) && !pl.some(x => x.t.replace("#", "") === String(tag).toUpperCase().replace("#", ""))) return empty("Player profiles", "You can only open players of your own clan.");
    if (!tag) {
      const f = ST.q ? pl.filter(x => (x.n + x.t).toLowerCase().includes(ST.q.toLowerCase())) : pl;
      return `<div class="page-title"><h1>Player profiles</h1><p>Open a member to see Town Hall, heroes, war record and achievement badges.</p></div>
        <div class="tk-bar">${stamp(D.prof)}</div><div class="controls tk-f"><input id="pf-q" type="search" placeholder="Member name or #tag" value="${E(ST.q)}"></div>
        <div class="list tk-list">${f.slice(0, 80).map(x => `<a class="tk-row tk-pl" href="#profile-${E(x.t.slice(1))}"><div class="tk-name"><b>${E(x.n)}</b><small>${E(x.clan)} · ${E(x.t)}</small></div><span class="tk-chip tk-n">TH${x.th || "?"}</span></a>`).join("") || `<div class="empty">${pl.length ? "No member matches." : "No players yet. They appear after the first tracker run."}</div>`}</div>${f.length > 80 ? `<p class="note">Showing 80 of ${f.length}. Type a name to narrow it down.</p>` : ""}
        ${badgeLegend()}`;
    }
    const t = norm(tag), p = (D.prof.players || {})[t], fm = findMember(t);
    if (!p && !fm) return `<div class="page-title"><h1>Player profile</h1></div><div class="list"><div class="empty">${E(t)} is not tracked yet.<br><a href="#profile">Back to all profiles</a></div></div>`;
    fsLoad(t);
    const q = p || {}, m = fm ? fm.m : {}, name = q.n || m.n || t, have = badgesFor(t, q), hc = Object.keys(have).length;
    const rel = fm ? reliability(t, m, fm.c) : null, wl = (q.atk || []).filter(r => r.done), w3 = wl.filter(r => r.a.length && r.a.every(a => a.s === 3)).length;
    return `<div class="page-title"><h1>Player profile</h1><p><a href="#profile">← All profiles</a></p></div>
      <div class="pf-card"><div class="pf-top"><div class="pf-th">TH<b>${q.th || m.th || "?"}</b></div><div><h2>${E(name)}</h2><p class="note">${E(t)} · ${E(roleN(q.role || m.r))}${q.clan || (fm && clanName(fm.c)) ? " · " + E(q.clan || clanName(fm.c)) : ""}</p></div>${rel != null ? `<span class="tk-chip ${rel >= 75 ? "tk-g" : rel >= 45 ? "tk-y" : "tk-r"} pf-rel" title="Reliability score">⚑ ${rel}</span>` : ""}</div>
        ${kpi([[q.xp || "?", "Level"], [N(q.ws), "War stars"], [N(q.tr), "Trophies"], [N(q.aw), "Attack wins"], [hc, "Badges"]])}
        <div class="pf-sub">${E(q.lg || "")}${q.best ? ` · best ${N(q.best)}` : ""} ${q.seen ? "· profile updated " + E(ago(q.seen)) : ""}</div></div>
      <section><h2>Heroes</h2><div class="list" style="padding:12px 14px">${heroBars(q)}</div></section>
      <section><h2>Achievement badges <small>${hc} of ${BADGES.length}</small></h2><div class="pf-bg">${BADGES.map(b => { const h = have[b.k]; return `<div class="pf-b ${h ? "on" : ""}"><span class="pf-i">${h ? b.i : "🔒"}</span><b>${b.n}${h && h.c > 1 ? ` ×${h.c}` : ""}</b><small>${h ? E(h.t) : E(b.d)}</small></div>`; }).join("")}</div></section>
      <section><h2>War record</h2><div class="list" style="padding:12px 14px">${wl.length ? `<p style="margin:0">Last ${wl.length} wars tracked: <b>${w3}</b> perfect (all attacks 3-star), <b>${wl.reduce((s, r) => s + r.miss, 0)}</b> missed attacks. Current 3-star streak: <b>${q.streak3 || 0}</b>.</p>
        <div class="pf-dots">${wl.slice(-20).map(r => { const s = r.a.reduce((x, a) => x + a.s, 0); return `<i class="${!r.a.length ? "m" : r.a.every(a => a.s === 3) ? "p" : s >= r.a.length * 2 ? "g" : "l"}" title="${r.kind.toUpperCase()} · ${s} stars · ${r.miss} missed"></i>`; }).join("")}</div><p class="note">Purple = perfect, green = good, grey = low stars, red = missed.</p>` : `<div class="empty">No wars tracked for this player yet.</div>`}</div></section>
      <section><h2>Share</h2><div class="tk-act-row"><button class="btn sm" id="pf-png" data-t="${E(t)}" type="button">Download card (PNG)</button><button class="btn ghost sm" id="pf-share" data-t="${E(t)}" type="button">Share</button><a class="btn ghost sm" target="_blank" rel="noopener" href="https://wa.me/?text=${encodeURIComponent(name + " on TCPL: " + location.origin + location.pathname + "#profile-" + t.slice(1))}">WhatsApp</a></div><p class="note">Discord: use Share or Download, then paste the picture or the link.</p></section>${badgeLegend(true)}`;
  };
  const badgeLegend = open => `<section><h2>Badges and how to earn them</h2><div class="list" style="padding:6px 14px">${BADGES.map(b => `<div class="tk-bdg-r"><b>${b.i} ${b.n}</b><span class="note">${E(b.d)}</span></div>`).join("")}</div></section>`;

  function cardCanvas(t) {
    const p = (D.prof.players || {})[t] || {}, m = (findMember(t) || {}).m || {}, have = badgesFor(t, p), cv = document.createElement("canvas");
    cv.width = 1080; cv.height = 1350; const g = cv.getContext("2d");
    const gr = g.createLinearGradient(0, 0, 1080, 1350); gr.addColorStop(0, "#0B1B3F"); gr.addColorStop(1, "#1E3A8A"); g.fillStyle = gr; g.fillRect(0, 0, 1080, 1350);
    g.strokeStyle = "#F7C948"; g.lineWidth = 8; g.strokeRect(24, 24, 1032, 1302);
    const tx = (s, x, y, size, col, al, w) => { g.font = (w || "700") + " " + size + "px system-ui,Segoe UI,sans-serif"; g.fillStyle = col || "#fff"; g.textAlign = al || "left"; g.fillText(String(s), x, y); };
    tx("TCPL · PLAYER CARD", 540, 100, 34, "#F7C948", "center");
    tx(p.n || m.n || t, 540, 220, 76, "#fff", "center");
    tx(t + (p.clan ? "  ·  " + p.clan : ""), 540, 275, 32, "#BFD0FF", "center", "500");
    g.fillStyle = "#F7C948"; g.beginPath(); g.arc(540, 420, 90, 0, 7); g.fill(); tx("TH" + (p.th || m.th || "?"), 540, 442, 62, "#1A1203", "center");
    [["Level", p.xp || "?"], ["War stars", N(p.ws)], ["Trophies", N(p.tr)], ["Attack wins", N(p.aw)]].forEach(([l, v], i) => { const x = 150 + i * 260; tx(v, x + 30, 600, 48, "#fff", "center"); tx(l, x + 30, 640, 26, "#BFD0FF", "center", "500"); });
    tx("HEROES", 90, 730, 30, "#F7C948");
    (p.heroes || []).slice(0, 5).forEach((h, i) => { const y = 780 + i * 56; tx(h.n, 90, y + 8, 28, "#fff", "left", "500"); g.fillStyle = "rgba(255,255,255,.15)"; g.fillRect(430, y - 14, 450, 24); g.fillStyle = "#4ADE80"; g.fillRect(430, y - 14, h.m ? 450 * h.l / h.m : 0, 24); tx(h.l + "/" + h.m, 990, y + 8, 28, "#fff", "right"); });
    tx("BADGES", 90, 1100, 30, "#F7C948");
    const keys = Object.keys(have); if (!keys.length) tx("No badges yet", 90, 1160, 28, "#BFD0FF", "left", "500");
    keys.slice(0, 8).forEach((k, i) => { const b = BADGES.find(x => x.k === k), x = 90 + (i % 4) * 235, y = 1140 + Math.floor(i / 4) * 90; g.fillStyle = "rgba(247,201,72,.18)"; g.fillRect(x, y, 220, 72); tx(b.i + " " + b.n, x + 110, y + 44, 22, "#fff", "center", "600"); });
    tx(location.host, 540, 1310, 24, "#8FA6E6", "center", "500");
    return cv;
  }
  const png = t => new Promise(r => cardCanvas(t).toBlob(r, "image/png"));

  /* ---------------------------------------------------------------- events */
  document.addEventListener("change", e => {
    const t = e.target;
    if (t.id === "tk-clan") { ST.clan = t.value; ls("tk_clan", t.value); ST.raidSeason = -1; return rr(); }
    if (t.id === "tk-rs") { ST.raidSeason = +t.value; return rr(); }
    if (t.id === "tk-sort") { ST.actSort = t.value; return rr(); }
    if (t.id === "cw-n") { ST.cwlN = Math.max(1, +t.value || 1); return rr(); }
    if (t.id === "cw-m") { ST.cwlM = Math.max(0, +t.value || 0); return rr(); }
    if (t.id === "cw-mode") { ST.cwlMode = t.value; return rr(); }
    if (t.id === "cw-lead") { ST.cwlLead = t.checked; return rr(); }
    if (t.id === "cw-link") { const o = {}; t.value.split("\n").forEach(l => { const m = l.split("="); if (m.length === 2) o[norm(m[0])] = norm(m[1]); }); ls("tk_link", o); return rr(); }
  });
  document.addEventListener("input", e => {
    const t = e.target; if (t.id !== "tk-q" && t.id !== "pf-q") return;
    ST.q = t.value; const p = t.selectionStart, id = t.id; rr(); const n = document.getElementById(id); if (n) { n.focus(); n.setSelectionRange(p, p); }
  });
  const toast = s => { try { X.toast ? X.toast(s) : alert(s); } catch (e) { alert(s); } };
  document.addEventListener("click", async e => {
    const b = e.target.closest("button, .tk-row[data-open]"); if (!b) return;
    if (b.dataset.af) { ST.actFilter = b.dataset.af; return rr(); }
    if (b.dataset.leave) { const o = leaveOf(), t = b.dataset.leave; if (onLeave(t)) delete o[t]; else o[t] = NOW() + 7 * DAY; ls("tk_leave", o); return rr(); }
    if (b.dataset.ex) { const k = "tk_cwlx_" + curClan(), o = ls(k) || {}; o[b.dataset.ex] ? delete o[b.dataset.ex] : o[b.dataset.ex] = 1; ls(k, o); return rr(); }
    if (b.dataset.open && !e.target.closest("button")) { ST.open = ST.open === b.dataset.open ? null : b.dataset.open; return rr(); }
    if (b.id === "tk-demo") { ST.demo = true; return rr(); }
    if (b.id === "tk-demo-off") { ST.demo = false; ST.open = null; return rr(); }
    if (b.id === "cw-copy") { const R = cwlRows(curClan()); const txt = "CWL bonus – " + clanName(curClan()) + "\n" + R.winners.map((r, i) => (i + 1) + ". " + r.m.n + " – " + r.total + " pts" + (r.medals ? " – " + r.medals + " medals" : "")).join("\n"); try { await navigator.clipboard.writeText(txt); toast("Bonus list copied"); } catch (er) { prompt("Copy:", txt); } return; }
    if (b.id === "tk-rem" || b.id === "tk-hook") {
      const c = curClan(), S = rseasons(c), s = S[S.length - 1]; if (!s) return;
      const left = s.members.filter(m => m.at < m.lim).map(m => m.n + " (" + m.at + "/" + m.lim + ")"), act = (D.act.clans[c] || {}).members || {}, seen = new Set(s.members.map(m => m.t));
      Object.entries(act).forEach(([t, m]) => { if (!seen.has(t)) left.push(m.n + " (0/6)"); });
      const hrs = Math.max(0, Math.floor((s.end * 1000 - NOW()) / 36e5)), msg = "⏰ Capital Raid reminder (" + hrs + "h left)\nStill have attacks left: " + (left.join(", ") || "nobody");
      if (b.id === "tk-rem") { try { await navigator.clipboard.writeText(msg); toast("Reminder copied"); } catch (er) { prompt("Copy:", msg); } return; }
      let hook = ls("tk_hook") || ""; if (!hook) { hook = prompt("Paste your Discord webhook URL (saved only in this browser):") || ""; if (!/^https:\/\/(discord|discordapp)\.com\/api\/webhooks\//.test(hook)) return hook && toast("That is not a Discord webhook link"); ls("tk_hook", hook); }
      try { await fetch(hook, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ content: msg }) }); toast("Sent to Discord"); } catch (er) { ls("tk_hook", ""); toast("Could not send. Check the webhook link."); }
      return;
    }
    if (b.id === "pf-png") { const bl = await png(b.dataset.t), a = document.createElement("a"); a.href = URL.createObjectURL(bl); a.download = "profile-" + b.dataset.t.slice(1) + ".png"; a.click(); return; }
    if (b.id === "pf-share") {
      const t = b.dataset.t, bl = await png(t), f = new File([bl], "profile.png", { type: "image/png" }), url = location.origin + location.pathname + "#profile-" + t.slice(1);
      try { if (navigator.canShare && navigator.canShare({ files: [f] })) await navigator.share({ files: [f], title: "TCPL profile", text: url }); else if (navigator.share) await navigator.share({ title: "TCPL profile", url }); else { await navigator.clipboard.writeText(url); toast("Link copied"); } } catch (er) { }
    }
  });
  X.badgeIcons = t => { const p = (D.prof.players || {})[norm(t)]; if (!p) return ""; const h = badgesFor(norm(t), p); return Object.keys(h).map(k => { const b = BADGES.find(x => x.k === k); return b ? `<span class="tk-bi" title="${E(b.n)}">${b.i}</span>` : ""; }).join(""); };
  X.hiddenPages = (X.hiddenPages || []).concat(["activity", "raids", "cwlbonus", "profile"]);
})();
