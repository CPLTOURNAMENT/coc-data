"""Writes Firestore mskCoins: treasury and trade locks in mskCoins/all, coins / price / weekly war stats per player in mskCoins/p_<last tag letter>
(one document can hold only 40,000 index entries). Bots get nothing. Wars are counted once. Every 60 days the MSK season ends and part of the coins go (season_step)."""
import secrets
import datetime as dt, json, os, urllib.parse
import push

INCOME = {1: 30, 0: 20, -1: 10}        # clan treasury per war, times the war size: win, draw, loss (15v15 win = 450)
SALARY, FINE, ATTACKS = 20, 10, 2     # salary per player who attacked, fine per missed attack
MAX_SALARY, REPAY, MAX_LOAN = 25, 50, 250
BONUS, NEW_FROM = 250, "2027-01-01"     # accounts made from this day: 100 coins + 250 once; older ones keep 500 (also firestore.rules, economy.js)
HOUR, DAY = 3600000, 86400000
CLUB_SHOP = {"boost": 500, "theme": 600, "slot": 200}   # the captain buys these with treasury coins (also economy.js)
SEASON_DAYS, KEEP_WALLET, KEEP_TREASURY = 60, 1000, 2500   # season reset: half is kept, never more than this
IDLE_DAYS = 14                                             # no attack for this long: share price -10%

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

def shields(state, reqs):                              # Fine Shield bought: kept with its time until a later war has a miss
    people, gone = state.setdefault("p", {}), []
    for i, d in reqs.items():
        if d["kind"] == "shield":
            r = people.setdefault(d["tag"], {"c": 0, "q": 20, "l": [], "w": 0, "a": 0, "s": 0, "f": 0})
            if d["at"][:19] not in r.setdefault("fs", []):
                r["fs"].append(d["at"][:19])
            gone.append(i)
    return gone

def games(state, reqs, items, now=None):     # Mystery Box and War Prediction: (finished requests, wallet items to give)
    people, preds, done = state.setdefault("p", {}), state.setdefault("pred", []), state.setdefault("gd", [])
    gone, grants, now = [], [], now or dt.datetime.now(dt.timezone.utc)
    rec = lambda t: people.setdefault(t, {"c": 0, "q": 20, "l": [], "w": 0, "a": 0, "s": 0, "f": 0})
    def pay(t, n):
        rec(t)["b"] = rec(t).get("b", 0) + n
    for i, d in reqs.items():
        if d["kind"] not in ("box", "predict"):
            continue
        gone.append(i)
        if i in done:
            continue
        done.append(i)
        t, at = d["tag"], d["at"][:19]
        if d["kind"] == "box":
            r, day = rec(t), (dt.date.fromisoformat(at[:10]) - dt.date(1970, 1, 1)).days
            week, roll = (day + 3) // 7, secrets.randbelow(100)
            if r.get("box", {}).get("w") == week:
                pay(t, 150)
                continue
            if roll < 40:
                pay(t, 50); res = "50 coins back"
            elif roll < 70:
                r.setdefault("ds", []).append(at); res = "Double Star Ticket for your next war"
            elif roll < 90:
                grants.append((d["uid"], "glow_box_%d" % day)); res = "7-day Name Glow"
            elif roll < 95 or r.get("rare"):
                pay(t, 300); res = "Jackpot: 300 coins"
            else:
                r["rare"] = 1; grants.append((d["uid"], "rare")); res = "Jackpot: Rare Frame"
            r["box"] = {"w": week, "res": res}
        else:
            x = d.get("text", "").split("~")            # war key ~ a or b ~ Man of the Match tag
            try:
                start = dt.datetime.fromisoformat(x[0].split("|")[3].replace("Z", "+00:00"))
                ok = len(x) == 3 and at < (start - dt.timedelta(minutes=10)).astimezone(dt.timezone.utc).isoformat()[:19]
            except (ValueError, IndexError):
                ok = False
            if ok and not any(p["t"] == t and p["k"] == x[0] for p in preds):
                preds.append({"t": t, "k": x[0], "p": x[1], "m": norm(x[2])})
            else:
                pay(t, 50)                              # too late or a second one: money back
    del done[:-300]
    ended = {}
    for key, when, pl, *w in items:
        m = w[0] if w else {}
        ended["%s|%s" % (key, m.get("startTime"))] = (m, pl)
    old = (now - dt.timedelta(days=14)).isoformat()[:19]
    for p in list(preds):
        if p["k"] in ended:
            m, pl = ended[p["k"]]
            sa, sb = ((m.get(s + "Stars") or 0, m.get(s + "Pct") or 0) for s in "ab")
            real = [q for s in "ab" if m.get(s) not in m.get("bots", ()) for q in pl.get(s, []) if q.get("a") and not isbot(q["t"])]
            top = norm(max(real, key=lambda q: (sum(a[0] for a in q["a"]), sum(a[1] for a in q["a"] if len(a) > 1)))["t"]) if real else ""
            if sa == sb:
                pay(p["t"], 50)
            elif p["p"] == ("a" if sa > sb else "b"):
                pay(p["t"], 150 if p["m"] == top else 80)
            preds.remove(p)
        elif p["k"].split("|")[3][:19] < old:           # war never counted
            pay(p["t"], 50); preds.remove(p)
    return gone, grants

