/* bnav.js: the bottom bar of the phone view (like the Cricinfo app): Home, MSK Trophy, CPL, Leagues, Internal 5v5, My clan, Academy.
   Phone/tablet width only. The bar scrolls sideways, the open page is highlighted, and the LIVE ticker sits just above it. */
(function () {
  "use strict";
  const ITEMS = [
    ["home", "Home", "#home", '<path d="M3 11.5 12 4l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>'],
    ["trophy", "Trophy", "#trophy", '<path d="M8 4h8v5a4 4 0 0 1-8 0zM8 6H4v1a4 4 0 0 0 4 4M16 6h4v1a4 4 0 0 1-4 4M12 13v4M8 21h8M10 17h4"/>'],
    ["cpl", "CPL", "#cpl", '<path d="M12 3 4 6v6c0 4.5 3.2 8 8 9 4.8-1 8-4.5 8-9V6z"/><path d="m9 12 2 2 4-4"/>'],
    ["leagues", "Leagues", "#leagues", '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>'],
    ["internal", "Internal", "#internal", '<path d="m5 19 9-9M14 6l4-2 2 2-2 4zM19 19 10 10M10 6 6 4 4 6l2 4z"/>'],
    ["myclan", "My clan", "#myclan", '<circle cx="9" cy="8" r="3.2"/><path d="M3 20a6 6 0 0 1 12 0M16 5a3 3 0 0 1 0 6M17 14a5 5 0 0 1 4 6"/>'],
    ["academy", "Academy", "#academy", '<path d="m2 9 10-5 10 5-10 5zM6 11.5V16c0 1.5 3 3 6 3s6-1.5 6-3v-4.5M22 9v6"/>'],
    ["layouts", "Layouts", "#layouts", '<path d="M4 4h16v16H4zM4 10h16M10 10v10"/>']
  ];
  const GRP = { trophy: "trophy", cpl: "cpl", academy: "academy", internal: "internal", clanhub: "myclan" };
  const MY = /^(myclan|clanhub|speedrun|register|cwlbonus|raids|activity|profile|warroom|warlog|warplan|alliance|heroplanner|account|vote|ranks|members|warpredict|warstrategy|cwlplan|cwllogs|cwlroom|cwlpredict|cwlstrategy)$/;
  const HOME = /\/(index\.html)?$/.test(location.pathname);
  function current() {
    if (!HOME) return /layouts\.html/.test(location.pathname) ? "layouts" : /worldcup/.test(location.pathname) ? "trophy" : /cpl\.html/.test(location.pathname) ? "cpl" : /leagues\.html/.test(location.pathname) ? "leagues" : "";
    const h = (location.hash || "#home").slice(1).split(/[/?]/)[0] || "home";
    if (h === "home") return "home";
    if (h === "layouts") return "layouts";
    if (/^(trophy|mskpoints|mskscores|wcq|wc|wc15|ko|ko15|ko30)$/.test(h)) return "trophy";
    if (/^(cpl|cplpoints|cplscores)$/.test(h)) return "cpl";
    if (h === "leagues" || /^league-/.test(h)) return "leagues";
    if (h === "internal" || /^int[a-z0-9]+$/.test(h)) return "internal";
    if (h === "academy" || /^ac(points|scores)$/.test(h)) return "academy";
    if (MY.test(h)) return "myclan";
    let g = ""; try { g = state.grp; } catch (e) { }
    return GRP[g] || "";
  }
  function paint() {
    const bar = document.getElementById("bnav"); if (!bar) return;
    const cur = current();
    bar.querySelectorAll("a").forEach(a => { const on = a.dataset.k === cur; a.classList.toggle("on", on); });
  }
  function build() {
    if (document.getElementById("bnav")) return;
    const n = document.createElement("nav"); n.id = "bnav"; n.setAttribute("aria-label", "Quick menu");
    n.innerHTML = ITEMS.map(([k, t, h, p]) => `<a href="${HOME || h[0] !== "#" ? "" : "index.html"}${h}" data-k="${k}"><svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg><span>${t}</span></a>`).join("");
    document.body.appendChild(n);
    n.addEventListener("click", e => { const a = e.target.closest("a"); if (!a) return; const g = { trophy: "trophy", cpl: "cpl", academy: "academy", internal: "internal", myclan: "clanhub" }[a.dataset.k]; try { if (g) state.grp = g; } catch (x) { } });
    paint();
  }
  const css = document.createElement("style");
  css.textContent = `#bnav{display:none}
@media (max-width:860px){
#bnav{--bn-h:calc(64px + env(safe-area-inset-bottom,0px));display:flex;position:fixed;left:0;right:0;bottom:0;z-index:28;height:var(--bn-h);padding-bottom:env(safe-area-inset-bottom,0px);background:var(--surface,#10162a);border-top:1px solid var(--line,#2a3350);overflow:hidden;touch-action:none;transform:translateZ(0)}
#bnav::-webkit-scrollbar{display:none}
#bnav a{background:none!important;box-shadow:none!important;border:0!important;border-radius:0!important;text-transform:none!important;letter-spacing:0!important;height:auto!important;flex:1 1 0!important;min-width:0!important;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;padding:0 1px;color:var(--muted,#9aa6c4);text-decoration:none;font-size:10px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#bnav a.on{color:var(--accent,#ffb800)!important}#bnav svg{flex:none;width:24px!important;height:24px!important}
#bnav a.on svg{transform:translateY(-1px)}
#bnav a.on::after{content:"";position:absolute;bottom:0;height:3px;width:44px;border-radius:3px 3px 0 0;background:var(--accent,#ffb800)}
#bnav a{position:relative}
body{padding-bottom:calc(64px + env(safe-area-inset-bottom,0px) + 40px)}
#newsbar{bottom:calc(64px + env(safe-area-inset-bottom,0px))}
#toast{bottom:calc(120px + env(safe-area-inset-bottom,0px))}
}`;
  document.head.appendChild(css);
  if (document.body) build(); else document.addEventListener("DOMContentLoaded", build);
  addEventListener("hashchange", () => setTimeout(paint, 60));
  addEventListener("click", () => setTimeout(paint, 120), true);
})();
