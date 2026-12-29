"""Writes Firestore mskCoins: treasury and trade locks in mskCoins/all, coins / price / weekly war stats per player in mskCoins/p_<last tag letter>
(one document can hold only 40,000 index entries). Bots get nothing. Wars are counted once, so coins survive the season reset."""
import datetime as dt, json, os, urllib.parse
import push

INCOME = {1: 30, 0: 20, -1: 10}        # clan treasury per war, times the war size: win, draw, loss (15v15 win = 450)
SALARY, FINE, ATTACKS = 20, 10, 2     # salary per player who attacked, fine per missed attack
HOUR = 3600000

def enc(v):
    if isinstance(v, dict): return {"mapValue": {"fields": {k: enc(x) for k, x in v.items()}}}
    if isinstance(v, list): return {"arrayValue": {"values": [enc(x) for x in v]}}
    if isinstance(v, bool): return {"booleanValue": v}
    if isinstance(v, int): return {"integerValue": str(v)}
    if isinstance(v, float): return {"doubleValue": v}
    return {"stringValue": str(v)}

def dec(v):
    t, x = next(iter(v.items()))
    if t == "mapValue": return {k: dec(y) for k, y in x.get("fields", {}).items()}
    if t == "arrayValue": return [dec(y) for y in x.get("values", [])]
    return int(x) if t == "integerValue" else x

def norm(tag): return str(tag).upper().replace("#", "").replace("O", "0")

def isbot(tag): return norm(tag).startswith("B0T")      # real Clash of Clans tags never contain B or T

def botnames(t): return {x["name"] for x in t.get("teams", []) if x.get("bot") or isbot(x.get("tag", ""))}

def lineups(t):
    f = "p%s%s.json" % (t["region"] + "_" if t.get("region") else "", t.get("size"))
    return json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}

def wars(data=None):
    for t in (data or json.load(open("data.json", encoding="utf-8"))).get("tournaments", []):
        P, bots = lineups(t), botnames(t)
        for m in t.get("matches", []):
            pl = m.get("pl") or P.get(str(m.get("id")))
            if m.get("state") == "warEnded" and pl:
                yield "%s|%s|%s" % (t.get("size"), m.get("id"), m.get("a")), m.get("endTime") or m.get("startTime"), pl, dict(m, bots=bots, size=t.get("size"))

def raw(base, name):                                    # every document of a collection
    page = ""
    while True:
        st, js = push._http("GET", "%s/%s?pageSize=300%s" % (base, name, "&pageToken=" + urllib.parse.quote(page) if page else ""))
        if st != 200:
            raise SystemExit("coins: read %s failed %s" % (name, st))
        yield from js.get("documents", [])
        page = js.get("nextPageToken", "")
        if not page:
            return

def fields(d): return {k: dec(v) for k, v in d.get("fields", {}).items()}

def docs(base, name): return {d["name"].rsplit("/", 1)[1]: fields(d) for d in raw(base, name)}      # {id: fields}

def auction(state, bids, names, week):                  # last week's sealed bids: highest one that the treasury can pay wins
    last, own, clans, sold = state.get("aw", 0), state.setdefault("own", {}), state.setdefault("t", {}), set()
    for b in sorted(bids, key=lambda b: (-b["amt"], b["at"])):
        tag, buyer = b["t"], names.get(b["c"])
        seller = own.get(tag)
        if isbot(tag) or not last < b["w"] < week or tag in sold or buyer not in clans or buyer == seller or clans[buyer]["b"] < b["amt"]:
            continue
        clans[buyer]["b"] -= b["amt"]
        if seller in clans:
            clans[seller]["b"] += b["amt"]               # transfer fee goes to the old club
        own[tag] = buyer
        sold.add(tag)
    state["aw"] = week - 1

