/* ideas 161-163, 165, 166, 169-172: the "Fun zone" page inside My clan */
(() => {
  const X = window.X; if (!X) return;
  const h = v => String(v ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const so = () => X.social || {}, me = () => (so().me && so().me()) || {};
  const ct = () => String((["captain", "vice"].includes(me().role) ? me().clan : me().chatOk && me().chatClan) || "").replace("#", "");
  let F = null, key = "", msg = "";
  const load = async () => {
    const json = u => fetch(u).then(r => r.json()).catch(() => ({}));
    const [R, W] = await Promise.all([json("roster.json"), json("warplan.json")]);
    let cards = [], err = "";
    try { cards = (await so().db().collection("funCards").where("ct", "==", ct()).limit(100).get()).docs.map(d => d.data()); } catch (e) { err = "Saved cards could not be read. Publish the new Firestore rule."; }
    const war = (W.wars || []).filter(w => w.ct === "#" + ct()).sort((a, b) => b.end - a.end)[0];
    F = { players: Object.entries((((R.clans || {})["#" + ct()]) || {}).players || {}).filter(([, p]) => p.active !== false), war: war ? String(war.end) : "", cards, err };
    render();
  };
  const friends = () => { try { return JSON.parse(localStorage.getItem("msk-friends")) || []; } catch (e) { return []; } };
  function stats() {
    const S = {};
    D.tournaments.forEach(t => t.matches.forEach(m => ["a", "b"].forEach(side => ((m.pl || {})[side] || []).forEach(p => {
      const s = S[p.t] || (S[p.t] = { stars: 0, n: 0, heart: 0, th: {} });
      (p.a || []).forEach(([st, pct], i) => {
        s.stars += st; s.n++; if (st === 2 && pct >= 99) s.heart++;
        const th = ((p.d || [])[i] || [])[1]; if (th) { const x = s.th[th] || (s.th[th] = [0, 0]); x[0] += st; x[1]++; }
      });
    }))));
    return S;
  }
  function quickest(mine) {
    const best = {};
    D.tournaments.forEach(t => t.matches.forEach(m => ["a", "b"].forEach(k => ((m.pl || {})[k] || []).forEach(p => (p.a || []).forEach((a, i) => {
      const s = (p.s || [])[i]; if (a[0] === 3 && s && mine.includes(p.t) && !(best[p.t] <= s)) best[p.t] = s;
    })))));
    return Object.entries(best).sort((a, b) => a[1] - b[1]).slice(0, 3);
  }
  const sec = (t, b) => `<section><h2>${t}</h2>${b}</section>`;
  const field = (id, label, v, extra = "") => `<p>${label}<br><input id="fun-${id}" value="${h(v)}" ${extra} style="max-width:100%"></p>`;
  X.views.clanfun = () => {
    const uid = (so().user && so().user() || {}).uid, k = ct() + "|" + uid;
    if (!ct() || !uid) return `<div class="empty">Sign in and join a clan to use the Fun zone.</div>`;
    if (k !== key) { key = k; F = null; load(); }
    if (!F) return `<div class="empty">Loading…</div>`;
    const c = F.cards.find(x => x.uid === uid) || {}, S = stats(), name = t => (F.players.find(([x]) => x === t) || [, { n: t }])[1].n;
    const opts = sel => `<option value="">Choose</option>` + F.players.map(([t, p]) => `<option value="${h(t)}"${t === sel ? " selected" : ""}>${h(p.n)}</option>`).join("");
    const kudos = t => F.cards.reduce((n, x) => n + (x.kudos || []).filter(q => q.to === t).length, 0);
    const today = new Date().toLocaleDateString("en-CA").slice(5), bday = F.cards.filter(x => x.birthday === today && x.p);
    const cur = x => F.war && x.war === F.war;
    const list = ts => ts.map(t => [t, S[t] || { stars: 0, n: 0 }]).sort((a, b) => b[1].stars - a[1].stars).map(([t, s], i) => `<li>${i + 1}. ${h(name(t))}: ${s.stars}★ (${s.n} attacks)</li>`).join("");
    const hearts = F.players.map(([t]) => [t, (S[t] || {}).heart || 0]).filter(x => x[1]).sort((a, b) => b[1] - a[1]).slice(0, 3);
    const th = Object.entries((S[c.p] || {}).th || {}).sort((a, b) => b[1][0] / b[1][1] - a[1][0] / a[1][1]);
    return `<div class="page-title"><h1>Fun zone</h1></div>${msg || F.err ? `<p>${h(msg || F.err)}</p>` : ""}`
      + (bday.length ? sec("🎂 Happy birthday", bday.map(x => `<b>${h(name(x.p))}</b>`).join(", ")) : "")
      + sec("My player card", `<p>I am<br><select id="fun-p">${opts(c.p)}</select></p>` + field("number", "Jersey number", c.number, 'type="number" min="0" max="99"') + field("emoji", "Celebration emoji", c.emoji, 'maxlength="8"')
        + field("birthday", "Birthday, optional (MM-DD), shown to your clan", c.birthday, 'maxlength="5" placeholder="04-14"')
        + (F.war ? field("pledge", "Star pledge for this war (0-6)", cur(c) ? c.pledge : "", 'type="number" min="0" max="6"') + field("call", "Call your shot", cur(c) ? c.call : "", 'maxlength="60" placeholder="Base 5, 3 stars"') : "")
        + `<button type="button" class="btn sm" data-fun="save">Save</button>`)
      + sec("Kudos", `<select id="fun-to">${opts()}</select> <button type="button" class="btn sm" data-fun="kudos">👏 Kudos</button>`)
      + sec("Clan cards", `<ul>${F.cards.filter(x => x.p).map(x => `<li>${h(x.emoji)} <b>${h(name(x.p))}</b>${x.number ? " #" + h(x.number) : ""} · 👏 ${kudos(x.p)}${cur(x) && x.pledge ? ` · pledge ${h(x.pledge)}★` : ""}${cur(x) && x.call ? ` · ${h(x.call)}` : ""}</li>`).join("") || "<li>No cards yet.</li>"}</ul>`)
      + sec("💔 99% heartbreak", hearts.length ? hearts.map(([t, n]) => `${h(name(t))} × ${n}`).join("<br>") : "Nobody yet.")
      + sec("⚡ Quickest 3★", quickest(F.players.map(([t]) => t)).map(([t, s]) => `${h(name(t))}: ${s}s`).join("<br>") || "Shows after new wars are synced.")
      + sec("My best opponent TH", th.length ? th.slice(0, 3).map(([l, [s, n]]) => `TH${h(l)}: ${(s / n).toFixed(2)}★ average (${n})`).join("<br>") : "Save “I am” above; needs league war attacks.")
      + sec("Friends board", `<ol style="list-style:none;padding:0">${list(friends().filter(t => F.players.some(([x]) => x === t))) || "<li>Add friends below.</li>"}</ol><select id="fun-friend">${opts()}</select> <button type="button" class="btn sm" data-fun="friend">Add / remove</button>`);
  };
  document.addEventListener("click", async e => {
    const b = e.target.closest("[data-fun]"); if (!b || !F) return;
    const v = id => (document.getElementById("fun-" + id) || {}).value || "", uid = so().user().uid;
    if (b.dataset.fun === "friend") {
      const t = v("friend"); if (!t) return;
      const l = friends(); try { localStorage.setItem("msk-friends", JSON.stringify(l.includes(t) ? l.filter(x => x !== t) : [...l, t])); } catch (x) { }
      return render();
    }
    const old = F.cards.find(x => x.uid === uid) || {};
    const doc = { ct: ct(), uid, p: old.p || "", number: old.number || "", emoji: old.emoji || "", birthday: old.birthday || "", pledge: old.pledge || "", call: old.call || "", war: old.war || "", kudos: old.kudos || [] };
    if (b.dataset.fun === "save") {
      ["p", "number", "emoji", "birthday"].forEach(k => doc[k] = v(k).trim());
      if (F.war) Object.assign(doc, { pledge: v("pledge"), call: v("call").trim(), war: F.war });
    } else {
      const to = v("to"); if (!to || to === doc.p) return;
      if (doc.kudos.some(q => q.to === to && q.war === F.war)) { msg = "Already given for this war."; return render(); }
      doc.kudos = [...doc.kudos, { to, war: F.war }].slice(-50);
    }
    try { await so().db().collection("funCards").doc(ct() + "_" + uid).set(doc); F.cards = [...F.cards.filter(x => x.uid !== uid), doc]; msg = "Saved."; }
    catch (x) { msg = "Could not save. Publish the new Firestore rule."; }
    render();
  });
})();