def wargames(state, reqs, items, now=None):     # Bounty, War Dare, Pick-5: on the next war of the two clans
    people, open_, done = state.setdefault("p", {}), state.setdefault("g5", []), state.setdefault("gd", [])
    gone, now = [], now or dt.datetime.now(dt.timezone.utc)
    rec = lambda t: people.setdefault(t, {"c": 0, "q": 20, "l": [], "w": 0, "a": 0, "s": 0, "f": 0})
    def pay(t, n):
        rec(t)["b"] = rec(t).get("b", 0) + n
    for i, d in reqs.items():
        k = d["kind"]
        if k not in ("bounty", "dare", "pick5"):
            continue
        gone.append(i)
        if i in done:
            continue
        done.append(i)
        t, n, at = d["tag"], int(d["amt"]), d["at"][:19]
        war, _, arg = d.get("text", "").partition("~")
        clans = sorted(war.split("|"))
        week = ((dt.date.fromisoformat(at[:10]) - dt.date(1970, 1, 1)).days + 3) // 7
        bw = rec(t).get("bw") or [week, 0]
        full = k == "bounty" and bw[0] == week and bw[1] >= 2                     # 2 bounties a week
        extra = k == "bounty" and any(c.get("slot", {}).get("c") == d.get("c") and c["slot"]["w"] == clans for c in state.get("t", {}).values())
        same = sum(e["t"] == t and e["k"] == k and e["w"] == clans and (k != "dare" or e["g"] == arg) for e in open_)
        if len(clans) != 2 or full or same >= (2 if extra else 1):              # Extra Bounty Slot: 2 on that war
            pay(t, n)                                                            # over the limit: money back
            continue
        if k == "bounty":
            rec(t)["bw"] = [week, (bw[1] if bw[0] == week else 0) + 1]
        open_.append({"t": t, "k": k, "w": clans, "g": arg, "n": n, "at": at})
    ended = []
    for key, when, pl, *w in items:
        m = w[0] if w else {}
        ended.append((str(m.get("startTime"))[:19], sorted([str(m.get("a")), str(m.get("b"))]), m, pl))
    ended.sort(key=lambda x: x[0])
    picks = {}
    for e in list(open_):
        at = dt.datetime.fromisoformat(e["at"])
        lo, hi = (at + dt.timedelta(minutes=15)).isoformat()[:19], (at + dt.timedelta(days=5)).isoformat()[:19]
        hit = next((x for x in ended if x[1] == e["w"] and lo <= x[0] < hi), None)
        if not hit:
            if e["at"] < (now - dt.timedelta(days=14)).isoformat()[:19]:
                pay(e["t"], e["n"]); open_.remove(e)
            continue
        start, _, m, pl = hit
        open_.remove(e)
        real = {x: [] if m.get(x) in m.get("bots", ()) else [q for q in pl.get(x, []) if not isbot(q["t"])] for x in "ab"}
        if e["k"] == "pick5":
            picks.setdefault((start, tuple(e["w"])), (real, []))[1].append(e)
            continue
        side = next((x for x in "ab" for q in real[x] if norm(q["t"]) == e["t"]), None)
        if not side:                                                             # not in this war
            pay(e["t"], e["n"])
            continue
        me = next(q for q in real[side] if norm(q["t"]) == e["t"])
        bases = {q.get("p") for q in real["b" if side == "a" else "a"]}          # real enemy bases only
        shots = lambda q: [(a[0], x[0], x[2]) for a, x in zip(q.get("a") or [], q.get("d") or [])]     # stars, base, order
        if e["k"] == "dare":
            mine = shots(me)
            if e["g"] == "perfect" and len(mine) >= 2 and all(s == 3 and b in bases for s, b, _ in mine):
                pay(e["t"], 220)
            elif e["g"] == "clutch" and any(s == 3 and b in bases and b <= 3 for s, b, _ in mine):
                pay(e["t"], 180)
            continue
        base = int(e["g"]) if e["g"].isdigit() else 0
        if base not in bases:
            pay(e["t"], e["n"])
            continue
        hits = [(o, norm(q["t"])) for q in real[side] for s, b, o in shots(q) if s == 3 and b == base]
        pay(*((min(hits)[1], e["n"]) if hits else (e["t"], e["n"] * 80 // 100)))
    for real, entries in picks.values():
        side = {norm(q["t"]): x for x in "ab" for q in real[x]}
        pts = {norm(q["t"]): sum([0, 10, 25, 50][a[0]] + (5 if a[0] == 2 and a[1] >= 90 else 0) for a in q.get("a") or [])
               - 20 * max(0, ATTACKS - len(q.get("a") or [])) for x in "ab" for q in real[x]}
        ranked = []
        for e in entries:
            tags = e["g"].split(",")                                             # captain, vice, three more
            if len(set(tags)) == len(tags) == 5 and all(x in side for x in tags) and all(sum(side[x] == s for x in tags) <= 3 for s in "ab"):
                ranked.append((sum(pts[x] * f for x, f in zip(tags, (2, 1.5, 1, 1, 1))), e))
            else:
                pay(e["t"], e["n"])
        if len(ranked) < 4:
            for _, e in ranked:
                pay(e["t"], e["n"])
            continue
        ranked.sort(key=lambda x: -x[0])
        pot, i = sum(e["n"] for _, e in ranked) * 90 // 100, 0
        while i < 3:
            tied = [e for score, e in ranked if score == ranked[i][0]]
            for e in tied:
                pay(e["t"], pot * sum((50, 30, 20)[i:i + len(tied)]) // 100 // len(tied))
            i += len(tied)
    del done[:-300]
    return gone

def lend(state, reqs, names):                          # approved loans the treasury can pay; returns the requests to delete
    clans, people, gone = state.setdefault("t", {}), state.setdefault("p", {}), []
    for i, d in reqs.items():
        name = names.get(d.get("c"))
        if d.get("ok") != "True" and d.get("ok") is not True or name not in clans or d["tag"].startswith("B0T"):
            continue
        if d["amt"] > MAX_LOAN:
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
        week = (int(ts // 86400) + 3) // 7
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
                    if mine > theirs:
                        people.setdefault(v["tag"], {"c": 0, "q": 20, "l": [], "w": 0, "a": 0, "s": 0, "f": 0})   # a win always pays
                        gain = min(v["amt"] * 3 // 2, club["b"])
                        club["b"] -= gain; people[v["tag"]]["c"] += gain
            rate = cfg.get(name, {})
            fought = sum(1 for p in players if p.get("a"))
            each = min(rate.get("salary", SALARY), MAX_SALARY, club["b"] // fought) if club and fought else 0   # a short treasury is shared equally
            boost = bool(club and club.get("boost") and str(m.get("startTime") or when)[:19] > club["boost"])   # War Booster: this war only
            for p in players:
                tag, att = norm(p["t"]), p.get("a") or []
                r = people.setdefault(tag, {"c": 0, "q": 20, "l": [], "w": 0, "a": 0, "s": 0, "f": 0})
                missed = max(0, ATTACKS - len(att))
                fs = next((x for x in r.get("fs", []) if x < str(m.get("startTime") or when)[:19]), None) if missed else None   # only shields bought before the war
                if fs:
                    r["fs"].remove(fs)
                if club:
                    r["k"] = name                               # the trade lock of this clan covers the player
                    pay = each if att else 0
                    club["b"] -= pay; club["s"] += pay
                    fine = min(r["c"], rate.get("fine", FINE) * (missed - bool(fs)))
                    r["c"] += pay - fine; club["b"] += fine; club["f"] += fine
                    r["sal"] = r.get("sal", 0) + pay; r["fin"] = r.get("fin", 0) + fine
                if att and r.get("owe") and r.get("lc") in clans:       # loan: up to 30 back per war
                    back = max(0, min(r["owe"], r["c"], REPAY))
                    r["c"] -= back; r["owe"] -= back; clans[r["lc"]]["b"] += back
                boss = clans.get(state.get("own", {}).get(tag))
                if boss and att:                                  # contract: the owner club earns 10 a star
                    gain = 10 * sum(x[0] for x in att)
                    boss["b"] += gain; boss["i"] += gain
                stars = sum(x[0] for x in att)
                if att or not fs:                                  # a missed attack counts as 0 stars, unless a Fine Shield covers it
                    r["l"] = (r["l"] + [stars / (ATTACKS - bool(fs))])[-3:]
                    r["q"] = int(20 + 40 * sum(r["l"]) / len(r["l"]) + 0.5)
                    if r.get("idle") and not att:                  # still away: the 10% stays off
                        r["q"] = max(20, r["q"] * 9 // 10)
                if not att:
                    continue
                r["la"] = max(r.get("la", ""), str(when)[:10])
                r.pop("idle", None)
                ds = None if boost else next((x for x in r.get("ds", []) if x < str(m.get("startTime") or when)[:19]), None)   # Double Star Ticket, kept when the booster already doubles
                if ds:
                    r["ds"].remove(ds)
                r["c"] += 10 * (len(att) + stars * (2 if boost or ds else 1))
                if week > r["w"]:
                    r.update(w=week, a=0, s=0, f=0, two=0)
                if week == r["w"]:
                    r["a"] += len(att)
                    r["two"] = r.get("two", 0) + sum(x[0] >= 2 for x in att)     # for a rerolled mission
                    r["s"] += sum(x[0] == 3 for x in att)
                    r["f"] += int(len(att) >= 2)
            if boost:
                del club["boost"]
        everyone = [p for players in sides.values() for p in players if p.get("a")]     # real players only
        if everyone:                                            # man of the match
            top = norm(max(everyone, key=lambda p: (sum(x[0] for x in p["a"]), sum(x[1] for x in p["a"] if len(x) > 1)))["t"])
            if "c" in people.get(top, {}):
                people[top]["c"] += 50
        done.add(key)
    state["done"] = sorted(done)
    return state

def join_bonus(state, verified, user):     # once per tag: clan approved + tag proved with the API token
    people = state.setdefault("p", {})
    for tag, v in verified.items():
        if isbot(tag) or people.get(tag, {}).get("join"):
            continue
        u = user(v.get("uid", ""))
        lead = u.get("role") in ("captain", "vice")
        if not (lead or u.get("chatOk") is True) or norm(u.get("playerTag" if lead else "chatTag", "")) != tag:
            continue
        r = people.setdefault(tag, {"c": 0, "q": 20, "l": [], "w": 0, "a": 0, "s": 0, "f": 0})
        r["join"] = 1
        if str(u.get("createdAt", ""))[:10] >= NEW_FROM:
            r["b"] = BONUS                   # kept apart from "c", so fines never touch it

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

def new_record(): return {"c": 0, "q": 20, "l": [], "w": 0, "a": 0, "s": 0, "f": 0}

def season_start(state, now):        # season 1 starts the first day this code runs; economy.js and the rules read "next"
    if "season" not in state:
        state["season"] = {"n": 1, "next": (int(now.timestamp() // 86400) + SEASON_DAYS) * DAY}

def club_shop(state, reqs, names, now):      # treasury purchases; returns the requests to delete
    clans, done, gone, ms = state.setdefault("t", {}), state.setdefault("cs", []), [], int(now.timestamp() * 1000)
    for i, d in sorted(reqs.items(), key=lambda x: str(x[1].get("at"))):
        gone.append(i)
        key = "%s|%s" % (i, d.get("at"))
        if key in done:                      # the delete failed last time: never charge twice
            continue
        done.append(key)
        item, name = d.get("item"), names.get(norm(d.get("c", "")))
        club, pair = clans.get(name), sorted(str(d.get("w", "")).split("|"))
        if not club or item not in CLUB_SHOP or item == "slot" and (len(pair) != 2 or name not in pair):
            continue
        busy = club.get("theme", [0, 0])[1] > ms if item == "theme" else bool(club.get(item))
        if busy or club["b"] < CLUB_SHOP[item]:
            continue
        club["b"] -= CLUB_SHOP[item]
        at = str(d.get("at", ""))[:19]
        club[item] = [ms, ms + 7 * DAY] if item == "theme" else at if item == "boost" else {"w": pair, "c": d["c"], "at": at}
    del done[:-100]
    return gone

def expire(state, items, now):       # a bounty slot ends once its war is counted, or after 14 days
    ended = [(str(m.get("startTime"))[:19], sorted([str(m.get("a")), str(m.get("b"))])) for _, _, _, *w in items for m in w]
    old = (now - dt.timedelta(days=14)).isoformat()[:19]
    for club in state.get("t", {}).values():
        s = club.get("slot")
        if s and (s["at"] < old or any(w == s["w"] and start > s["at"] for start, w in ended)):
            del club["slot"]

def idle(state, today):              # no attack for 14 days: share price -10%, once, never under 20
    old = (today - dt.timedelta(days=IDLE_DAYS)).isoformat()
    for r in state.get("p", {}).values():
        if r.setdefault("la", today.isoformat()) <= old and not r.get("idle"):
            r["idle"] = 1
            r["q"] = max(20, r.get("q", 20) * 9 // 10)

def owners(verified, users):         # the one tag whose war coins show in each account's wallet
    own = {}
    for tag, v in sorted(verified.items()):
        u = users.get(v.get("uid"))
        if u is None:
            continue
        cur = norm(u.get("playerTag" if u.get("role") in ("captain", "vice") else "chatTag", ""))
        if v["uid"] not in own or tag == cur:
            own[v["uid"]] = tag
    return own

def season_begin(state, owned, now):     # reset day, first half: investments, treasuries and coins nobody has claimed
    se, ms = state["season"], int(now.timestamp() * 1000)
    while se["next"] <= ms:
        se["next"] += SEASON_DAYS * DAY
    se["n"] += 1
    people, clans = state.setdefault("p", {}), state.setdefault("t", {})
    for v in state.get("inv", []):       # an open investment goes back first, so it cannot hide coins from the cut
        club = clans.setdefault(v["clan"], {"b": 0, "i": 0, "s": 0, "f": 0})
        back = max(0, min(v["amt"], club["b"]))
        club["b"] -= back
        people.setdefault(v["tag"], new_record())["c"] += back
    state["inv"] = []
    for club in clans.values():
        club["b"] = min(max(club["b"], 0) // 2, KEEP_TREASURY)
    for tag, r in people.items():
        if tag not in owned:
            r["c"], r["b"] = min((r.get("c", 0) + r.get("b", 0)) // 2, KEEP_WALLET), 0

def cut_wallet(wallet, user, record, people):    # one account: sell every share, keep half. Returns the new "delta"
    base = 100 if str(user.get("createdAt", ""))[:10] >= NEW_FROM else 500     # same as firestore.rules
    sale = 0
    for tag, n in wallet.get("shares", {}).items():
        q = people.get(tag, {}).get("q", 0)
        sale += n * (q + (-q // 20))                     # price minus the 5% fee (rounded up)
    earned = record.get("c", 0) + record.get("b", 0) if record else 0
    keep = max(0, min((base + earned + wallet.get("delta", 0) + sale) // 2, KEEP_WALLET))
    war = max(0, keep - base) if record is not None else 0
    if record is not None:
        record["c"], record["b"] = war, 0
    return keep - base - war

def changed(path, stored, state):    # writes for the mskCoins documents that differ; "stored" is brought up to date
    packed, writes = pack(state), []
    for i in stored:
        if i.startswith("p_"):
            packed.setdefault(i, {"p": {}})
    for i, d in packed.items():
        if stored.get(i) != d:
            writes.append({"update": {"name": "%s/mskCoins/%s" % (path, i), "fields": {k: enc(v) for k, v in d.items()}}})
            stored[i] = json.loads(json.dumps(d))
    return writes

def season_step(root, path, now, due):    # 60 day reset. mskReset/todo keeps the accounts still to do, so none is cut twice
    todo, users = docs(root, "mskReset").get("todo", {}), None
    if not todo.get("u") and now.timestamp() * 1000 < due:
        return
    stored = docs(root, "mskCoins")
    state = unpack(json.loads(json.dumps(stored)))
    def save(writes):
        commit(root, writes + changed(path, stored, state)
               + [{"update": {"name": "%s/mskReset/todo" % path, "fields": {k: enc(v) for k, v in todo.items()}}}])
    if not todo.get("u"):
        users = docs(root, "users")
        own = owners(docs(root, "mskVerified"), users)
        season_begin(state, set(own.values()), now)
        todo = {"u": sorted(users), "own": own}
        save([])
        print("coins: season %d started, %d accounts to cut" % (state["season"]["n"], len(users)))
    users = docs(root, "users") if users is None else users
    while todo["u"]:
        batch, todo["u"] = todo["u"][:200], todo["u"][200:]
        wallets = {d["name"].rsplit("/", 1)[1]: d for d in raw(root, "mskWallets")}
        writes = []
        for uid in batch:
            doc, tag = wallets.get(uid), todo.get("own", {}).get(uid)
            record = state["p"].setdefault(tag, new_record()) if tag else None
            delta = cut_wallet(fields(doc) if doc else {}, users.get(uid, {}), record, state["p"])
            if doc or delta:
                writes.append({"update": {"name": "%s/mskWallets/%s" % (path, uid), "fields": {"delta": enc(delta), "shares": enc({})}},
                               "updateMask": {"fieldPaths": ["delta", "shares"]},      # a wallet used meanwhile: all fails, next run retries
                               "currentDocument": {"updateTime": doc["updateTime"]} if doc else {"exists": False}})
        save(writes)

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
    reqs = docs(root, "mskSpend")
    asks = docs(root, "mskClubShop")                      # read after mskSpend: a slot bought before a bounty is always seen
    utc = dt.datetime.now(dt.timezone.utc)
    season_start(new, utc)
    used = shields(new, reqs)                             # before the wars are counted
    bought = club_shop(new, asks, names, utc)             # also before: a War Booster reaches the next war
    add(new, wars(data), cfg=cfg)
    now = dt.datetime.now(dt.timezone.utc).timestamp()
    auction(new, docs(root, "mskBids").values(), names, (int(now // 86400) + 3) // 7)
    gone = invest(new, reqs, names) + used
    played, grants = games(new, reqs, list(wars(data)))
    gone += played + wargames(new, reqs, list(wars(data)))
    expire(new, list(wars(data)), utc)
    idle(new, utc.date())
    loans = lend(new, docs(root, "mskLoan"), names)
    join_bonus(new, docs(root, "mskVerified"), lambda uid: fields(push._http("GET", "%s/users/%s" % (root, uid))[1]))
    new["max"] = {}                                       # invest limit per clan: war size x 20, at most 500
    for t in tours:
        for x in t.get("teams", []):
            if x.get("tag") and not x.get("bot"):
                k = norm(x["tag"])
                new["max"][k] = max(new["max"].get(k, 0), min(500, 20 * int(t.get("size") or 5)))
    new["lock"] = locks(data, new["p"], int(now * 1000))
    themes = lambda s: {n: c["theme"] for n, c in s.get("t", {}).items() if c.get("theme")}
    painted = themes(stored.get("all", {}))
    writes = changed(path, stored, new)
    if themes(new) != painted:                            # public copy: war pages are open to everyone
        writes.append({"update": {"name": "%s/mskLooks/themes" % path, "fields": {"t": enc(themes(new))}}})
    writes += [{"transform": {"document": "%s/mskWallets/%s" % (path, u), "fieldTransforms": [
        {"fieldPath": "items", "appendMissingElements": {"values": [{"stringValue": item}]}}]}} for u, item in grants]
    if writes:
        commit(root, writes)
        print("coins: saved %d documents, %d real players" % (len(writes), len(new["p"])))
    for i in gone:                                        # only after the treasury is safely saved
        push._http("DELETE", "%s/mskSpend/%s" % (root, i))
    for i in loans:
        push._http("DELETE", "%s/mskLoan/%s" % (root, i))
    for i in bought:
        push._http("DELETE", "%s/mskClubShop/%s" % (root, i))
    season_step(root, path, utc, new["season"]["next"])

if __name__ == "__main__":
    main()
