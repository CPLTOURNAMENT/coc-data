#!/usr/bin/env python3
"""Monthly Hall of Fame & Season Awards -> hall_of_fame.json (page #halloffame). Reads the files tracker_sync.py writes (profiles.json, raid.json)
and. Each run recalculates the live standings for this month. On the first run
of a new month the last live standings of the old month are locked into "awards" for good.
Awards: Player of the Month (war stars + raid gold + Clan Games), Most Valuable Auction Pick (best points per token), Star King (most 3-star attacks),
Star Queen (best 3-star rate, at least 6 attacks), Best Clan of the Season (attack use + stars + Clan Games).   python hof_sync.py"""
import tracker_sync as T

MIN_Q, CLAN_MIN, CG_GOAL = 6, 5, 50000


def cname(ctag, P):
    c = (T.jload("clans.json", {}).get("clans") or {}).get(ctag.lstrip("#"), {})
    return c.get("name") or next((p.get("clan") for p in P.values() if p.get("ct") == ctag and p.get("clan")), "") or ctag


def stats(month):
    P = T.jload("profiles.json", {}).get("players", {})
    loot = {}
    for c in T.jload("raid.json", {}).get("clans", {}).values():
        for s in c.get("seasons", []):
            if T.day(s.get("end") or s.get("start") or 0)[:7] == month:
                for m in s.get("members", []):
                    loot[T.norm(m["t"])] = loot.get(T.norm(m["t"]), 0) + m.get("loot", 0)
    S = {}
    for t, p in P.items():
        rec = [r for r in p.get("atk", []) if r.get("done") and T.day(r.get("end", 0))[:7] == month]
        a = [x for r in rec for x in r.get("a", [])]
        m = p.get("cgm") or {}
        cg = max(0, min(T.CG_TARGET, m.get("v", 0) - m.get("b", 0))) if m.get("m") == month else 0
        st, three, miss = sum(x["s"] for x in a), sum(1 for x in a if x["s"] == 3), sum(r.get("miss", 0) for r in rec)
        S[t] = {"n": p.get("n", t), "ct": p.get("ct", ""), "atk": len(a), "stars": st, "three": three, "miss": miss, "cg": cg, "loot": loot.get(t, 0),
                "pts": round(max(0, st * 10 + three * 5 - miss * 15 + loot.get(t, 0) / 1000 + cg / 100), 1)}
    return P, S


def compute(month):
    P, S = stats(month)
    out = []

    def add(cat, tag, summary, name=None, ctag=None):
        s = S.get(tag, {}); ct = ctag if ctag is not None else s.get("ct", "")
        out.append({"id": f"{month}:{cat}", "season": month, "cat": cat, "tag": tag, "name": name or s.get("n", tag), "ctag": ct, "clan": cname(ct, P) if ct else "", "sum": summary})
    active = [(t, s) for t, s in S.items() if s["pts"] > 0]
    if active:
        t, s = max(active, key=lambda x: x[1]["pts"])
        add("potm", t, f"{s['pts']} pts: {s['stars']} stars, {s['loot']:,} Raid Gold, {s['cg']:,} Clan Games")
    kings = sorted(((t, s) for t, s in S.items() if s["three"] > 0), key=lambda x: (-x[1]["three"], -x[1]["stars"]))
    if kings:
        add("king", kings[0][0], f"{kings[0][1]['three']} three-star attacks")
    rate = sorted(((t, s) for t, s in S.items() if s["atk"] >= MIN_Q and s["three"] and (not kings or t != kings[0][0])), key=lambda x: -x[1]["three"] / x[1]["atk"])
    if rate:
        t, s = rate[0]; add("queen", t, f"{round(100 * s['three'] / s['atk'])}% three-stars ({s['three']}/{s['atk']})")
    by = {}
    for t, s in S.items():
        if s["ct"]:
            by.setdefault(s["ct"], []).append(s)
    clans = []
    for ct, L in by.items():
        a, miss = sum(x["atk"] for x in L), sum(x["miss"] for x in L)
        if len(L) < CLAN_MIN or not a:
            continue
        use, avg, cg = a / (a + miss), sum(x["stars"] for x in L) / a, sum(x["cg"] for x in L)
        clans.append((round(40 * use + 30 * avg / 3 + 30 * min(1, cg / CG_GOAL), 1), ct, use, avg, cg))
    if clans:
        sc, ct, use, avg, cg = max(clans)
        add("clan", ct, f"{sc}/100: {round(100 * use)}% attacks used, {avg:.2f} stars per attack, {cg:,} Clan Games", name=cname(ct, P), ctag=ct)
    return out


def main():
    D = T.jload("hall_of_fame.json", {"awards": [], "live": {}})
    live = D.get("live") or {}
    if live.get("season") and live["season"] != T.YM:
        have = {a["id"] for a in D["awards"]}
        D["awards"] += [dict(a, at=T.TODAY) for a in live.get("awards", []) if a["id"] not in have]
    D["live"] = {"season": T.YM, "awards": compute(T.YM)}
    T.jsave("hall_of_fame.json", D)
    print("locked", len(D["awards"]), "live", len(D["live"]["awards"]))


if __name__ == "__main__":
    main()
