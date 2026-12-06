#!/usr/bin/env python3
"""War Plan & Scouting Board (Module #11) and War Log & Streak Analytics (Module #12) -> warplan.json, warlog.json.
Run by .github/workflows/warintel.yml every 15 minutes. Needs COC_API_TOKEN (same secret as the other jobs).
warplan.json  the war each clan is in right now (preparation or battle day, regular war or CWL): our players, the enemy bases (map position,
              Town Hall, best stars our clan took) -> page #warplan. Target claims and leader notes live in Firestore (warClaims, warPlan).
warlog.json   per clan: GET /clans/{tag}/warlog (last 50 finished regular wars), warWinStreak, warWins, plus a Town Hall lineup snapshot of every war
              seen live (the war log itself has no lineups) -> page #warlog. The war log is read about every 5.5 hours.
  python warlog_sync.py"""
import re, time
import tracker_sync as T
import warhub_sync as W

LOG_EVERY, KEEP_LINEUPS = 5.5 * 3600, 60


def live_war(ct):
    w = W.war(T.api("/clans/" + T.enc(ct) + "/currentwar"), False)
    if not w or w["state"] not in ("preparation", "inWar"):
        w = W.cwl_war(ct)
    return w if w and w["state"] in ("preparation", "inWar") else None


def plan_entry(ct, w):
    best = {}
    for m in w["a"]["members"]:
        for a in m["atk"]:
            best[a["t"]] = max(best.get(a["t"], 0), a["s"])
    return {
        "key": ct.lstrip("#") + "_" + re.sub(r"[^0-9A-Z]", "", w["end"] or ""), "ct": ct, "clan": w["a"]["name"], "cwl": w["cwl"], "state": w["state"],
        "size": w["size"], "apm": w["apm"] or 2, "start": T.pts(w["start"] or ""), "end": T.pts(w["end"] or ""),
        "ours": [{"t": m["tag"], "n": m["name"], "th": m["th"], "pos": m["pos"], "atk": [{"t": a["t"], "s": a["s"]} for a in m["atk"]]} for m in w["a"]["members"]],
        "enemy": {"tag": w["b"]["tag"], "name": w["b"]["name"], "bases": sorted(
            [{"pos": m["pos"], "t": m["tag"], "n": m["name"], "th": m["th"], "s": best.get(m["tag"], 0)} for m in w["b"]["members"]], key=lambda b: b["pos"] or 99)},
    }


def lineup(w):
    th = {}
    for m in w["a"]["members"]:
        th[str(m["th"])] = th.get(str(m["th"]), 0) + 1
    return th


def read_log(ct):
    info = T.api("/clans/" + T.enc(ct)) or {}
    if not info:
        return None
    out = {"name": info.get("name", ""), "streak": info.get("warWinStreak", 0), "wins": info.get("warWins", 0),
           "private": not info.get("isWarLogPublic", False), "items": []}
    if out["private"]:
        return out
    for i in (T.api("/clans/" + T.enc(ct) + "/warlog?limit=50") or {}).get("items", []):
        if i.get("result") not in ("win", "lose", "tie"):
            continue   # CWL rounds and unfinished entries have no result
        c, o = i.get("clan") or {}, i.get("opponent") or {}
        out["items"].append({"e": T.pts(i.get("endTime", "")), "r": i["result"], "size": i.get("teamSize", 0), "cs": c.get("stars", 0), "os": o.get("stars", 0),
                             "cd": round(c.get("destructionPercentage", 0), 2), "od": round(o.get("destructionPercentage", 0), 2), "opp": o.get("name", ""), "ot": o.get("tag", "")})
    return out


def main():
    old = T.jload("warlog.json", {"clans": {}})
    full = time.time() - old.get("logged", 0) > LOG_EVERY
    clans, plan = old.get("clans", {}), {"wars": []}
    for ct, nm in T.tracked().items():
        c = clans.setdefault(ct, {"name": nm, "lineups": {}, "items": []})
        w = live_war(ct)
        if w:
            plan["wars"].append(plan_entry(ct, w))
            if not w["cwl"]:
                c["lineups"][str(T.pts(w["end"] or ""))] = lineup(w)
                c["lineups"] = dict(sorted(c["lineups"].items())[-KEEP_LINEUPS:])
        if full:
            r = read_log(ct)
            if r:
                c.update(r)
    T.jsave("warplan.json", plan)
    T.jsave("warlog.json", {"clans": clans, "logged": int(time.time()) if full else old.get("logged", 0)})


if __name__ == "__main__":
    main()