def invest(state, reqs, names):                        # new investments go into the treasury; returns the documents to delete
    seen, clans, inv, gone, keep = set(state.get("seen", [])), state.setdefault("t", {}), state.setdefault("inv", []), [], []
    week_ago = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)).isoformat()[:19]
    for i, d in reqs.items():
        if d["kind"] == "ad" and d["at"][:19] < week_ago:
            gone.append(i)
        if d["kind"] != "invest":
            continue
        name = names.get(d["c"])
        if not name:                    # clan not in a tournament yet: the request waits, the paid coins are not lost
            continue
        gone.append(i)
        keep.append(i)
        if i in seen:
            continue
        clans.setdefault(name, {"b": 0, "i": 0, "s": 0, "f": 0})["b"] += d["amt"]
        inv.append({"tag": d["tag"], "clan": name, "amt": d["amt"], "at": d["at"][:19]})
    state["seen"] = keep
    return gone

def lend(state, reqs, names):                          # approved loans the treasury can pay; returns the requests to delete
    clans, people, gone = state.setdefault("t", {}), state.setdefault("p", {}), []
    for i, d in reqs.items():
        name = names.get(d.get("c"))
        if d.get("ok") != "True" and d.get("ok") is not True or name not in clans or d["tag"].startswith("B0T"):
            continue
        r = people.setdefault(d["tag"], {"c": 0, "q": 20, "l": [], "w": 0, "a": 0, "s": 0, "f": 0})
        if not r.get("owe"):
            if clans[name]["b"] < d["amt"]:
                continue
            clans[name]["b"] -= d["amt"]
            r["c"] += d["amt"]; r["owe"] = d["amt"]; r["lc"] = name
        gone.append(i)
    return gone

