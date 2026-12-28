"""Writes Firestore mskCoins/all: coins, price and this week's war stats per player. Wars are counted once, so coins survive the season reset."""
import datetime as dt, json, os
import push

INCOME = {1: 200, 0: 100, -1: 50}      # clan treasury per war: win, draw, loss
SALARY, FINE, ATTACKS = 20, 10, 2     # salary per player who attacked, fine per missed attack

def enc(v):
    if isinstance(v, dict): return {"mapValue": {"fields": {k: enc(x) for k, x in v.items()}}}
    if isinstance(v, list): return {"arrayValue": {"values": [enc(x) for x in v]}}
    if isinstance(v, int): return {"integerValue": str(v)}
    if isinstance(v, float): return {"doubleValue": v}
    return {"stringValue": str(v)}

def dec(v):
    t, x = next(iter(v.items()))
    if t == "mapValue": return {k: dec(y) for k, y in x.get("fields", {}).items()}
    if t == "arrayValue": return [dec(y) for y in x.get("values", [])]
    return int(x) if t == "integerValue" else x

def wars():
    for t in json.load(open("data.json", encoding="utf-8")).get("tournaments", []):
        f = "p%s%s.json" % (t["region"] + "_" if t.get("region") else "", t.get("size"))
        P = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
        for m in t.get("matches", []):
            pl = m.get("pl") or P.get(str(m.get("id")))
            if m.get("state") == "warEnded" and pl:
                yield "%s|%s|%s" % (t.get("size"), m.get("id"), m.get("a")), m.get("endTime") or m.get("startTime"), pl, m

def add(state, items, today=None):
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
        sa, sb = ((m.get(x + "Stars") or 0, m.get(x + "Pct") or 0) for x in "ab")
        for side, p in [(x, p) for x in "ab" for p in pl.get(x, [])]:
            att = p.get("a") or []
            club = None
            if m.get(side):
                mine, theirs = (sa, sb) if side == "a" else (sb, sa)
                if m[side] not in clans:
                    clans[m[side]] = {"b": 0, "i": 0, "s": 0, "f": 0}
                club = clans[m[side]]
                if p is pl[side][0]:                  # match income once, before the salaries
                    inc = INCOME[(mine > theirs) - (mine < theirs)]
                    club["b"] += inc; club["i"] += inc
            tag = str(p["t"]).upper().replace("#", "").replace("O", "0")
            bot = tag.startswith("B0T")               # bots never sign in: keep only their market price
            r = people.setdefault(tag, {"q": 20, "l": []} if bot else {"c": 0, "q": 20, "l": [], "w": 0, "a": 0, "s": 0, "f": 0})
            if club:
                pay = min(SALARY, club["b"]) if att else 0
                club["b"] -= pay; club["s"] += pay
                if not bot:
                    fine = min(r["c"], FINE * max(0, ATTACKS - len(att)))
                    r["c"] += pay - fine; club["b"] += fine; club["f"] += fine
                    r["sal"] = r.get("sal", 0) + pay; r["fin"] = r.get("fin", 0) + fine
            if not att:
                continue
            stars = sum(x[0] for x in att)
            r["l"] = (r["l"] + [stars / len(att)])[-3:]
            r["q"] = int(20 + 40 * sum(r["l"]) / len(r["l"]) + 0.5)
            if bot:
                continue
            r["c"] += 10 * (len(att) + stars)
            if week > r["w"]:
                r.update(w=week, a=0, s=0, f=0)
            if week == r["w"]:
                r["a"] += len(att)
                r["s"] += sum(x[0] == 3 for x in att)
                r["f"] += int(len(att) >= 2)
        done.add(key)
    state["done"] = sorted(done)
    return state

def main():
    if not push.enabled():
        return
    url = "https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents/mskCoins/all" % push._sa()["project_id"]
    st, doc = push._http("GET", url)
    if st not in (200, 404):                      # never overwrite the totals after a failed read
        raise SystemExit("coins: read failed %s" % st)
    old = {k: dec(v) for k, v in doc.get("fields", {}).items()}
    new = add(json.loads(json.dumps(old)), wars())
    new.setdefault("p", {})
    if st == 404 or new != old:
        code, res = push._http("PATCH", url, {"fields": {k: enc(v) for k, v in new.items()}})
        if code != 200:
            raise SystemExit("coins: save failed %s %s" % (code, res.get("error", {}).get("message", "")))
        print("coins: saved")

if __name__ == "__main__":
    main()
