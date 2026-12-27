/* ideas 193-198, 200: the #organise page */
(() => {
  const X = window.X; if (!X) return;
  const h = v => String(v ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const so = () => X.social || {}, me = () => (so().me && so().me()) || {}, uid = () => ((so().user && so().user()) || {}).uid;
  const staff = () => ["admin", "coadmin"].includes(X.role && X.role());
  const lead = () => ["captain", "vice"].includes(me().role) ? String(me().clan || "").replace("#", "").toUpperCase() : "";
  const tag = x => String(x.tag || "").replace("#", "").toUpperCase();
  let F = null, key = "", msg = "";
  const read = async q => { try { return (await q.get()).docs.map(d => ({ id: d.id, ...d.data() })); } catch (e) { return []; } };
  async function load() {
    const db = so().db && so().db(); if (!db) { so().boot && so().boot(); return void setTimeout(() => { key = ""; render(); }, 1500); }
    const [ann, vol, wait, move, survey, roster] = await Promise.all([
      read(staff() ? db.collection("orgAnnounce").limit(30) : db.collection("orgAnnounce").where("at", "<=", Date.now() - 60000).limit(30)),
      read(db.collection("orgVolunteer").limit(24)), read(db.collection("orgWait").limit(60)), read(db.collection("orgMove").limit(200)),
      staff() ? read(db.collection("orgSurvey").limit(200)) : [], fetch("roster.json").then(r => r.json()).then(j => j.clans || {}).catch(() => ({}))]);
    F = { ann: ann.sort((a, b) => b.at - a.at), vol: vol.sort((a, b) => b.id.localeCompare(a.id)), wait: wait.sort((a, b) => a.at - b.at), move, survey, roster }; render();
  }
  const sec = (t, b) => `<section><h2>${t}</h2>${b}</section>`;
  const input = (id, ph, type = "text") => `<input id="org-${id}" type="${type}" placeholder="${ph}" maxlength="300" style="max-width:100%"> `;
  const btn = (k, l) => `<button type="button" class="btn sm" data-org="${k}">${l}</button>`;
  function overlaps() {
    const seen = {}, out = [];
    D.tournaments.forEach(t => (t.fixtures || []).forEach(f => { if (!f.date) return; [f.a, f.b].forEach(n => {
      const c = t.teams.find(x => x.name === n), k = c && tag(c) + "|" + f.date + "|" + (f.start || ""); if (!k) return;
      if (seen[k] && seen[k] !== t.size) out.push(`${h(n)}: ${h(f.date)} ${h(f.start)} UTC (${seen[k]}v${seen[k]} and ${t.size}v${t.size})`); seen[k] = t.size; }); }));
    return [...new Set(out)];
  }
  const short = () => D.tournaments.flatMap(t => t.teams.filter(x => !x.bot).map(x => [x.name, t.size, Object.values((F.roster["#" + tag(x)] || {}).players || {}).filter(p => p.active !== false).length])).filter(x => x[2] < x[1]);
  function moves() {
    const ct = lead(); if (!ct) return "<p>Only a captain or vice captain can ask for a new date.</p>";
    const list = D.tournaments.flatMap(t => (t.fixtures || []).map(f => ({ t, f, x: t.teams.find(c => c.name === f.a), y: t.teams.find(c => c.name === f.b) })))
      .filter(o => o.x && o.y && [tag(o.x), tag(o.y)].includes(ct) && !t_played(o.t, o.f));
    if (!list.length) return "<p>No unplayed wars for your clan.</p>";
    return list.slice(0, 12).map((o, i) => {
      const k = `${o.t.id}_${tag(o.x)}_${tag(o.y)}`, rows = F.move.filter(m => m.key === k), mine = rows.find(m => m.ct === ct), other = rows.find(m => m.ct !== ct);
      const state = mine && other && mine.date === other.date ? `✅ Both agreed: ${h(mine.date)}` : other ? `Other clan asks for ${h(other.date)}` : mine ? `Waiting. You asked for ${h(mine.date)}` : "";
      return `<p>${o.t.size}v${o.t.size}: ${h(o.f.a)} vs ${h(o.f.b)} ${h(o.f.date)}<br>${state}<br><input type="date" id="org-d${i}"> <button type="button" class="btn sm" data-org="move" data-k="${h(k)}" data-i="${i}">Ask / agree</button></p>`;
    }).join("");
  }
  const t_played = (t, f) => t.matches.some(m => m.stage === "league" && [m.a, m.b].includes(f.a) && [m.a, m.b].includes(f.b));
  X.views.organise = () => {
    const k = uid() + "|" + (X.role && X.role()) + "|" + lead(); if (k !== key) { key = k; F = null; load(); }
    if (!F) return '<div class="empty">Loading…</div>';
    const month = new Date().toISOString().slice(0, 7), o = overlaps(), s = short(), ct = lead();
    return `<div class="page-title"><h1>Organiser</h1></div>${msg ? `<p>${h(msg)}</p>` : ""}`
      + sec("Announcements", F.ann.map(a => `<p>${a.at > Date.now() ? "🕒 " : "📢 "}${h(a.text)}<br><small>${h(new Date(a.at).toLocaleString())}</small></p>`).join("") || "<p>None.</p>")
      + (staff() ? sec("Schedule an announcement", input("text", "Message") + input("at", "", "datetime-local") + btn("announce", "Schedule")) : "")
      + sec("Volunteer of the month", F.vol.slice(0, 3).map(v => `<p>🙌 ${h(v.id)}: <b>${h(v.name)}</b></p>`).join("") || "<p>Not chosen yet.</p>") + (staff() ? input("vol", "Member name") + btn("vol", `Choose for ${month}`) : "")
      + sec("Date overlaps", o.join("<br>") || "No overlapping wars.")
      + sec("Roster readiness", s.map(x => `${h(x[0])}: ${x[2]} of ${x[1]} members for ${x[1]}v${x[1]}`).join("<br>") || "Every registered clan has enough members.")
      + sec("Change a war date", moves())
      + sec("Waiting list", `<ol>${F.wait.map(w => `<li>${h(w.name)}</li>`).join("")}</ol>` + (ct ? input("wait", "Clan name") + btn("wait", "Join the list") : ""))
      + (uid() ? sec("Season survey", "<p>What did you like?</p>" + input("q1", "") + "<p>What should change?</p>" + input("q2", "") + "<p>Rate the season, 1-5</p>" + input("q3", "", "number") + btn("survey", "Send")) : sec("Season survey", "<p>Sign in to answer.</p>"))
      + (staff() ? sec(`Survey answers (${F.survey.length})`, F.survey.map(a => `<p>${h(a.q3)}/5 · 👍 ${h(a.q1)} · 🔧 ${h(a.q2)}</p>`).join("")) : "");
  };
  document.addEventListener("click", async e => {
    const b = e.target.closest("[data-org]"); if (!b) return;
    const v = id => (document.getElementById("org-" + id)?.value || "").trim(), db = so().db(), k = b.dataset.org, month = new Date().toISOString().slice(0, 7);
    let ref, doc;
    if (k === "announce" && v("text") && v("at")) { ref = db.collection("orgAnnounce").doc(); doc = { text: v("text"), at: new Date(v("at")).getTime() }; }
    if (k === "vol" && v("vol")) { ref = db.collection("orgVolunteer").doc(month); doc = { name: v("vol") }; }
    if (k === "wait" && v("wait")) { ref = db.collection("orgWait").doc(lead()); doc = { name: v("wait"), at: Date.now() }; }
    if (k === "move" && v("d" + b.dataset.i)) { ref = db.collection("orgMove").doc(b.dataset.k + "_" + lead()); doc = { key: b.dataset.k, ct: lead(), date: v("d" + b.dataset.i) }; }
    if (k === "survey" && uid() && v("q3")) { ref = db.collection("orgSurvey").doc(month + "_" + uid()); doc = { q1: v("q1"), q2: v("q2"), q3: v("q3") }; }
    if (!ref) { msg = "Fill in the fields first."; return render(); }
    try { await ref.set(doc); msg = "Saved."; key = ""; } catch (x) { msg = "Could not save. Check that the new Firestore rules are published."; }
    render(); scrollTo(0, 0);
  });
  const app = document.getElementById("app");
  const link = () => { if ((location.hash || "#home") === "#home" && !app.querySelector("[data-orglink]")) app.insertAdjacentHTML("beforeend", '<p data-orglink><a class="btn ghost sm" href="#organise">🗂 Organiser</a></p>'); };
  new MutationObserver(link).observe(app, { childList: true }); link();
  if (location.hash === "#organise" && typeof D !== "undefined" && D) render();
})();
