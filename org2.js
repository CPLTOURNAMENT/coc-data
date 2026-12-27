/* ideas 152, 156-158, 160, 164, 167, 168, 175, 182 */
(() => {
  const X = window.X; if (!X || !X.views.organise) return;
  const h = v => String(v ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const so = () => X.social || {}, me = () => (so().me && so().me()) || {}, uid = () => ((so().user && so().user()) || {}).uid;
  const lead = () => ["captain", "vice"].includes(me().role) ? String(me().clan || "").replace("#", "").toUpperCase() : "";
  const mine = () => lead() || String((me().chatOk && me().chatClan) || "").replace("#", "").toUpperCase();
  const staff = () => ["admin", "coadmin"].includes(X.role && X.role());
  const tag = x => String(x.tag || "").replace("#", "").toUpperCase();
  let F = null, busy = false;
  async function load() {
    const db = so().db && so().db(); if (!db || busy) return; busy = true;
    const read = async n => { try { return (await db.collection(n).limit(200).get()).docs.map(d => ({ id: d.id, ...d.data() })); } catch (e) { return []; } };
    const [cup, style, relay, fair, roster] = await Promise.all([read("orgCup"), read("orgStyle"), read("orgRelay"), read("orgFair"), fetch("roster.json").then(r => r.json()).then(j => j.clans || {}).catch(() => ({}))]);
    F = { cup, style, relay, fair, roster }; busy = false; render();
  }
  const sec = (t, b) => `<section><h2>${t}</h2>${b}</section>`;
  const input = (id, ph, type = "text") => `<input id="o2-${id}" type="${type}" placeholder="${ph}" maxlength="500" style="max-width:100%"> `;
  const btn = (k, l) => `<button type="button" class="btn sm" data-o2="${k}">${l}</button>`;
  const members = ct => Object.entries((F.roster["#" + ct] || {}).players || {}).filter(([, p]) => p.active !== false);
  /* 152, 156, 157: a cup is a date window and a list of clans; its table counts their wars in that window */
  function table(c) {
    const names = c.clans.split(",").map(s => s.trim().toLowerCase()).filter(Boolean), R = {};
    D.tournaments.forEach(t => t.matches.forEach(m => {
      const day = String(m.startTime || m.endTime || "").replace(/^(\d{4})(\d\d)(\d\d)/, "$1-$2-$3").slice(0, 10);
      if (m.state === "inWar" || day < c.from || day > c.to) return;
      [["a", "b"], ["b", "a"]].forEach(([k, o]) => { if (!names.includes(m[k].toLowerCase())) return; const r = R[m[k]] || (R[m[k]] = [0, 0, 0]); r[0] += m[k + "Stars"] > m[o + "Stars"] ? 3 : m[k + "Stars"] === m[o + "Stars"] ? 1 : 0; r[1] += m[k + "Stars"]; r[2]++; });
    }));
    return Object.entries(R).sort((a, b) => b[1][0] - a[1][0] || b[1][1] - a[1][1]).map(([n, r], i) => `<div>${i + 1}. ${h(n)}: ${r[0]} pts · ${r[1]}★ · ${r[2]} wars</div>`).join("") || "<div>No wars in these dates yet.</div>";
  }
  function more() {
    if (!F) { load(); return ""; }
    const ct = mine(), ms = ct ? members(ct) : [];
    let html = sec("Cups", F.cup.map(c => `<h3>${h(c.name)}</h3><small>${h(c.from)} to ${h(c.to)}</small>${table(c)}`).join("") || "<p>No cup yet.</p>")
      + (staff() ? sec("New cup", `<select id="o2-kind"><option>Festival cup</option><option>Weekend blitz</option><option>Newcomer cup</option></select> ` + input("from", "", "date") + input("to", "", "date") + input("clans", "Clan names, comma separated") + btn("cup", "Create")) : "");
    if (ct) {
      const S = {}; D.tournaments.forEach(t => t.matches.forEach(m => ["a", "b"].forEach(k => ((m.pl || {})[k] || []).forEach(p => { const s = S[p.t] || (S[p.t] = [0, 0]); (p.a || []).forEach(a => { s[0] += a[0]; s[1]++; }); }))));
      const limit = new Date(Date.now() - 30 * 864e5).toISOString().slice(0, 10);
      const side = old => { const g = ms.filter(([, p]) => (String(p.first || "") < limit) === old), v = g.reduce((a, [t]) => [a[0] + (S[t] || [0, 0])[0], a[1] + (S[t] || [0, 0])[1]], [0, 0]); return `${g.length} players · ${v[1] ? (v[0] / v[1]).toFixed(2) : "–"}★ per attack`; };
      const relay = F.relay.find(r => r.id === ct), opts = ms.map(([t, p]) => `<option value="${h(t)}">${h(p.n)}</option>`).join("");
      const foes = [...new Set(D.tournaments.flatMap(t => { const own = t.teams.find(x => tag(x) === ct); return own ? t.matches.filter(m => [m.a, m.b].includes(own.name)).map(m => m.a === own.name ? m.b : m.a) : []; }))];
      html += sec("Veterans vs Rookies", `<p>Veterans (30+ days): ${side(true)}<br>Rookies: ${side(false)}</p>`)
        + sec("Relay challenge", `<p style="white-space:pre-wrap">${h(relay ? relay.order : "No order yet.")}</p>` + (lead() ? `<textarea id="o2-order" rows="4" maxlength="800" placeholder="1. Ravi - base 1" style="width:100%">${h(relay ? relay.order : "")}</textarea>` + btn("relay", "Save order") : ""))
        + sec("Follow a player", `<select id="o2-player">${opts}</select> ` + btn("follow", "Alert me when they attack"))
        + (foes.length ? sec("Fair play vote", `<select id="o2-foe">${foes.map(n => `<option>${h(n)}</option>`).join("")}</select> ` + btn("fair", "Vote")) : "")
        + (lead() ? sec("Clan mascot and colour", input("mascot", "Mascot emoji") + input("colour", "", "color") + btn("style", "Save")) : "");
    }
    const votes = {}; F.fair.filter(v => v.id.startsWith(new Date().toISOString().slice(0, 7))).forEach(v => votes[v.to] = (votes[v.to] || 0) + 1);
    return html + sec("Fair play award this month", Object.entries(votes).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([n, c]) => `${h(n)}: ${c}`).join("<br>") || "No votes yet.");
  }
  const base = X.views.organise;
  X.views.organise = () => base() + more();
  document.addEventListener("click", async e => {
    const b = e.target.closest("[data-o2]"); if (!b) return;
    const v = id => (document.getElementById("o2-" + id)?.value || "").trim(), db = so().db(), k = b.dataset.o2, ct = mine(), month = new Date().toISOString().slice(0, 7);
    let ref, doc;
    if (k === "cup" && v("from") && v("to") && v("clans")) { ref = db.collection("orgCup").doc(); doc = { name: v("kind"), from: v("from"), to: v("to"), clans: v("clans") }; }
    if (k === "relay") { ref = db.collection("orgRelay").doc(ct); doc = { order: v("order") }; }
    if (k === "fair" && v("foe")) { ref = db.collection("orgFair").doc(month + "_" + uid()); doc = { to: v("foe"), ct }; }
    if (k === "style") { ref = db.collection("orgStyle").doc(ct); doc = { mascot: v("mascot").slice(0, 8), colour: v("colour") }; }
    if (k === "follow" && v("player")) {
      let tok = ""; try { tok = localStorage.getItem("push_tok") || ""; } catch (x) { }
      if (!tok) return alert("Turn notifications on first.");
      ref = db.collection("pushFollow").doc(tok.replace(/\//g, "_") + "_" + v("player").replace("#", "")); doc = { token: tok, tag: v("player") };
    }
    if (!ref) return alert("Fill in the fields first.");
    try { await ref.set(doc); b.textContent = "Saved ✓"; F = null; load(); } catch (x) { alert("Could not save. Publish the new Firestore rules."); }
  });
  /* 175, 182: show the mascot and colour on the team page */
  const app = document.getElementById("app");
  new MutationObserver(() => {
    const [, tid, i] = location.hash.match(/^#team-(.+)-(\d+)$/) || []; if (!tid || app.querySelector("[data-style]")) return;
    if (!F) return void load();
    const team = D.tournaments.find(t => t.id === tid)?.teams[+i], s = team && F.style.find(x => x.id === tag(team));
    if (s && /^#[0-9a-f]{6}$/i.test(s.colour)) app.insertAdjacentHTML("afterbegin", `<div data-style style="padding:14px;border-radius:14px;background:${s.colour};font-size:2em;text-align:center">${h(s.mascot)}</div>`);
  }).observe(app, { childList: true });
})();
