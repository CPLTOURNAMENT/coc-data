/* hof.js: #halloffame, Monthly Hall of Fame & Season Awards (Module #15). Data: hall_of_fame.json from hof_sync.py.
   Also adds the golden trophy list to every player profile (#profile-TAG) and a shareable winner poster (PNG). */
(function () {
  "use strict";
  const X = window.X = window.X || { views: {} }; X.views = X.views || {};
  const E = v => String(v == null ? "" : v).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const CAT = { potm: ["🏅", "Player of the Month"], king: ["👑", "Star King"], queen: ["⭐", "Star Queen"], clan: ["🏆", "Best Clan of the Season"] };
  const ORDER = ["potm", "king", "queen", "clan"];
  let H = null, season = "live";
  const norm = t => "#" + String(t || "").trim().toUpperCase().replace(/^#/, "").replace(/O/g, "0");
  const mname = s => { const p = String(s).split("-"); return p.length === 2 ? new Date(+p[0], +p[1] - 1, 1).toLocaleDateString("en-GB", { month: "long", year: "numeric" }) : s; };
  fetch("hall_of_fame.json?t=" + Date.now(), { cache: "no-store" }).then(r => r.ok ? r.json() : {}).catch(() => ({})).then(d => { H = d || {}; if (typeof render === "function") try { render(); } catch (e) { } });
  const seasons = () => [...new Set((H.awards || []).map(a => a.season))].sort().reverse();
  const list = () => season === "live" ? ((H.live || {}).awards || []) : (H.awards || []).filter(a => a.season === season);

  X.views.halloffame = () => {
    if (!H) return `<div class="page-title"><h1>Hall of Fame</h1></div><div class="empty">Loading…</div>`;
    const S = seasons(), L = list().slice().sort((a, b) => ORDER.indexOf(a.cat) - ORDER.indexOf(b.cat));
    return `<div class="page-title"><h1>Hall of Fame</h1><p>${season === "live" ? "Standings so far this month. The winners are locked on the 1st." : "Final winners for " + E(mname(season)) + "."}</p></div>
    <div class="controls"><select id="hf-s"><option value="live">This month (live)</option>${S.map(s => `<option value="${E(s)}" ${s === season ? "selected" : ""}>${E(mname(s))}</option>`).join("")}</select></div>
    ${L.map(a => `<div class="list hf-c"><div class="hf-i">${CAT[a.cat][0]}</div><div style="flex:1"><small>${CAT[a.cat][1]}</small><br>${a.cat === "clan" ? `<b>${E(a.name)}</b>` : `<a href="#profile-${E(a.tag.slice(1))}"><b>${E(a.name)}</b></a>${a.clan ? ` <small>${E(a.clan)}</small>` : ""}`}<br><small>${E(a.sum)}</small></div>
      <button class="btn ghost" type="button" data-hf="${E(a.id)}">Poster</button></div>`).join("") || `<div class="empty">No winners yet for this month. They appear once war, raid and Clan Games data has been collected.</div>`}`;
  };
  document.addEventListener("change", e => { if (e.target.id === "hf-s") { season = e.target.value; render(); } });

  /* ---------- poster: a 1080x1350 PNG made in the browser ---------- */
  function poster(a) {
    const c = document.createElement("canvas"); c.width = 1080; c.height = 1350; const g = c.getContext("2d");
    const bg = g.createLinearGradient(0, 0, 0, 1350); bg.addColorStop(0, "#1b2a4a"); bg.addColorStop(1, "#0b1020"); g.fillStyle = bg; g.fillRect(0, 0, 1080, 1350);
    g.strokeStyle = "#f5c542"; g.lineWidth = 8; g.strokeRect(40, 40, 1000, 1270);
    g.textAlign = "center"; g.fillStyle = "#f5c542";
    g.font = "bold 44px sans-serif"; g.fillText("HALL OF FAME", 540, 140);
    g.font = "30px sans-serif"; g.fillStyle = "#c9d3ea"; g.fillText(mname(a.season).toUpperCase(), 540, 195);
    g.font = "340px serif"; g.fillText(CAT[a.cat][0], 540, 600);
    g.fillStyle = "#f5c542"; g.font = "bold 62px sans-serif"; wrap(g, CAT[a.cat][1].toUpperCase(), 540, 720, 900, 72);
    g.fillStyle = "#fff"; g.font = "bold 84px sans-serif"; wrap(g, a.name, 540, 900, 900, 96);
    g.fillStyle = "#c9d3ea"; g.font = "40px sans-serif"; if (a.clan && a.cat !== "clan") g.fillText(a.clan, 540, 1020);
    g.font = "34px sans-serif"; wrap(g, a.sum, 540, 1110, 880, 44);
    g.fillStyle = "#7f8db0"; g.font = "28px sans-serif"; g.fillText(((window.TCPL || {}).siteUrl || location.host).replace(/^https?:\/\//, ""), 540, 1270);
    return c;
  }
  function wrap(g, text, x, y, w, lh) { let line = ""; String(text).split(" ").forEach(word => { const t = line ? line + " " + word : word; if (g.measureText(t).width > w && line) { g.fillText(line, x, y); line = word; y += lh; } else line = t; }); g.fillText(line, x, y); }
  document.addEventListener("click", e => {
    const b = e.target.closest("[data-hf]"); if (!b) return;
    const a = (list().find(x => x.id === b.dataset.hf)); if (!a) return;
    poster(a).toBlob(blob => {
      const f = new File([blob], "hall-of-fame-" + a.cat + "-" + a.season + ".png", { type: "image/png" });
      if (navigator.canShare && navigator.canShare({ files: [f] })) return navigator.share({ files: [f], title: CAT[a.cat][1] }).catch(() => { });
      const u = URL.createObjectURL(blob), l = document.createElement("a"); l.href = u; l.download = f.name; l.click(); setTimeout(() => URL.revokeObjectURL(u), 3000);
    });
  });

  /* ---------- permanent golden trophies on the player profile ---------- */
  const prev = X.views.profile;
  if (typeof prev === "function") X.views.profile = function (tag) {
    const html = prev.apply(this, arguments); if (!tag || !H || html.includes("your own clan")) return html;
    const mine = (H.awards || []).filter(a => a.cat !== "clan" && a.tag === norm(tag));
    return mine.length ? html + `<section><h2>Hall of Fame trophies</h2><div class="list" style="padding:10px 14px">${mine.map(a => `<span class="sc-tag" title="${E(a.sum)}">${CAT[a.cat][0]} ${E(CAT[a.cat][1])} · ${E(mname(a.season))}</span>`).join(" ")}</div></section>` : html;
  };
  const st = document.createElement("style"); st.textContent = ".hf-c{display:flex;gap:14px;align-items:center;padding:14px;margin-bottom:10px}.hf-i{font-size:2.4em}"; document.head.appendChild(st);
})();