def add(state, items, today=None, cfg={}):
    cut = ((today or dt.date.today()) - dt.timedelta(days=62)).isoformat()   # older wars are ignored, so "done" stays small
    done, people = {k for k in state.get("done", []) if k.rsplit("|", 1)[-1] >= cut}, state.setdefault("p", {})
    clans = state.setdefault("t", {})
    for key, when, pl, *war in sorted(items, key=lambda w: str(w[1])):
        if not when:
            continue
        key = "%s|%s" % (key, str(when)[:10])       # the same fixture comes back next season: the date keeps it apart
        if key in done or str(when)[:10] < cut:
            continue
        ts = dt.datetime.fromisoformat(str(when).replace("Z", "+00:00")).timestamp()
        week = (int((ts + 19800) // 86400) + 3) // 7
        m = war[0] if war else {}
        sides = {}
        for x in "ab":
            real = [] if m.get(x) in m.get("bots", ()) else [p for p in pl.get(x, []) if not isbot(p["t"])]
            if real:
                sides[x] = real
        if not sides:                                   # bots against bots: nothing to count
            continue
        sa, sb = ((m.get(x + "Stars") or 0, m.get(x + "Pct") or 0) for x in "ab")
        for side, players in sides.items():
            name, club = m.get(side), None
            if name:
                mine, theirs = (sa, sb) if side == "a" else (sb, sa)
                club = clans.setdefault(name, {"b": 0, "i": 0, "s": 0, "f": 0})
                inc = INCOME[(mine > theirs) - (mine < theirs)] * int(m.get("size") or len(players))  # once, before the salaries
                club["b"] += inc; club["i"] += inc
                bonus = 1000 if m.get("stage") == "final" and mine > theirs else 0               # cup prize
                bonus += 100 if sum(x[0] == 3 for q in players for x in q.get("a") or []) >= 10 else 0   # sponsor target
                club["b"] += bonus; club["i"] += bonus
                for v in [v for v in state.get("inv", []) if v["clan"] == name and str(m.get("startTime", ""))[:19] > v["at"]]:
                    state["inv"].remove(v)                  # one war decides: win pays 1.5x, else it stays in the treasury
                    if mine > theirs and v["tag"] in people:
                        gain = min(v["amt"] * 3 // 2, club["b"])
                        club["b"] -= gain; people[v["tag"]]["c"] += gain
            rate = cfg.get(name, {})
            fought = sum(1 for p in players if p.get("a"))
            each = min(rate.get("salary", SALARY), club["b"] // fought) if club and fought else 0   # a short treasury is shared equally
            for p in players:
                tag, att = norm(p["t"]), p.get("a") or []
                r = people.setdefault(tag, {"c": 0, "q": 20, "l": [], "w": 0, "a": 0, "s": 0, "f": 0})
                if club:
                    r["k"] = name                               # the trade lock of this clan covers the player
                    pay = each if att else 0
                    club["b"] -= pay; club["s"] += pay
                    fine = min(r["c"], rate.get("fine", FINE) * max(0, ATTACKS - len(att)))
                    r["c"] += pay - fine; club["b"] += fine; club["f"] += fine
                    r["sal"] = r.get("sal", 0) + pay; r["fin"] = r.get("fin", 0) + fine
                if att and r.get("owe") and r.get("lc") in clans:       # loan: up to 30 back per war
                    back = max(0, min(r["owe"], r["c"], 30))
                    r["c"] -= back; r["owe"] -= back; clans[r["lc"]]["b"] += back
                boss = clans.get(state.get("own", {}).get(tag))
                if boss and att:                                  # contract: the owner club earns 10 a star
                    gain = 10 * sum(x[0] for x in att)
                    boss["b"] += gain; boss["i"] += gain
                if not att:
                    continue
                stars = sum(x[0] for x in att)
                r["l"] = (r["l"] + [stars / len(att)])[-3:]
                r["q"] = int(20 + 40 * sum(r["l"]) / len(r["l"]) + 0.5)
                r["c"] += 10 * (len(att) + stars)
                if week > r["w"]:
                    r.update(w=week, a=0, s=0, f=0)
                if week == r["w"]:
                    r["a"] += len(att)
                    r["s"] += sum(x[0] == 3 for x in att)
                    r["f"] += int(len(att) >= 2)
        everyone = [p for x in "ab" for p in pl.get(x, []) if p.get("a")]
        if everyone:                                            # man of the match
            top = norm(max(everyone, key=lambda p: (sum(x[0] for x in p["a"]), sum(x[1] for x in p["a"] if len(x) > 1)))["t"])
            if "c" in people.get(top, {}):
                people[top]["c"] += 50
        done.add(key)
    state["done"] = sorted(done)
    return state

def millis(s): return int(dt.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp() * 1000)

def locks(data, people, now):       # no share trading from the start of a war until it is counted: {clan name or player tag: {f, u}}
    spans = {}
    def put(key, f, u):
        if key and u > now:
            spans.setdefault(key, []).append((f, u))
    for t in data.get("tournaments", []):
        P, bots, played = lineups(t), botnames(t), set()
        for m in t.get("matches", []):
            if m.get("state") == "warEnded" or m.get("source") == "manual":
                if m.get("stage") == "league":
                    played.add((m.get("a"), m.get("b")))
                continue
            if not m.get("startTime"):
                continue
            f = millis(m["startTime"])
            u = f + 96 * HOUR                           # never locked for ever
            pl = m.get("pl") or P.get(str(m.get("id"))) or {}
            for x in "ab":
                name = m.get(x)
                if name in bots:
                    continue
                put(name, f, u)
                for p in pl.get(x, []):                  # a player who moved to this clan since his last counted war
                    tag = norm(p["t"])
                    if tag in people and people[tag].get("k") != name:
                        put(tag, f, u)
        for x in t.get("fixtures", []):                  # locks on time even when a sync run is late
            if (x.get("a"), x.get("b")) in played:
                continue
            try:
                f, e = (millis("%sT%s:00+00:00" % (x["date"], x[k])) for k in ("start", "end"))
            except (KeyError, ValueError):
                continue
            e += 24 * HOUR if e <= f else 0
            for name in (x.get("a"), x.get("b")):
                if name not in bots:
                    put(name, f, e + 48 * HOUR)
    out = {}
    for key, found in spans.items():
        found.sort()
        f, u = found[0]
        for a, b in found[1:]:
            if a <= u:
                u = max(u, b)
        out[key] = {"f": f, "u": u}
    return out

def purge(state, bots):             # takes away whatever bots got before this version
    state["p"] = {k: v for k, v in state.get("p", {}).items() if not isbot(k)}
    state["t"] = {k: v for k, v in state.get("t", {}).items() if k not in bots}
    state["own"] = {k: v for k, v in state.get("own", {}).items() if not isbot(k) and v not in bots}

def shard(tag): return "p_" + (tag[-1] if tag[-1].isalnum() else "_")

def unpack(stored):                 # the mskCoins documents as one state (also reads the old single-document form)
    state = dict(stored.get("all", {}))
    people = dict(state.pop("p", {}))
    for i, d in stored.items():
        if i.startswith("p_"):
            people.update(d.get("p", {}))
    state["p"] = people
    return state

def pack(state):
    out = {"all": {k: v for k, v in state.items() if k != "p"}}
    for tag, r in state.get("p", {}).items():
        if tag:
            out.setdefault(shard(tag), {"p": {}})["p"][tag] = r
    return out

def commit(root, writes):           # all writes or none
    code, res = push._http("POST", root + ":commit", {"writes": writes})
    if code != 200:
        raise SystemExit("coins: save failed %s %s" % (code, res.get("error", {}).get("message", "")))

def refund(root, prices):           # once: shares of bot players go back into the wallet at their last price
    for d in raw(root, "mskWallets"):
        w = fields(d)
        shares = w.get("shares", {})
        bad = [k for k in shares if isbot(k)]
        if not bad:
            continue
        back = sum(shares[k] * prices.get(k, 0) for k in bad)
        commit(root, [{"update": {"name": d["name"], "fields": {"delta": enc(w.get("delta", 0) + back),
                                  "shares": enc({k: v for k, v in shares.items() if k not in bad})}},
                       "updateMask": {"fieldPaths": ["delta", "shares"]}, "currentDocument": {"updateTime": d["updateTime"]}}])

def main():
    if not push.enabled():
        return
    path = "projects/%s/databases/(default)/documents" % push._sa()["project_id"]
    root = "https://firestore.googleapis.com/v1/" + path
    data = json.load(open("data.json", encoding="utf-8"))
    tours = data.get("tournaments", [])
    stored = docs(root, "mskCoins")                     # stops here after a failed read: totals are never overwritten
    old_form = stored.get("all", {}).get("p")
    if old_form is not None:
        refund(root, {k: v.get("q", 0) for k, v in old_form.items() if isbot(k)})
    new = unpack(json.loads(json.dumps(stored)))
    names = {norm(x["tag"]): x["name"] for t in tours for x in t.get("teams", []) if x.get("tag") and not x.get("bot") and not isbot(x["tag"])}
    purge(new, set().union(*[botnames(t) for t in tours]) - set(names.values()))
    cfg = {names[k]: v for k, v in docs(root, "mskClubCfg").items() if k in names}
    add(new, wars(data), cfg=cfg)
    now = dt.datetime.now(dt.timezone.utc).timestamp()
    auction(new, docs(root, "mskBids").values(), names, (int((now + 19800) // 86400) + 3) // 7)
    reqs = docs(root, "mskSpend")
    gone = invest(new, reqs, names)
    loans = lend(new, docs(root, "mskLoan"), names)
    new["lock"] = locks(data, new["p"], int(now * 1000))
    packed = pack(new)
    for i in stored:
        if i.startswith("p_"):
            packed.setdefault(i, {"p": {}})
    writes = [{"update": {"name": "%s/mskCoins/%s" % (path, i), "fields": {k: enc(v) for k, v in d.items()}}}
              for i, d in packed.items() if stored.get(i) != d]
    if writes:
        commit(root, writes)
        print("coins: saved %d documents, %d real players" % (len(writes), len(new["p"])))
    for i in gone:                                        # only after the treasury is safely saved
        push._http("DELETE", "%s/mskSpend/%s" % (root, i))
    for i in loans:
        push._http("DELETE", "%s/mskLoan/%s" % (root, i))

if __name__ == "__main__":
    main()
