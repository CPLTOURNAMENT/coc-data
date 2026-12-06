#!/usr/bin/env python3
"""Reads the clans in wars_clans.txt from the Clash of Clans API and writes warhub.json (used by wars.html).
Needs COC_API_TOKEN (same secret as coc_sync.py). Uses the same RoyaleAPI proxy by default."""
import json, os, re, urllib.request, urllib.parse, datetime

BASE = os.environ.get("COC_API_BASE", "https://cocproxy.royaleapi.dev/v1")
TOKEN = os.environ.get("COC_API_TOKEN", "")
q = lambda t: urllib.parse.quote(t)


def api(path):
    req = urllib.request.Request(BASE + path, headers={"Authorization": "Bearer " + TOKEN})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except Exception as e:
        print("skip", path, e)
        return None


def side(s):
    return {
        "tag": s.get("tag"), "name": s.get("name"), "level": s.get("clanLevel"),
        "stars": s.get("stars", 0), "pct": s.get("destructionPercentage", 0), "attacks": s.get("attacks", 0),
        "badge": (s.get("badgeUrls") or {}).get("medium"),
        "members": [{
            "tag": m["tag"], "name": m["name"], "th": m.get("townhallLevel"), "pos": m.get("mapPosition"),
            "atk": [{"o": a["order"], "s": a["stars"], "d": a["destructionPercentage"], "t": a["defenderTag"]}
                    for a in m.get("attacks", [])],
        } for m in s.get("members", [])],
    }


def war(w, cwl):
    if not w or w.get("state") in (None, "notInWar"):
        return None
    a, b = side(w["clan"]), side(w["opponent"])
    return {
        "id": "-".join(sorted([a["tag"], b["tag"]])).replace("#", ""), "cwl": cwl, "state": w["state"],
        "size": w.get("teamSize"), "apm": w.get("attacksPerMember", 2),
        "start": w.get("startTime"), "end": w.get("endTime"), "a": a, "b": b,
    }


def cwl_war(tag):
    g = api(f"/clans/{q(tag)}/currentwar/leaguegroup")
    if not g or g.get("state") == "notInWar":
        return None
    for rnd in reversed(g.get("rounds", [])):
        tags = [t for t in rnd.get("warTags", []) if t != "#0"]
        if not tags:
            continue
        for wt in tags:
            w = api(f"/clanwarleagues/wars/{q(wt)}")
            if w and tag in (w["clan"]["tag"], w["opponent"]["tag"]):
                if w["opponent"]["tag"] == tag:  # show our clan on the left
                    w["clan"], w["opponent"] = w["opponent"], w["clan"]
                return war(w, True)
        break
    return None


def main():
    tags = []
    if os.path.exists("wars_clans.txt"):
        for line in open("wars_clans.txt", encoding="utf-8"):
            m = re.match(r"\s*(#[0-9A-Za-z]+)", line)
            if m and not line.lstrip().startswith("//"):
                tags.append(m.group(1).upper())
    clans, wars = [], {}
    for tag in tags:
        c = api(f"/clans/{q(tag)}")
        if not c:
            continue
        w = war(api(f"/clans/{q(tag)}/currentwar"), False) or cwl_war(tag)
        if w:
            wars[w["id"]] = w
        log = (api(f"/clans/{q(tag)}/warlog?limit=30") or {}).get("items", [])
        clans.append({
            "tag": tag, "name": c["name"], "badge": c["badgeUrls"]["medium"], "level": c.get("clanLevel"),
            "members": c.get("members"), "type": c.get("type"), "points": c.get("clanPoints"),
            "bbPoints": c.get("clanBuilderBasePoints"), "capPoints": c.get("clanCapitalPoints"),
            "wins": c.get("warWins"), "league": (c.get("warLeague") or {}).get("name"),
            "desc": c.get("description", ""), "war": w["id"] if w else None,
            "list": [{"tag": m["tag"], "name": m["name"], "role": m.get("role"), "th": m.get("townHallLevel"),
                      "trophies": m.get("trophies"), "don": m.get("donations"), "rank": m.get("clanRank")}
                     for m in c.get("memberList", [])],
            "log": [{"result": l.get("result"), "end": l.get("endTime"), "size": l.get("teamSize"),
                     "vs": (l.get("opponent") or {}).get("name"), "stars": l["clan"].get("stars"),
                     "oppStars": (l.get("opponent") or {}).get("stars"), "pct": l["clan"].get("destructionPercentage"),
                     "oppPct": (l.get("opponent") or {}).get("destructionPercentage"), "attacks": l["clan"].get("attacks")}
                    for l in log],
        })

    def top(path, key, pts):
        r = (api(path) or {}).get("items", [])
        return [{"tag": i["tag"], "name": i["name"], "rank": i.get("rank"), "pts": i.get(pts),
                 "badge": (i.get("badgeUrls") or {}).get("medium"),
                 "clan": (i.get("clan") or {}).get("name"), "members": i.get("members")} for i in r]

    rank = {
        "legend": top("/locations/global/rankings/players?limit=50", "p", "trophies"),
        "builder": top("/locations/global/rankings/clans-builder-base?limit=50", "c", "clanBuilderBasePoints"),
        "capital": top("/locations/global/rankings/capitals?limit=50", "c", "clanCapitalPoints"),
    }
    out = {"updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "clans": clans, "wars": list(wars.values()), "rank": rank}
    json.dump(out, open("warhub.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("clans", len(clans), "wars", len(wars))


if __name__ == "__main__":
    main()
