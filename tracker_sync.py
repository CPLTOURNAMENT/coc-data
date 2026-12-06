#!/usr/bin/env python3
"""Tracker job (run by .github/workflows/tracker.yml every 30 minutes).

Reads every clan in clans.json (the clans registered on the site) plus any tag in tracker_clans.txt from the Clash of Clans API and writes:
  activity.json  donation ratio + inactivity signals (daily history, monthly archive)          -> activity.js page   #activity
  raid.json      Clan Capital Raid Weekend seasons per member (last 12)                           -> raids page          #raids
  cwl.json       Clan War League: every round, every attack (stars, %, defender Town Hall)        -> bonus page          #cwlbonus
  profiles.json  one profile per member: TH, heroes, war stars, attack history, auto-unlocked badges -> profile page    #profile

Needs COC_API_TOKEN (same secret as the other jobs). Standard library only.
  python tracker_sync.py          normal run (heavy per-player reads about every 6 hours)
  python tracker_sync.py --deep   force the per-player reads now
"""
import datetime as dt, json, os, sys, urllib.parse, urllib.request

BASE = os.environ.get("COC_API_BASE", "https://cocproxy.royaleapi.dev/v1")
TOKEN = os.environ.get("COC_API_TOKEN", "")
NOW = dt.datetime.now(dt.timezone.utc)
TS = int(NOW.timestamp())
TODAY = NOW.strftime("%Y-%m-%d")
YM = NOW.strftime("%Y-%m")
KEEP_ATK = 40          # attack records kept per player
KEEP_RAID = 12         # raid weekends kept per clan
KEEP_HIST = 35         # daily activity snapshots kept per member
DEEP_EVERY = 5.5 * 3600
CG_TARGET = 4000       # Clan Games points for the Speed Runner badge


def norm(t):
    return "#" + str(t or "").strip().upper().lstrip("#").replace("O", "0")


def api(path):
    try:
        req = urllib.request.Request(BASE + path, headers={"Authorization": "Bearer " + TOKEN})
        return json.load(urllib.request.urlopen(req, timeout=30))
    except Exception as e:
        print("skip", path, str(e)[:80])
        return None


def enc(tag):
    return urllib.parse.quote(norm(tag))


def jload(f, default):
    u = os.environ.get("CLANS_URL", "").strip()          # split setup: the registered clans live on the site, not in this repo
    if f == "clans.json" and u:
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u + ("?t=%d" % int(NOW.timestamp())), headers={"User-Agent": "tcpl-bot"}), timeout=30))
        except Exception as e:
            print("  CLANS_URL not readable, using the local copy:", str(e)[:80])
    try:
        with open(f, encoding="utf-8") as h:
            return json.load(h)
    except Exception:
        return default


def jsave(f, obj):
    old = jload(f, None)
    strip = lambda o: {k: v for k, v in (o or {}).items() if k != "updated"}
    if old is not None and strip(old) == strip(obj):
        return
    obj["updated"] = NOW.strftime("%Y-%m-%dT%H:%M+00:00")
    with open(f, "w", encoding="utf-8") as h:
        json.dump(obj, h, ensure_ascii=False, separators=(",", ":"))


def pts(s):  # 20261205T120000.000Z -> epoch seconds
    try:
        return int(dt.datetime.strptime(s[:15], "%Y%m%dT%H%M%S").replace(tzinfo=dt.timezone.utc).timestamp())
    except Exception:
        return 0


