/* ideas 181, 183-192 */
(() => {
  const h = v => String(v ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const app = document.getElementById("app"); if (!app) return;
  const data = () => (typeof D !== "undefined" && D) || null;
  const get = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch (e) { return d; } };
  const set = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { } };
  const say = m => { const t = document.getElementById("toast"); if (!t) return; t.textContent = m; t.hidden = false; clearTimeout(say.t); say.t = setTimeout(() => t.hidden = true, 6000); };
  document.head.insertAdjacentHTML("beforeend", `<style>.ux-bar{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0}.ux-sk{height:64px;margin:10px 0;border-radius:12px;background:#8884;animation:uxsk 1s ease-in-out infinite alternate}@keyframes uxsk{to{opacity:.35}}
.ux-term{text-decoration:underline dotted;cursor:help}#ux-print{display:none}@media print{body.ux-p>*{display:none!important}body.ux-p>#ux-print{display:block!important;color:#000;background:#fff;font:14px sans-serif}}</style>`);
  /* 188: a compare link carries ?cmp=tournament|clanA|clanB */
  let cmp = new URLSearchParams(location.search).get("cmp");
  const share = async url => { try { if (navigator.share) await navigator.share({ url }); else { await navigator.clipboard.writeText(url); say("Link copied"); } } catch (e) { } };
  /* 183 */
  function voice() {
    const R = window.SpeechRecognition || window.webkitSpeechRecognition; if (!R) return say("Voice search is not supported in this browser");
    const r = new R(), norm = s => s.toLowerCase().replace(/[^\p{L}\p{N}]/gu, ""); r.lang = "en-IN";
    r.onresult = e => {
      const q = norm(e.results[0][0].transcript);
      for (const t of data().tournaments) { const i = t.teams.findIndex(x => norm(x.name).includes(q)); if (q && i >= 0) return void (location.hash = `#team-${t.id}-${i}`); }
      say("No clan found: " + e.results[0][0].transcript);
    };
    r.onerror = () => say("Could not hear you"); r.start(); say("Say the clan name…");
  }
  /* 181: the browser's print dialog saves it as a PDF */
  function report(t, team) {
    const ms = t.matches.filter(m => m.state !== "inWar" && (m.a === team.name || m.b === team.name));
    document.getElementById("ux-print")?.remove();
    document.body.insertAdjacentHTML("beforeend", `<div id="ux-print"><h1>${h(team.name)}</h1><h2>${t.size} vs ${t.size} season report</h2><table border="1" cellpadding="6"><tr><th>Opponent</th><th>Stars</th><th>Destruction %</th></tr>${ms.map(m => { const a = m.a === team.name; return `<tr><td>${h(a ? m.b : m.a)}</td><td>${a ? m.aStars : m.bStars} – ${a ? m.bStars : m.aStars}</td><td>${a ? m.aPct : m.bPct} – ${a ? m.bPct : m.aPct}</td></tr>`; }).join("")}</table></div>`);
    document.body.classList.add("ux-p"); window.print();
  }
  addEventListener("afterprint", () => document.body.classList.remove("ux-p"));
  /* 189 */
  const TERMS = { "CPL": "CPL: the premier league competition of this site.", "FIFA": "FIFA-style points: a clan ranking that moves up or down after every war, more for beating a stronger clan.", "Destruction": "Destruction %: how much of the enemy base was destroyed. It breaks ties on stars.", "Academy": "Academy: the 5v5 and 10v10 wars.", "Pts": "Pts: league points from wins and draws." };
  function terms() {
    app.querySelectorAll("h1,h2,h3,th").forEach(el => {
      const k = Object.keys(TERMS).find(w => el.textContent.includes(w));
      if (k && !el.dataset.term) { el.dataset.term = k; el.classList.add("ux-term"); }
    });
  }
  function decorate() {
    if (/^Loading…?$/.test(app.textContent.trim())) { if (!app.querySelector(".ux-sk")) app.innerHTML = '<div aria-label="Loading">' + '<div class="ux-sk"></div>'.repeat(5) + "</div>"; return; }   /* 190 */
    const d = data(); if (!d) return;
    if (cmp && location.hash === "#compare") { const [ct, ca, cb] = cmp.split("|"); cmp = null; Object.assign(state, { ct, ca, cb }); return render(); }
    terms();
    if (app.querySelector(".ux-bar")) return;
    const hash = location.hash || "#home", pins = get("msk-pins", []), home = hash === "#home";
    const team = hash.match(/^#team-(.+)-(\d+)$/);
    app.insertAdjacentHTML("afterbegin", `<div class="ux-bar"><button type="button" class="btn ghost sm" data-ux="voice">🎤 Search</button>`
      + (home ? pins.map(p => `<a class="btn ghost sm" href="${h(p.h)}">📌 ${h(p.n)}</a>`).join("") : `<button type="button" class="btn ghost sm" data-ux="pin">${pins.some(p => p.h === hash) ? "Unpin" : "📌 Pin"}</button>`)
      + (hash === "#compare" ? '<button type="button" class="btn ghost sm" data-ux="share">🔗 Share</button>' : "")
      + (team ? '<button type="button" class="btn ghost sm" data-ux="pdf">📄 Season report</button><button type="button" class="btn ghost sm" data-ux="qr">Join QR</button>' : "") + "</div>");
    if (home) {   /* 187 */
      const last = get("msk-seen", 0), now = Date.now();
      if (last && now - last > 36e5) {
        const n = d.tournaments.flatMap(t => t.matches).filter(m => m.state !== "inWar" && Date.parse(m.endTime || m.startTime) > last).length;
        if (n) say(`While you were away: ${n} war${n > 1 ? "s" : ""} finished`);
      }
      set("msk-seen", now);
    }
  }
  document.addEventListener("click", e => {
    const term = e.target.closest("[data-term]"); if (term) say(TERMS[term.dataset.term]);
    const b = e.target.closest("[data-ux]"); if (!b) return;
    const k = b.dataset.ux, hash = location.hash, m = hash.match(/^#team-(.+)-(\d+)$/), t = m && data().tournaments.find(x => x.id === m[1]);
    if (k === "voice") voice();
    if (k === "pin") {
      const p = get("msk-pins", []), has = p.some(x => x.h === hash), name = (app.querySelector("h1")?.textContent || hash.slice(1)).trim().slice(0, 24);
      set("msk-pins", has ? p.filter(x => x.h !== hash) : [...p, { h: hash, n: name }].slice(-6)); b.textContent = has ? "📌 Pin" : "Unpin";
    }
    if (k === "share") share(`${location.origin}${location.pathname}?cmp=${encodeURIComponent([...app.querySelectorAll("[data-sel]")].map(s => s.value).join("|"))}#compare`);
    if (k === "pdf" && t) report(t, t.teams[+m[2]]);
    if (k === "qr") {   /* 184 */
      const url = new URL("myclan.html#account", location.href).href;
      document.body.insertAdjacentHTML("beforeend", `<div onclick="this.remove()" style="position:fixed;inset:0;z-index:999;background:#000c;display:grid;place-content:center;text-align:center;color:#fff"><img alt="Join QR code" width="260" height="260" style="background:#fff" src="https://api.qrserver.com/v1/create-qr-code/?size=260x260&margin=8&data=${encodeURIComponent(url)}"><p>Scan to join your clan · tap to close</p></div>`);
    }
  });
  /* 186 and 191 */
  let x0 = 0, y0 = 0, top = false, wide = false;
  addEventListener("touchstart", e => {
    x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; top = scrollY <= 0; wide = false;
    for (let el = e.target; el && el !== document.body; el = el.parentElement) if (el.scrollWidth > el.clientWidth + 4 && /auto|scroll/.test(getComputedStyle(el).overflowX)) wide = true;
  }, { passive: true });
  addEventListener("touchend", e => {
    const dx = e.changedTouches[0].clientX - x0, dy = e.changedTouches[0].clientY - y0;
    if (top && dy > 160 && Math.abs(dx) < 60 && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName)) return location.reload();
    if (wide || Math.abs(dx) < 90 || Math.abs(dy) > 50) return;
    const tabs = [...app.querySelectorAll('[data-s="tab"]')], i = tabs.findIndex(b => b.dataset.v === state.tab);
    if (i >= 0) tabs[i + (dx < 0 ? 1 : -1)]?.click();
  }, { passive: true });
  /* 192 */
  const pos = {}; let back = false, cur = location.hash;
  addEventListener("scroll", () => { if (location.hash === cur) pos[cur] = scrollY; }, { passive: true });
  addEventListener("popstate", () => back = true);
  addEventListener("hashchange", () => { cur = location.hash; const y = pos[cur]; if (back && y) setTimeout(() => scrollTo(0, y), 150); back = false; });
  new MutationObserver(decorate).observe(app, { childList: true });
  decorate();
})();
