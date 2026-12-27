#!/usr/bin/env python3
"""Internal 5v5 war tournaments (internal.js, #internal). Run by .github/workflows/internal.yml every 5 minutes.

What it does
  1. Reads the public Firestore collection internalWatch (one small doc per clan per month:
     {ck, clanTag, clanName, y, m, squads:[{n, m:[{t, n} x5]}]}), written by the Leader / Co-Leader in the registration window (12th 12:00 UTC -> 11th 12:00 UTC).
  2. For every registered clan it asks the Clash of Clans API for the clan's current war and keeps the REGULAR wars
     (2 attacks per member, 23 h preparation, 24 h war - friendly and CWL wars are ignored). Wars are kept in internal.json
     because the API only shows the latest war.
  3. Scores every 5-player squad: stars + destruction of its members' attacks in that war.
     Round k = the k-th regular war whose PREPARATION starts on/after the start (the 11th 12:00 UTC; prep day, then war day next day) and that ends before the next 11th 12:00 UTC.
  4. Builds the whole tournament (league table, playoffs, champion) and writes internal.json.
     Finished tournaments are frozen into internal_records.json ("Internal 5 Records"). Nothing here touches CPL / MSK Trophy points.

Formats (5 players per squad):  10 squads = 7 league rounds -> top 4 -> semi-finals -> final
                                  8 squads = single round-robin (7 rounds) -> top 4 -> semi-finals -> final
                                  6 squads = double round-robin -> top 2 -> final     5 squads = double round-robin (1 bye per round) -> top 2 -> final
                                  4 squads = triple round-robin -> top 2 -> final
Needs COC_API_TOKEN and firebase.projectId in config.js.  Test without the API:  python internal_sync.py --dry
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request

BASE = os.environ.get("COC_API_BASE", "https://cocproxy.royaleapi.dev/v1")
TOKEN = os.environ.get("COC_API_TOKEN", "")
OUT, REC = "internal.json", "internal_records.json"
STATE = "internal/state.json"        # sync only: the clans' war history (the website never reads it)
IDX = "internal/index.json"          # the website reads this first


def put(fn, obj):
    """Write only when the content changed (the "updated" field is ignored), so there is no commit every 5 minutes."""
    new = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    try:
        old = json.load(open(fn, encoding="utf-8"))
        if {k: v for k, v in old.items() if k != "updated"} == {k: v for k, v in obj.items() if k != "updated"}:
            return
    except (OSError, ValueError, AttributeError):
        pass
    os.makedirs(os.path.dirname(fn) or ".", exist_ok=True)
    open(fn, "w", encoding="utf-8").write(new)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
SIZES = (4, 5, 6, 8, 10)
H = 3600 * 1000


# ---------------------------------------------------------------- schedule (pure functions, unit-tested)
def circle(n):
    """single round-robin by the circle method; odd n gets a bye (None). -> list of rounds, each a list of (a, b)"""
    t = list(range(n)) + ([None] if n % 2 else [])
    m = len(t)
    rounds = []
    for _ in range(m - 1):
        rounds.append([(t[i], t[m - 1 - i]) for i in range(m // 2) if t[i] is not None and t[m - 1 - i] is not None])
        t = [t[0]] + [t[-1]] + t[1:-1]
    return rounds


def plan(n):
    """-> {'league': [[(a,b)...] per round], 'top': 4|2, 'name': text}"""
    if n not in SIZES:
        raise ValueError("squads must be 4, 5, 6, 8 or 10")
    base = circle(n)
    if n == 10:
        return {"league": base[:7], "top": 4, "name": "League (7 rounds) -> Top 4 -> Semi-finals -> Final"}
    if n == 8:
        return {"league": base, "top": 4, "name": "Round-robin -> Top 4 -> Semi-finals -> Final"}
    if n in (5, 6):
        return {"league": base + [[(b, a) for a, b in r] for r in base], "top": 2, "name": "Double round-robin -> Top 2 -> Final"}
    return {"league": base + [[(b, a) for a, b in r] for r in base] + base, "top": 2, "name": "Triple round-robin -> Top 2 -> Final"}


def score_match(a, b, sa, sb):
    """a, b = squad numbers, sa / sb = {'s': stars, 'd': destruction sum}. winner = more stars, then more destruction, else draw (None)."""
    if (sa["s"], sa["d"]) == (sb["s"], sb["d"]):
        w = None
    else:
        w = a if (sa["s"], sa["d"]) > (sb["s"], sb["d"]) else b
    return {"a": a, "b": b, "aS": sa["s"], "bS": sb["s"], "aD": round(sa["d"], 1), "bD": round(sb["d"], 1), "w": w}


def table(n, matches):
    t = {i: {"i": i, "p": 0, "w": 0, "d": 0, "l": 0, "s": 0, "ds": 0.0, "pl": 0} for i in range(n)}
    for m in matches:
        for x, y, sx, dx in ((m["a"], m["b"], m["aS"], m["aD"]), (m["b"], m["a"], m["bS"], m["bD"])):
            r = t[x]
            r["pl"] += 1
            r["s"] += sx
            r["ds"] += dx
            if m["w"] is None:
                r["d"] += 1
                r["p"] += 1
            elif m["w"] == x:
                r["w"] += 1
                r["p"] += 2
            else:
                r["l"] += 1
    rows = sorted(t.values(), key=lambda r: (-r["p"], -r["s"], -r["ds"], r["i"]))
    for k, r in enumerate(rows):
        r["pos"] = k + 1
        r["ds"] = round(r["ds"], 1)
    return rows


def build(n, scores, state_end):
    """scores = list of per-war dicts {squad number: {'s','d'}} for the ENDED wars, in order (round 1 first).
    state_end: True when the month window is over. -> dict with rounds, table, playoffs, champion, status"""
    pl = plan(n)
    L = len(pl["league"])
    rounds, league_matches = [], []
    for k, fx in enumerate(pl["league"]):
        if k < len(scores):
            ms_ = [score_match(a, b, scores[k][a], scores[k][b]) for a, b in fx]
            league_matches += ms_
            rounds.append({"n": k + 1, "stage": "League", "done": True, "m": ms_})
        else:
            rounds.append({"n": k + 1, "stage": "League", "done": False, "m": [{"a": a, "b": b} for a, b in fx]})
    rows = table(n, league_matches)
    league_done = len(scores) >= L
    champion = None
    top = [r["i"] for r in rows[:pl["top"]]]
    po = []
    seeds = {i: k for k, i in enumerate(top)}

    def play(k, pairs, stage):
        if k < len(scores):
            ms_ = []
            for a, b in pairs:
                m = score_match(a, b, scores[k][a], scores[k][b])
                if m["w"] is None:
                    m["w"] = a if seeds[a] < seeds[b] else b      # playoff draw: higher league seed goes through
                    m["tb"] = 1
                ms_.append(m)
            return {"n": L + len(po) + 1, "stage": stage, "done": True, "m": ms_}
        return {"n": L + len(po) + 1, "stage": stage, "done": False, "m": [{"a": a, "b": b} for a, b in pairs]}

    if league_done:
        if pl["top"] == 4:
            r = play(L, [(top[0], top[3]), (top[1], top[2])], "Semi-finals")
            po.append(r)
            if r["done"]:
                f = play(L + 1, [(r["m"][0]["w"], r["m"][1]["w"])], "Final")
                po.append(f)
                if f["done"]:
                    champion = f["m"][0]["w"]
        else:
            f = play(L, [(top[0], top[1])], "Final")
            po.append(f)
            if f["done"]:
                champion = f["m"][0]["w"]
    status = "done" if champion is not None else ("closed" if state_end else "live")
    if status == "closed" and champion is None and rows and rows[0]["pl"]:
        champion = rows[0]["i"]          # the month ended before the playoffs could be played: the league leader is the champion
    return {"plan": pl["name"], "leagueRounds": L, "rounds": rounds + po, "table": rows, "champion": champion, "status": status,
            "played": len(scores), "total": L + (2 if pl["top"] == 4 else 1)}


# ---------------------------------------------------------------- time helpers
def window(y, m):
    """(start, end) in epoch ms: the 11th 12:00 UTC of month m  ..  the 11th 12:00 UTC of the next month.
    Registration is open the 12th 12:00 UTC -> the 11th 12:00 UTC; a registration made in that window belongs to the month that starts at its end."""
    s = dt.datetime(y, m, 11, 12, tzinfo=dt.timezone.utc)
    e = dt.datetime(y + (m == 12), 1 if m == 12 else m + 1, 11, 12, tzinfo=dt.timezone.utc)
    return int(s.timestamp() * 1000), int(e.timestamp() * 1000)


def ms(s):
    return int(dt.datetime.strptime(s[:15], "%Y%m%dT%H%M%S").replace(tzinfo=dt.timezone.utc).timestamp() * 1000) if s else 0


def regular(w):
    """a regular clan war: 2 attacks per member, 23 h preparation, 24 h battle (friendly wars cannot be set to this)"""
    p, s, e = ms(w.get("preparationStartTime")), ms(w.get("startTime")), ms(w.get("endTime"))
    return int(w.get("attacksPerMember") or 0) == 2 and abs((s - p) - 23 * H) < 10 * 60 * 1000 and abs((e - s) - 24 * H) < 10 * 60 * 1000


# ---------------------------------------------------------------- io
def api(path):
    try:
        req = urllib.request.Request(BASE + path, headers={"Authorization": "Bearer " + TOKEN})
        return json.load(urllib.request.urlopen(req, timeout=30))
    except Exception as e:
        print("skip", path, str(e)[:80])
        return None


def val(f):
    for k in ("timestampValue", "stringValue", "integerValue", "doubleValue", "booleanValue"):
        if k in f:
            return int(f[k]) if k == "integerValue" else f[k]
    if "arrayValue" in f:
        return [val(x) for x in f["arrayValue"].get("values", [])]
    if "mapValue" in f:
        return {k: val(v) for k, v in f["mapValue"].get("fields", {}).items()}
    return None


def project_id():
    m = re.search(r'projectId:\s*"([^"]+)"', open("config.js", encoding="utf-8").read())
    return m.group(1) if m else None


def needed_months(now):
    """(y, m) of the tournaments this sync still needs: the one that is running, the one that is open for registration (it is shown as
    "waiting"), and a month that has just ended until 3 days after its end (the last war results and the freeze into the records).
    Docs of older months are already frozen in internal_records.json, so they are not read any more."""
    d = dt.datetime.fromtimestamp(now / 1000, dt.timezone.utc)
    out = []
    for k in range(-3, 3):
        y, m = d.year, d.month + k
        while m < 1:
            m, y = m + 12, y - 1
        while m > 12:
            m, y = m - 12, y + 1
        a, b = window(y, m)
        if now < b + 3 * 24 * H and a - 32 * 24 * H <= now:     # registration opens ~30 days before the start
            out.append((y, m))
    return out


def run_query(pid, coll, where, order=None, page=300):
    """Firestore runQuery with paging (startAfter the last doc), so nothing is lost when a month has more than `page` docs.
    order = a field to sort by first (needed for an inequality filter on that field); the doc name is always the tie-breaker. -> list of docs, or raises"""
    url = f"https://firestore.googleapis.com/v1/projects/{pid}/databases/(default)/documents:runQuery"
    by = ([{"field": {"fieldPath": order}, "direction": "ASCENDING"}] if order else []) + [{"field": {"fieldPath": "__name__"}, "direction": "ASCENDING"}]
    head = {"Content-Type": "application/json"}
    import push
    if push.enabled():          # internalWatch / internalSubs are private: read with the service account
        head["Authorization"] = "Bearer " + push._token()
    docs, cursor = [], None
    while True:
        q = {"from": [{"collectionId": coll}], "where": where, "orderBy": by, "limit": page}
        if cursor:
            q["startAt"] = {"values": cursor, "before": False}
        req = urllib.request.Request(url, json.dumps({"structuredQuery": q}).encode(), head)
        got = [x["document"] for x in json.load(urllib.request.urlopen(req, timeout=30)) if "document" in x]
        docs += got
        if len(got) < page:
            return docs
        last = got[-1]
        cursor = ([last["fields"][order]] if order else []) + [{"referenceValue": last["name"]}]


def eq(field, n):
    return {"fieldFilter": {"field": {"fieldPath": field}, "op": "EQUAL", "value": {"integerValue": str(n)}}}


def fill_unfinished(d, now):
    """right after the lock, an unfinished auction is completed: the strongest player left goes free to the smallest (then weakest) team"""
    import push
    if not push.enabled():
        return
    f = d.get("fields", {})
    sq = json.loads(json.dumps(f.get("squads") or {}))
    teams = [s["mapValue"]["fields"] for s in sq.get("arrayValue", {}).get("values", [])]
    if len(teams) not in SIZES or "au" not in teams[0]:
        return
    a = window(int(val(f["y"])), int(val(f["m"])))[0]
    rows = [t["m"]["arrayValue"]["values"] for t in teams]
    if not a <= now < a + 3 * 24 * H or all(len(r) >= 5 for r in rows):
        return
    clan = (load("clans.json", {}).get("clans") or {}).get(str(val(f["ck"])).upper()) or {}
    roster = {str(x["t"]).upper(): x for x in clan.get("members", [])}
    tag = lambda p: str(val(p["mapValue"]["fields"]["t"])).upper()
    th = lambda t: int(roster.get(t, {}).get("th") or 0)
    used = {tag(p) for r in rows for p in r}
    free = sorted((t for t in roster if t not in used), key=lambda t: (th(t), roster[t].get("xp") or 0), reverse=True)
    tid = d["name"].rsplit("/", 1)[-1]
    if len(free) < sum(5 - len(r) for r in rows):
        print("auto-fill: not enough members", tid)
        return
    for t in free:
        short = [r for r in rows if len(r) < 5]
        if not short:
            break
        min(short, key=lambda r: (len(r), sum(th(tag(p)) for p in r))).append({"mapValue": {"fields": {
            "t": {"stringValue": t}, "n": {"stringValue": str(roster[t].get("n", ""))[:30]}, "p": {"integerValue": "0"}}}})
    for coll in ("internalTours", "internalWatch"):     # the site reads the first, this job the second
        url = "https://firestore.googleapis.com/v1/" + d["name"].replace("/internalWatch/", "/%s/" % coll)
        st, _ = push._http("PATCH", url + "?updateMask.fieldPaths=squads&currentDocument.exists=true", {"fields": {"squads": sq}})
        if st != 200:
            print("auto-fill: write failed", tid, coll, st)
            return
    f["squads"] = sq
    print("auto-filled", tid)


def watch(now=None):
    """registrations of the months from needed_months(): one query per month (y == and m ==), so a sync reads about 1-2 months of docs, not every month ever"""
    pid = project_id()
    if not pid:
        return None
    now = now or int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000)
    docs = []
    try:
        for y, m in needed_months(now):
            docs += run_query(pid, "internalWatch", {"compositeFilter": {"op": "AND", "filters": [eq("y", y), eq("m", m)]}})
    except Exception as e:
        print("firestore", str(e)[:100])
        return None
    out = []
    for d in docs:
        try:
            fill_unfinished(d, now)
        except Exception as e:
            print("auto-fill", str(e)[:100])
        f = {k: val(v) for k, v in d.get("fields", {}).items()}
        sq = [{"n": str(s.get("n", "")), "c": str(s.get("c", "")).upper(), "m": [{"t": str(x.get("t", "")).upper(), "n": str(x.get("n", ""))} for x in (s.get("m") or [])]} for s in (f.get("squads") or [])]
        if f.get("clanTag") and len(sq) in SIZES and all(len(s["m"]) == 5 for s in sq) and len({x["t"] for s in sq for x in s["m"]}) == 5 * len(sq):
            out.append({"id": d["name"].rsplit("/", 1)[-1], "tag": str(f["clanTag"]).upper(), "name": str(f.get("clanName", "")),
                        "y": int(f.get("y", 0)), "m": int(f.get("m", 0)), "squads": sq})
    return out


def subs(now=None):
    """substitutes saved after the lock -> list, or None when Firestore cannot be read. Only those saved since the oldest month that is still read."""
    pid = project_id()
    if not pid:
        return None
    now = now or int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000)
    months = needed_months(now)
    since = min([window(y, m)[0] for y, m in months] or [now]) - 35 * 24 * H
    ts = dt.datetime.fromtimestamp(since / 1000, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        docs = run_query(pid, "internalSubs", {"fieldFilter": {"field": {"fieldPath": "at"}, "op": "GREATER_THAN_OR_EQUAL", "value": {"timestampValue": ts}}}, order="at")
    except Exception as e:
        print("firestore subs", str(e)[:100])
        return None
    out = [{k: val(v) for k, v in d.get("fields", {}).items()} for d in docs]
    for s in out:
        s["at"] = int(dt.datetime.fromisoformat(s["at"][:19] + "+00:00").timestamp() * 1000)
    return sorted(out, key=lambda s: s["at"])


def lineups(squads, changes, wars):
    """-> (teams for each war, teams now). A change counts from the first war whose preparation starts after it;
    only one change per team between two wars."""
    steps, used, cur = [], set(), squads
    for s in changes:
        i = s.get("team")
        gap = sum(1 for w in wars if w.get("prep", w["start"] - 23 * H) <= s["at"])
        if not isinstance(i, int) or not 0 <= i < len(cur) or (i, gap) in used:
            continue
        out, new = str(s.get("out", "")).upper(), str(s.get("in", "")).upper()
        if not new or any(x["t"] == new for q in cur for x in q["m"]) or not any(x["t"] == out for x in cur[i]["m"]):
            continue
        q = dict(cur[i])
        q["m"] = [{"t": new, "n": str(s.get("inName", ""))} if x["t"] == out else x for x in q["m"]]
        if q.get("c") == out:
            q["c"] = new if s.get("cap") else ""
        cur = cur[:i] + [q] + cur[i + 1:]
        used.add((i, gap))
        steps.append((s["at"], cur))
    per = []
    for w in wars:
        prep = w.get("prep", w["start"] - 23 * H)
        per.append(([squads] + [t for at, t in steps if at <= prep])[-1])
    return per, cur


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def player_stats(teams, wars):
    """one row per player of each team; teams[i] = the teams that played wars[i]. Wars in the lineup (w), attacks used (a), stars (s), destruction sum (d), 3-star attacks (t3)"""
    rows = {}
    for squads, w in zip(teams, wars):
        for i, sq in enumerate(squads):
            for x in sq["m"]:
                r = rows.setdefault((i, x["t"]), {"sq": i, "t": x["t"], "n": x["n"], "w": 0, "a": 0, "s": 0, "d": 0.0, "t3": 0})
                q = w["p"].get(x["t"])
                if q is not None:
                    r["w"] += 1
                    r["a"] += q.get("n", 0)
                    r["s"] += q.get("s", 0)
                    r["d"] = round(r["d"] + q.get("d", 0), 1)
                    r["t3"] += q.get("t3", 0)
    return list(rows.values())


def squad_scores(w, squads):
    return {i: {"s": sum((w["p"].get(x["t"]) or {"s": 0})["s"] for x in sq["m"]), "d": sum((w["p"].get(x["t"]) or {"d": 0})["d"] for x in sq["m"])} for i, sq in enumerate(squads)}


def main():
    dry = "--dry" in sys.argv
    ws, sb = watch(), subs()
    if ws is None or sb is None:
        return                      # Firestore not reachable: keep the files as they are
    old, rec = load(OUT, {}), load(REC, {"items": {}})
    now = int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000)
    clans = (load(STATE, None) or old).get("clans", {})     # first run: no state.json yet, so take it from internal.json
    todo = [w for w in ws if w["id"] not in rec["items"]]
    for w in todo:
        a, b = window(w["y"], w["m"])
        if now < a or now >= b + 3 * 24 * H:
            continue
        c = clans.setdefault(w["tag"], {"wars": {}})
        cw = None if dry else api(f"/clans/{urllib.parse.quote(w['tag'])}/currentwar")
        if cw and cw.get("state") in ("inWar", "warEnded") and regular(cw):
            p = {}
            for x in cw["clan"].get("members", []):
                at = x.get("attacks") or []
                p[x["tag"].upper()] = {"s": sum(int(q["stars"]) for q in at), "d": sum(float(q["destructionPercentage"]) for q in at), "n": len(at),
                                       "t3": sum(1 for q in at if int(q["stars"]) == 3)}
            c["wars"][str(ms(cw["startTime"]))] = {"prep": ms(cw["preparationStartTime"]), "start": ms(cw["startTime"]), "end": ms(cw["endTime"]), "state": cw["state"], "p": p}
        c["wars"] = dict(sorted(c["wars"].items())[-40:])
    tours = {}
    for w in ws:
        a, b = window(w["y"], w["m"])
        n = len(w["squads"])
        if w["id"] in rec["items"]:
            continue
        wars = sorted([x for x in clans.get(w["tag"], {}).get("wars", {}).values() if x.get("prep", x["start"] - 23 * H) >= a and x["end"] <= b], key=lambda x: x["start"])
        ended = [x for x in wars if x["state"] == "warEnded" or x["end"] < now]
        live = next((x for x in wars if x not in ended), None)
        order = ended + ([live] if live else [])
        per, teams = lineups(w["squads"], [s for s in sb if s.get("tid") == w["id"]], order)
        t = build(n, [squad_scores(x, per[k]) for k, x in enumerate(ended)], now >= b)
        if now < a:
            t["status"] = "waiting"
        t.update({"id": w["id"], "clan": w["tag"], "clanName": w["name"], "y": w["y"], "m": w["m"], "start": a, "end": b, "squads": teams,
                  "wars": [{"start": x["start"], "end": x["end"], "p": x["p"]} for x in ended], "players": player_stats(per[:len(ended)], ended)})
        if live:
            t["live"] = {"start": live["start"], "end": live["end"], "scores": squad_scores(live, per[-1])}
        tours[w["id"]] = t
        if t["status"] in ("done", "closed"):
            rec["items"][w["id"]] = {k: v for k, v in t.items() if k != "live"}
    rec["updated"] = out_time()
    keep = {w["tag"] for w in ws if w["id"] in tours}
    out = {"updated": rec["updated"], "clans": {k: v for k, v in clans.items() if k in keep}, "tours": tours}
    for p, d in ((OUT, out), (REC, rec)):
        new = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
        prev = json.dumps({k: v for k, v in load(p, {}).items() if k != "updated"}, ensure_ascii=False, separators=(",", ":"))
        if json.dumps({k: v for k, v in d.items() if k != "updated"}, ensure_ascii=False, separators=(",", ":")) != prev:
            open(p, "w", encoding="utf-8").write(new)
    if not dry:
        split_files(out, tours, rec)
    print("tournaments", len(tours), "records", len(rec["items"]))


def split_files(out, tours, rec):
    """Per-tournament files for the website: internal/index.json, internal/t/<id>.json, internal/records/<y>-<mm>.json, internal/state.json."""
    put(STATE, {"clans": out["clans"]})
    row = lambda t, f: {"id": t["id"], "clan": t["clan"], "clanName": t["clanName"], "y": t["y"], "m": t["m"], "status": t["status"], "f": f}
    index, by_month = [], {}
    for tid, t in tours.items():
        if tid in rec["items"]:
            continue                                   # finished: lives in the records file
        f = "internal/t/%s.json" % tid
        put(f, t)
        index.append(row(t, f))
    for tid, t in rec["items"].items():
        ym = "%d-%02d" % (t["y"], t["m"])
        by_month.setdefault(ym, {})[tid] = t
        index.append(row(t, "internal/records/%s.json" % ym))
    for ym, items in by_month.items():
        put("internal/records/%s.json" % ym, {"items": items})
    put(IDX, {"updated": rec["updated"], "tours": index})


def out_time():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


if __name__ == "__main__":
    main()
