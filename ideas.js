/* ideas 151, 153, 154, 155, 159, 173, 174, 176-180 */
(() => {
  const h = v => String(v ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const data = () => (typeof D !== "undefined" && D) || null;
  const app = () => document.getElementById("app");
  const card = html => `<section class="msk-idea" style="margin:12px 0;padding:14px;border:1px solid var(--gold,#F5B82E);border-radius:14px">${html}</section>`;
  /* 151 festival: [from, to (YYYY-MM-DD), greeting, colour] */
  const FEST = [["2026-12-24", "2026-12-26", "🎄 Merry Christmas", "#2ecc71"], ["2026-12-30", "2027-01-02", "🎆 Happy New Year", "#c77dff"], ["2027-01-13", "2027-01-17", "🌾 இனிய பொங்கல்", "#ff9f1c"],
    ["2027-03-09", "2027-03-12", "🌙 Eid Mubarak", "#2ec4b6"], ["2027-05-16", "2027-05-19", "🌙 Eid Mubarak", "#2ec4b6"], ["2027-10-27", "2027-10-31", "🪔 Happy Diwali", "#ff6b35"], ["2027-12-24", "2027-12-26", "🎄 Merry Christmas", "#2ecc71"]];
  const today = new Date().toLocaleDateString("en-CA"), fest = FEST.find(f => today >= f[0] && today <= f[1]);
  if (fest) {
    document.head.insertAdjacentHTML("beforeend", `<style>:root,:root[data-theme]{--gold:${fest[3]}!important;--accent:${fest[3]}!important}</style>`);
    document.body.insertAdjacentHTML("afterbegin", `<div style="text-align:center;padding:6px;font-weight:700;background:${fest[3]};color:#111">${fest[2]}</div>`);
  }
  const done = m => m.state !== "inWar" && m.state !== "preparation";
  /* 154 */
  function record(t, name) {
    const r = { w: 0, d: 0, l: 0, s: 0, p: 0, n: 0 };
    t.matches.filter(done).forEach(m => {
      if (m.a !== name && m.b !== name) return;
      const a = m.a === name, x = a ? m.aStars : m.bStars, y = a ? m.bStars : m.aStars, px = (a ? m.aPct : m.bPct) || 0, py = (a ? m.bPct : m.aPct) || 0;
      r.n++; r.s += x; r.p += px; r[x > y || (x === y && px > py) ? "w" : x < y || px < py ? "l" : "d"]++;
    });
    return r;
  }
  function tape(t, m) {
    const a = record(t, m.a), b = record(t, m.b), row = (l, x, y) => `<tr><td style="text-align:right"><b>${x}</b></td><td style="text-align:center">${l}</td><td><b>${y}</b></td></tr>`, avg = (r, k) => r.n ? (r[k] / r.n).toFixed(1) : "–";
    return card(`<h3 style="text-align:center">Tale of the tape</h3><table style="width:100%">${row("", h(m.a), h(m.b))}${row("W-D-L", `${a.w}-${a.d}-${a.l}`, `${b.w}-${b.d}-${b.l}`)}${row("Stars / war", avg(a, "s"), avg(b, "s"))}${row("Destruction %", avg(a, "p"), avg(b, "p"))}</table>`);
  }
  /* 155: the clan leader from roster.json */
  let roster = null;
  const getRoster = () => roster || (roster = fetch("roster.json").then(r => r.json()).then(j => j.clans || {}).catch(() => ({})));
  async function captains(t, m, el) {
    const R = await getRoster();
    el.innerHTML = [m.a, m.b].map(n => {
      const tag = ((t.teams.find(x => x.name === n) || {}).tag || "").toUpperCase(), p = Object.values((R[tag] || {}).players || {}).find(x => x.role === "leader" && x.active !== false);
      return `<div class="msk-in">🛡️ <b>${h(p ? p.n : n)}</b><br><small>${p ? `Captain · ${h(n)} · TH${h(p.h)}` : "Captain name not available yet"}</small></div>`;
    }).join("");
  }
  document.head.insertAdjacentHTML("beforeend", "<style>.msk-in{flex:1;text-align:center;animation:mskin .8s ease both}.msk-in+.msk-in{animation-delay:.3s}@keyframes mskin{from{opacity:0;transform:translateY(24px) scale(.9)}}@media(prefers-reduced-motion:reduce){.msk-in{animation:none}}</style>");
  /* 153: count the stars up once */
  const seen = new Set();
  function reveal(m) {
    if (!done(m) || seen.has(m.id)) return ""; seen.add(m.id);
    setTimeout(() => document.querySelectorAll("[data-up]").forEach(el => {
      const end = +el.dataset.up; let i = 0;
      const t = setInterval(() => { el.textContent = i; if (i++ >= end) clearInterval(t); }, Math.max(30, 1500 / (end || 1)));
    }), 700);
    return card(`<div style="text-align:center">Final score<div style="font-size:2.4em;font-weight:800"><span data-up="${+m.aStars}">0</span>★ – <span data-up="${+m.bStars}">0</span>★</div></div>`);
  }
  /* 159: certificate for an Academy champion (sizes up to 10v10) */
  function certificate(t, name) {
    const c = document.createElement("canvas"), g = c.getContext("2d"); c.width = 1200; c.height = 850;
    g.fillStyle = "#0b1020"; g.fillRect(0, 0, 1200, 850); g.strokeStyle = "#F5B82E"; g.lineWidth = 14; g.strokeRect(30, 30, 1140, 790); g.textAlign = "center";
    [["MSK ACADEMY", 56, 170, "#F5B82E"], ["Certificate of Achievement", 44, 270, "#fff"], ["This certificate is awarded to", 30, 370, "#aab"], [name, 80, 480, "#F5B82E"], [`Champions of Academy ${t.size}v${t.size}`, 36, 580, "#fff"], ["Ready for the League", 30, 650, "#aab"], [today, 24, 750, "#aab"]]
      .forEach(([s, size, y, col]) => { g.fillStyle = col; g.font = `bold ${size}px sans-serif`; g.fillText(s, 600, y, 1060); });
    const a = document.createElement("a"); a.href = c.toDataURL("image/png"); a.download = "certificate.png"; a.click();
  }
  /* 174, 176, 177, 178: tournament page */
  const when = m => Date.parse(m.endTime || m.startTime) || 0;
  const res = m => m.aStars !== m.bStars ? (m.aStars > m.bStars ? "a" : "b") : m.aPct !== m.bPct ? (m.aPct > m.bPct ? "a" : "b") : "d";
  function extras(t) {
    const ms = t.matches.filter(done).sort((a, b) => when(a) - when(b)); if (!ms.length) return "";
    const week = {}; ms.filter(m => when(m) > Date.now() - 7 * 864e5).forEach(m => { week[m.a] = (week[m.a] || 0) + m.aStars; week[m.b] = (week[m.b] || 0) + m.bStars; });
    const best = Object.entries(week).sort((a, b) => b[1] - a[1])[0];
    const gap = m => Math.abs(m.aStars - m.bStars) * 1000 + Math.abs(m.aPct - m.bPct), c = [...ms].sort((a, b) => gap(a) - gap(b))[0];
    const run = {}; let broke = "";
    ms.forEach(m => {
      const w = res(m);
      ["a", "b"].forEach(k => { const n = m[k]; if (w === k) run[n] = (run[n] || 0) + 1; else { if (w !== "d" && run[n] >= 3) broke = `💥 <b>${h(m[w])}</b> ended ${h(n)}’s ${run[n]}-win streak`; run[n] = 0; } });
    });
    const played = new Set(t.matches.filter(m => m.stage === "league").flatMap(m => [m.a + "|" + m.b, m.b + "|" + m.a]));
    const rate = n => { const r = record(t, n); return r.n ? (r.w + r.d / 2) / r.n : .5; };
    const hard = t.teams.map(x => { const left = t.teams.filter(y => y !== x && !played.has(x.name + "|" + y.name)); return [x.name, left.length ? left.reduce((v, y) => v + rate(y.name), 0) / left.length : null]; }).filter(x => x[1] !== null).sort((a, b) => b[1] - a[1]);
    return (broke ? card(broke) : "") + (best ? card(`🏅 Captain of the week: <b>${h(best[0])}</b> squad · ${best[1]}★ in 7 days`) : "")
      + card(`🤏 Closest match: <a href="#match-${h(c.id)}">${h(c.a)} ${c.aStars}★ – ${c.bStars}★ ${h(c.b)}</a>`)
      + (hard.length ? card(`<details><summary>Strength of remaining fixtures</summary>${hard.map(([n, v]) => `<div>${h(n)}: opponents’ win rate ${Math.round(v * 100)}%</div>`).join("")}</details>`) : "");
  }
  /* 173, 179, 180: team page */
  async function poster(team) {
    const R = await getRoster(), ps = Object.values((R[(team.tag || "").toUpperCase()] || {}).players || {}).filter(p => p.active !== false).slice(0, 50);
    const c = document.createElement("canvas"), g = c.getContext("2d"), rows = Math.ceil(ps.length / 5) || 1; c.width = 1000; c.height = 180 + rows * 210;
    const img = new Image(); img.src = "jersey-k01.webp"; await img.decode().catch(() => { });
    g.fillStyle = "#0b1020"; g.fillRect(0, 0, c.width, c.height); g.textAlign = "center"; g.fillStyle = "#F5B82E"; g.font = "bold 56px sans-serif"; g.fillText(team.name, 500, 100, 940);
    ps.forEach((p, i) => { const x = i % 5 * 200 + 100, y = 150 + Math.floor(i / 5) * 210; if (img.naturalWidth) g.drawImage(img, x - 70, y, 140, 140); g.fillStyle = "#fff"; g.font = "bold 22px sans-serif"; g.fillText(p.n, x, y + 175, 190); });
    const a = document.createElement("a"); a.href = c.toDataURL("image/png"); a.download = "team-poster.png"; a.click();
  }
  function teamCards(t, team) {
    const bars = t.matches.filter(m => done(m) && (m.a === team.name || m.b === team.name)).map(m => {
      const k = m.a === team.name ? "a" : "b", pl = (m.pl || {})[k] || [], all = pl.length * (m.apm || 2); if (!all) return "";
      const used = pl.reduce((n, p) => n + (p.a || []).length, 0), pct = Math.min(100, Math.round(used / all * 100)), w = res(m);
      return `<div>vs ${h(k === "a" ? m.b : m.a)} · ${used}/${all} · ${w === "d" ? "Draw" : w === k ? "Win" : "Loss"}<div style="height:8px;width:${pct}%;background:var(--gold,#F5B82E)"></div></div>`;
    }).join("");
    return card(`<button type="button" class="btn sm" data-poster>Download team poster</button>`) + (bars ? card(`<h3>Participation and results</h3>${bars}`) : "") + card('<div class="msk-season">Season compare…</div>');
  }
  async function seasons(t, team, el) {
    const H0 = await fetch("history.json").then(r => r.json()).catch(() => ({})), label = `${t.size} vs ${t.size}`, now = record(t, team.name);
    const last = (H0.seasons || []).slice().reverse().flatMap(s => (s.teams || []).filter(x => x.tag === team.tag && x.tournament === label))[0];
    el.innerHTML = last ? `<h3>Season compare</h3><div>${h(last.season)}: W-D-L ${last.w}-${last.d}-${last.l} · ${(last.sf / (last.wars || 1)).toFixed(1)}★ per war</div><div>This season: W-D-L ${now.w}-${now.d}-${now.l} · ${now.n ? (now.s / now.n).toFixed(1) : "–"}★ per war</div>` : "No earlier season saved for this clan yet.";
  }
  function decorate() {
    const d = data(), root = app(); if (!d || !root || root.querySelector(".msk-idea")) return;
    const [, kind, id] = decodeURIComponent(location.hash).match(/^#(match|t)-(.+)$/) || [];
    if (kind === "match") {
      const f = d.tournaments.flatMap(t => t.matches.map(m => ({ t, m }))).find(x => x.m.id === id); if (!f) return;
      root.insertAdjacentHTML("afterbegin", card('<div class="msk-cap" style="display:flex;gap:10px"></div>') + reveal(f.m) + tape(f.t, f.m));
      captains(f.t, f.m, root.querySelector(".msk-cap"));
    } else if (kind === "t") {
      const t = d.tournaments.find(x => x.id === id); if (!t || t.isEvent) return;
      const m = t.size <= 10 && t.matches.find(x => x.stage === "F" && done(x) && res(x) !== "d"), name = m && m[res(m)];
      const html = (name ? card(`🎓 <b>${h(name)}</b> won the Academy title. <button type="button" class="btn sm" data-cert>Download certificate</button>`) : "") + extras(t);
      if (!html) return;
      root.insertAdjacentHTML("afterbegin", html);
      if (name) root.querySelector("[data-cert]").onclick = () => certificate(t, name);
    } else {
      const [, tid, i] = location.hash.match(/^#team-(.+)-(\d+)$/) || [], t = d.tournaments.find(x => x.id === tid), team = t && t.teams[+i]; if (!team) return;
      root.insertAdjacentHTML("afterbegin", teamCards(t, team));
      root.querySelector("[data-poster]").onclick = () => poster(team);
      seasons(t, team, root.querySelector(".msk-season"));
    }
  }
  if (app()) new MutationObserver(decorate).observe(app(), { childList: true });
  decorate();
})();