def day(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d")


def tracked():
    out = {}
    for k, v in (jload("clans.json", {}).get("clans") or {}).items():
        out[norm(k)] = v.get("name", "")
    try:
        for line in open("tracker_clans.txt", encoding="utf-8"):
            line = line.split("//")[0].strip()
            if line:
                out.setdefault(norm(line.split()[-1]), "")
    except Exception:
        pass
    return out


def player(P, tag, name=None):
    p = P["players"].setdefault(norm(tag), {"atk": [], "aw2": {}})
    if name:
        p["n"] = name
    return p


def upsert_atk(p, rec):
    L = [r for r in p["atk"] if r["k"] != rec["k"]]
    L.append(rec)
    L.sort(key=lambda r: r.get("end", 0))
    p["atk"] = L[-KEEP_ATK:]


# ------------------------------------------------------------------ regular wars
def do_regular_war(P, ctag, w):
    if not w or w.get("state") not in ("inWar", "warEnded"):
        return
    c, o = (w["clan"], w["opponent"]) if norm(w["clan"]["tag"]) == ctag else (w["opponent"], w["clan"])
    key = f"{ctag}:{w.get('startTime', '')}"
    ths = {m["tag"]: m.get("townhallLevel") for m in o.get("members", [])}
    per, ended = w.get("attacksPerMember", 2), w["state"] == "warEnded"
    for m in c.get("members", []):
        atks = [{"s": a.get("stars", 0), "d": a.get("destructionPercentage", 0), "dth": ths.get(a.get("defenderTag"))} for a in m.get("attacks", [])]
        p = player(P, m["tag"], m.get("name"))
        p["th"] = m.get("townhallLevel", p.get("th"))
        upsert_atk(p, {"k": key, "kind": "war", "end": pts(w.get("endTime", "")), "th": m.get("townhallLevel"), "a": atks,
                       "miss": max(0, per - len(atks)) if ended else 0, "done": ended, "per": per})


# ------------------------------------------------------------------ clan war league
def do_cwl(P, C, ctag):
    grp = api(f"/clans/{enc(ctag)}/currentwar/leaguegroup")
    if not grp or grp.get("state") in (None, "notInWar"):
        return
    store = C["clans"].setdefault(ctag, {"wars": {}})
    store.update({"season": grp.get("season"), "state": grp.get("state"), "rounds": len(grp.get("rounds", []))})
    wars = store.setdefault("wars", {})
    for r, rd in enumerate(grp.get("rounds", []), 1):
        for wt in rd.get("warTags", []):
            if wt == "#0" or (wt in wars and wars[wt].get("ended")):
                continue
            w = api(f"/clanwarleagues/wars/{urllib.parse.quote(wt)}")
            if not w or ctag not in (norm(w["clan"]["tag"]), norm(w["opponent"]["tag"])):
                continue
            c, o = (w["clan"], w["opponent"]) if norm(w["clan"]["tag"]) == ctag else (w["opponent"], w["clan"])
            ths = {m["tag"]: m.get("townhallLevel") for m in o.get("members", [])}
            ended = w.get("state") == "warEnded"
            mem = {}
            for m in c.get("members", []):
                a = [{"s": x.get("stars", 0), "d": x.get("destructionPercentage", 0), "dth": ths.get(x.get("defenderTag"))} for x in m.get("attacks", [])]
                mem[m["tag"]] = {"n": m.get("name"), "th": m.get("townhallLevel"), "a": a}
            wars[wt] = {"r": r, "ended": ended, "end": pts(w.get("endTime", "")), "state": w.get("state"), "members": mem,
                        "stars": c.get("stars"), "opp": (o.get("name") or "")}
            for t, m in mem.items():
                p = player(P, t, m["n"])
                upsert_atk(p, {"k": f"cwl:{wt}", "kind": "cwl", "end": wars[wt]["end"], "th": m["th"], "a": m["a"],
                               "miss": (1 if not m["a"] else 0) if ended else 0, "done": ended, "per": 1})
    # compile per member
    members = {}
    for wt, w in wars.items():
        for t, m in w["members"].items():
            x = members.setdefault(t, {"n": m["n"], "th": m["th"], "rounds": [], "miss": 0})
            x["th"] = m["th"]
            x["rounds"].append({"r": w["r"], "a": m["a"], "ended": w["ended"]})
            if w["ended"] and not m["a"]:
                x["miss"] += 1
    for x in members.values():
        x["rounds"].sort(key=lambda r: r["r"])
    store["members"] = members


# ------------------------------------------------------------------ capital raids
def do_raids(R, ctag, name):
    d = api(f"/clans/{enc(ctag)}/capitalraidseasons?limit=5")
    store = R["clans"].setdefault(ctag, {"name": name, "seasons": []})
    store["name"] = name or store.get("name", "")
    if d:
        by = {s["start"]: s for s in store["seasons"]}
        for it in d.get("items", []):
            st = pts(it.get("startTime", ""))
            by[st] = {"start": st, "end": pts(it.get("endTime", "")), "state": it.get("state", ""),
                      "loot": it.get("capitalTotalLoot", 0), "raids": it.get("raidsCompleted", 0), "attacks": it.get("totalAttacks", 0),
                      "districts": it.get("enemyDistrictsDestroyed", 0), "medals": it.get("offensiveReward", 0), "def": it.get("defensiveReward", 0),
                      "members": [{"t": m["tag"], "n": m.get("name"), "at": m.get("attacks", 0), "lim": (m.get("attackLimit", 5) + m.get("bonusAttackLimit", 0)),
                                   "loot": m.get("capitalResourcesLooted", 0)} for m in it.get("members", [])]}
        store["seasons"] = sorted(by.values(), key=lambda s: s["start"])[-KEEP_RAID:]


# ------------------------------------------------------------------ deep player reads
def deep_read(P, tags):
    for t in tags:
        d = api(f"/players/{enc(t)}")
        if not d:
            continue
        p = player(P, t, d.get("name"))
        ach = {a["name"]: a.get("value", 0) for a in d.get("achievements", [])}
        p.update({"th": d.get("townHallLevel"), "xp": d.get("expLevel"), "lg": (d.get("league") or {}).get("name", ""), "tr": d.get("trophies", 0),
                  "best": d.get("bestTrophies", 0), "bb": d.get("builderBaseTrophies", 0), "ws": d.get("warStars", 0), "aw": d.get("attackWins", 0),
                  "dn": d.get("donations", 0), "dr": d.get("donationsReceived", 0), "role": d.get("role", ""),
                  "clan": (d.get("clan") or {}).get("name", ""), "ct": norm((d.get("clan") or {}).get("tag", "")) if d.get("clan") else "",
                  "cap": d.get("clanCapitalContributions", ach.get("Most Valuable Clanmate", 0)),
                  "heroes": [{"n": h["name"], "l": h.get("level", 0), "m": h.get("maxLevel", 0)} for h in d.get("heroes", []) if h.get("village", "home") == "home"],
                  "seen": TS})
        cg = ach.get("Games Champion", 0)
        m = p.get("cgm") or {}
        if m.get("m") != YM:   # new month: baseline = last value seen last month (else the first value we see)
            m = {"m": YM, "b": m.get("v", cg), "v": cg, "at": None}
        m["v"] = cg
        if m["at"] is None and cg - m["b"] >= CG_TARGET:
            m["at"] = TS
        p["cgm"] = m


# ------------------------------------------------------------------ activity (donation ratio + inactivity)
def last_monday(d):
    nxt = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    last = nxt - dt.timedelta(days=1)
    while last.weekday() != 0:
        last -= dt.timedelta(days=1)
    return last.date() == d.date()


def do_activity(A, P, R, ctag, info):
    st = A["clans"].setdefault(ctag, {"name": info.get("name", ""), "first": TS, "members": {}})
    st["name"] = info.get("name", st["name"])
    old = st["members"]
    cur = {}
    lst = info.get("memberList", [])
    reset = sum(1 for m in lst if ctag and norm(m["tag"]) in old and m.get("donations", 0) < old[norm(m["tag"])].get("don", 0)) >= max(3, len(lst) // 3)
    if reset:   # new season: donation counters start from zero again, keep last season in the archive
        A.setdefault("archive", {})[day(TS - 86400)[:7]] = A["archive"].get(day(TS - 86400)[:7]) or {ctag: snapshot(old)}
    for m in lst:
        t = norm(m["tag"])
        o = old.get(t)
        deepp = P["players"].get(t, {})
        x = {"n": m.get("name"), "r": m.get("role"), "th": m.get("townHallLevel"), "don": m.get("donations", 0), "rec": m.get("donationsReceived", 0),
             "tr": m.get("trophies", 0), "bb": m.get("builderBaseTrophies", m.get("versusTrophies", 0)), "ws": deepp.get("ws", (o or {}).get("ws", 0)),
             "aw": deepp.get("aw", (o or {}).get("aw", 0))}
        if o is None:
            x.update({"first": TS, "last": TS, "sig": "joined", "hist": []})
        else:
            sig = []
            if not reset:
                if x["don"] > o.get("don", 0): sig.append("donations")
                if x["rec"] > o.get("rec", 0): sig.append("received")
                if x["tr"] != o.get("tr", 0) or x["bb"] != o.get("bb", 0): sig.append("trophies")
            if x["ws"] > o.get("ws", 0): sig.append("war stars")
            if x["aw"] > o.get("aw", 0): sig.append("attack wins")
            x.update({"first": o.get("first", TS), "last": TS if sig else o.get("last", TS), "sig": sig[0] if sig else o.get("sig", ""), "hist": o.get("hist", [])})
        h = [e for e in x["hist"] if e["d"] != TODAY]
        h.append({"d": TODAY, "don": x["don"], "rec": x["rec"], "tr": x["tr"], "bb": x["bb"], "ws": x["ws"], "aw": x["aw"]})
        x["hist"] = h[-KEEP_HIST:]
        cur[t] = x
    # signal 5: attacked in the Clan Capital raid weekend
    for s in (R["clans"].get(ctag, {}).get("seasons") or [])[-2:]:
        for m in s["members"]:
            if m["at"] > 0 and m["t"] in cur:
                stamp = min(TS, s["end"] or TS)
                if stamp > cur[m["t"]]["last"]:
                    cur[m["t"]].update({"last": stamp, "sig": "capital raid"})
    st["members"] = cur
    if last_monday(NOW) and YM + "-lm" not in A.setdefault("archive", {}):
        A["archive"][YM + "-lm"] = {ctag: snapshot(cur)}
    for k in sorted(A.get("archive", {}))[:-14]:
        A["archive"].pop(k, None)


def snapshot(members):
    return {t: {"n": m.get("n"), "don": m.get("don", 0), "rec": m.get("rec", 0)} for t, m in members.items()}


# ------------------------------------------------------------------ badges
def three_star(p):
    rec = [r for r in p["atk"] if r.get("done") and r["a"]]
    n = 0
    for r in reversed(rec):
        if r["miss"] == 0 and all(a["s"] == 3 for a in r["a"]):
            n += 1
        else:
            break
    return n


def award(p, aid, badge, date, note):
    p["aw2"].setdefault(aid, {"b": badge, "d": date, "t": note})


def compute_badges(P, R, tracked_tags):
    for t, p in P["players"].items():
        p["aw2"] = {k: v for k, v in p["aw2"].items() if not k.startswith(("live:",))}
        p["streak3"] = three_star(p)
        mon = [r for r in p["atk"] if day(r.get("end", 0))[:7] == YM and r.get("done")]
        p["warmachine"] = bool(mon) and all(r["miss"] == 0 for r in mon)
        p["monthwars"] = len(mon)
    # capital raid badges
    for ctag, c in R["clans"].items():
        seasons = [s for s in c["seasons"] if s["state"] == "ended"]
        streak = {}
        for s in seasons:
            d = day(s["end"] or s["start"])
            ranked = sorted(s["members"], key=lambda m: (-m["loot"], -(m["loot"] / m["at"] if m["at"] else 0)))
            if ranked and ranked[0]["loot"] > 0:
                award(player(P, ranked[0]["t"], ranked[0]["n"]), f"raid:{s['start']}", "raid_mvp", d, f"{ranked[0]['loot']:,} Capital Gold")
            for m in s["members"]:
                p = player(P, m["t"], m["n"])
                full = m["at"] >= max(m["lim"], 5)
                if full and m["loot"] / m["at"] >= 4500:
                    award(p, f"shot:{s['start']}", "one_shot", d, f"{m['loot'] // m['at']:,} avg per attack")
                streak[m["t"]] = streak.get(m["t"], 0) + 1 if full else 0
                if streak[m["t"]] and streak[m["t"]] % 4 == 0 and p.get("cap", 1) > 0:
                    award(p, f"capb:{s['start']}", "capital_builder", d, "4 weekends, every attack used")
    # Speed Runner: first three members of a clan to reach 4,000 Clan Games points this month
    for ctag in tracked_tags:
        done = sorted([(p["cgm"]["at"], t) for t, p in P["players"].items() if p.get("ct") == ctag and (p.get("cgm") or {}).get("m") == YM and p["cgm"].get("at")])
        for i, (at, t) in enumerate(done[:3]):
            award(P["players"][t], f"speed:{YM}", "speed_runner", day(at), f"#{i + 1} to reach {CG_TARGET:,} points")


def main():
    clans = tracked()
    if not TOKEN:
        print("COC_API_TOKEN is not set")
        return
    A, P, R, C = jload("activity.json", {"clans": {}}), jload("profiles.json", {"players": {}}), jload("raid.json", {"clans": {}}), jload("cwl.json", {"clans": {}})
    A.setdefault("clans", {}), P.setdefault("players", {}), R.setdefault("clans", {}), C.setdefault("clans", {})
    infos = {}
    for ctag, nm in clans.items():
        info = api(f"/clans/{enc(ctag)}")
        if info:
            infos[ctag] = info
            do_raids(R, ctag, info.get("name", nm))
            do_regular_war(P, ctag, api(f"/clans/{enc(ctag)}/currentwar"))
            do_cwl(P, C, ctag)
    cg_window = 22 <= NOW.day <= 28
    if "--deep" in sys.argv or TS - P.get("deepAt", 0) >= (25 * 60 if cg_window else DEEP_EVERY):
        tags = [norm(m["tag"]) for i in infos.values() for m in i.get("memberList", [])]
        deep_read(P, tags[:150])
        P["deepAt"] = TS
    for ctag, info in infos.items():
        for m in info.get("memberList", []):
            p = player(P, m["tag"], m.get("name"))
            p.update({"ct": ctag, "role": m.get("role", p.get("role", "")), "clan": info.get("name", ""), "th": m.get("townHallLevel", p.get("th"))})
        do_activity(A, P, R, ctag, info)
    compute_badges(P, R, list(infos))
    jsave("activity.json", A)
    jsave("raid.json", R)
    jsave("cwl.json", C)
    jsave("profiles.json", P)
    print(f"Done: {len(infos)} clans, {len(P['players'])} players")


if __name__ == "__main__":
    main()
