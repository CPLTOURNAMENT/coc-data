#!/usr/bin/env python3
"""Clan Games Speed-Run Leaderboard -> clangames.json (page #speedrun). Needs COC_API_TOKEN.
Clan Games run 22nd 08:00 UTC to 28th 08:00 UTC. Before the start the "Games Champion" achievement of every member is
stored as the baseline; while the games run, earned = now - baseline (max MAXP). The time a player first reaches MAXP is
stored, and speed_rank is the order of those times inside the clan. A Discord "final rush" alert goes out in the last 12 hours
when the clan is still under CLAN_GOAL.   python clangames_sync.py"""
import datetime as dt
import hooks
import tracker_sync as T

MAXP, CLAN_GOAL, START_DAY, END_DAY, START_H = 4000, 50000, 22, 28, 8
NOW = dt.datetime.now(dt.timezone.utc)
iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
START = NOW.replace(day=START_DAY, hour=START_H, minute=0, second=0, microsecond=0)
END = NOW.replace(day=END_DAY, hour=START_H, minute=0, second=0, microsecond=0)
PHASE = "before" if NOW < START else "live" if NOW <= END + dt.timedelta(hours=6) else "idle"


def champion(p):
    return next((a.get("value", 0) for a in p.get("achievements", []) if a.get("name") == "Games Champion"), 0)


def main():
    season = NOW.strftime("%Y-%m")
    D = T.jload("clangames.json", {"season": season, "clans": {}, "history": {}})
    if D.get("season") != season:   # a new month: keep a short summary of the old one, then start fresh
        D["history"][D["season"]] = {c: {"total": v.get("total", 0), "done": [p.get("n") for p in v["players"].values() if p.get("e", 0) >= MAXP]}
                                     for c, v in D["clans"].items()}
        D["history"] = dict(sorted(D["history"].items())[-6:])
        D.update(season=season, clans={})
    D.update(start=iso(START), end=iso(END), maxp=MAXP, goal=CLAN_GOAL, phase=PHASE)
    if PHASE == "idle":
        T.jsave("clangames.json", D); print("Clan Games are not running."); return
    for ctag, name in T.tracked().items():
        info = T.api("/clans/" + T.enc(ctag))
        if not info:
            continue
        C = D["clans"].setdefault(ctag, {"players": {}})
        C["name"] = info.get("name") or name
        for m in info.get("memberList", []):
            p = T.api("/players/" + T.enc(m["tag"]))
            if not p:
                continue
            cg = champion(p)
            r = C["players"].setdefault(T.norm(m["tag"]), {"n": m["name"], "s": cg, "c": cg, "e": 0, "done": None, "late": PHASE == "live"})
            r["n"], r["c"] = m["name"], cg
            if PHASE == "before":
                r["s"], r["late"] = cg, False
            r["e"] = max(0, min(MAXP, cg - r["s"]))
            if r["e"] >= MAXP and not r["done"]:
                r["done"] = iso(NOW)
        order = sorted((p for p in C["players"].values() if p["done"]), key=lambda p: p["done"])
        for p in C["players"].values():
            p["rank"] = None
        for i, p in enumerate(order, 1):
            p["rank"] = i
        C["total"] = sum(p["e"] for p in C["players"].values())
        if PHASE == "live" and END - dt.timedelta(hours=12) <= NOW < END and C["total"] < CLAN_GOAL and not C.get("rush"):
            lazy = sorted((p for p in C["players"].values() if p["e"] < MAXP), key=lambda p: p["e"])
            txt = "\n".join(f"{p['n']}: {p['e']}/{MAXP}" for p in lazy[:25])
            if hooks.discord("", "@here", f"Final rush: {C['name']}", f"Under 12 hours left. {C['total']:,} / {CLAN_GOAL:,} points.\n{txt}", 0xE67E22):
                C["rush"] = True
        print(C["name"], C["total"], "points")
    T.jsave("clangames.json", D)


if __name__ == "__main__":
    main()
