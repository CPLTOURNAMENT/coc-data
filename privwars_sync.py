#!/usr/bin/env python3
"""Friendly-war scores for the private tournaments (tournaments.js).

The website writes one small document per running tournament into Firestore: warWatch/<tournament id>
  { tid, name, tags: ["#CLAN1", "#CLAN2", ...], size: 15, since: <ms when the tournament started> }
This script reads that list, asks the Clash of Clans API for the current war of every clan, keeps every war that is
between two clans of the same tournament (same war size, started after the tournament started) and writes privwars.json.
The site matches those wars to the bracket by itself. The API only shows the LATEST war of a clan, so wars already saved
in privwars.json are kept and updated.

Needs: COC_API_TOKEN (same key as coc_sync.py). Optional: COC_API_BASE.
Run: python privwars_sync.py        test without the API: python privwars_sync.py --dry
"""
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("COC_API_BASE", "https://cocproxy.royaleapi.dev/v1")
OUT = "privwars.json"


def project_id():
    try:
        m = re.search(r'projectId:\s*"([^"]+)"', open("config.js", encoding="utf-8").read())
    except OSError:
        return None
    return m.group(1) if m else None


def val(f):
    """Firestore REST value -> python"""
    if "stringValue" in f:
        return f["stringValue"]
    if "integerValue" in f:
        return int(f["integerValue"])
    if "doubleValue" in f:
        return float(f["doubleValue"])
    if "arrayValue" in f:
        return [val(x) for x in f["arrayValue"].get("values", [])]
    return None


def read_watch():
    pid = project_id()
    if not pid:
        print("no firebase.projectId in config.js")
        return {}
    url = f"https://firestore.googleapis.com/v1/projects/{pid}/databases/(default)/documents/warWatch?pageSize=100"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "msk-privwars"})
        docs = json.load(urllib.request.urlopen(req, timeout=25)).get("documents", [])
    except Exception as e:
        print("could not read warWatch:", str(e)[:100])
        return None
    out = {}
    for d in docs:
        f = {k: val(v) for k, v in d.get("fields", {}).items()}
        tid = d["name"].rsplit("/", 1)[-1]
        tags = [str(t).upper() for t in (f.get("tags") or []) if str(t).startswith("#")]
        if len(tags) >= 2 and f.get("size"):
            out[tid] = {"tags": tags, "size": int(f["size"]), "since": int(f.get("since") or 0)}
    return out


def api(path):
    token = os.environ.get("COC_API_TOKEN")
    if not token:
        sys.exit("Set COC_API_TOKEN")
    req = urllib.request.Request(BASE + path, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def ms(t):
    """'20261205T081500.000Z' -> epoch milliseconds"""
    if not t:
        return 0
    try:
        return int(datetime.datetime.strptime(t[:15], "%Y%m%dT%H%M%S").replace(tzinfo=datetime.timezone.utc).timestamp() * 1000)
    except ValueError:
        return 0


def read_old():
    try:
        return json.load(open(OUT, encoding="utf-8")).get("tournaments", {})
    except (OSError, ValueError):
        return {}


def war_record(cw, tag, opp):
    state = {"warEnded": "warEnded", "inWar": "inWar"}.get(cw.get("state"), "preparation")
    me, other = cw["clan"], cw["opponent"]
    return {
        "a": me.get("tag", tag).upper(), "b": other.get("tag", opp).upper(),
        "aStars": int(me.get("stars") or 0), "bStars": int(other.get("stars") or 0),
        "aPct": round(float(me.get("destructionPercentage") or 0), 2), "bPct": round(float(other.get("destructionPercentage") or 0), 2),
        "state": state, "prep": ms(cw.get("preparationStartTime")), "start": ms(cw.get("startTime")), "end": ms(cw.get("endTime")),
        "size": int(cw.get("teamSize") or 0),
    }


def main():
    dry = "--dry" in sys.argv
    watch = read_watch()
    if watch is None:            # Firestore not reachable: keep the file as it is
        return
    old = read_old()
    result = {}
    cache = {}
    for tid, w in watch.items():
        wars = {}
        for x in (old.get(tid, {}).get("wars") or []):
            wars[f'{"|".join(sorted([x["a"], x["b"]]))}|{x["prep"]}'] = x
        tags = set(w["tags"])
        for tag in w["tags"]:
            if dry:
                break
            if tag not in cache:
                try:
                    cache[tag] = api(f"/clans/{urllib.parse.quote(tag)}/currentwar")
                except urllib.error.HTTPError as e:
                    cache[tag] = None
                    print(f"  {tag}: {e.code} (war log private or clan not found)")
                except Exception as e:
                    cache[tag] = None
                    print(f"  {tag}: {str(e)[:80]}")
            cw = cache[tag]
            if not cw or cw.get("state") not in ("preparation", "inWar", "warEnded"):
                continue
            opp = ((cw.get("opponent") or {}).get("tag") or "").upper()
            if opp not in tags or int(cw.get("teamSize") or 0) != w["size"]:
                continue
            prep = ms(cw.get("preparationStartTime"))
            if prep < w["since"]:
                continue
            wars[f'{"|".join(sorted([tag, opp]))}|{prep}'] = war_record(cw, tag, opp)
        result[tid] = {"wars": sorted(wars.values(), key=lambda x: x["prep"])}
    if result == old:
        print("privwars: nothing changed")
        return
    json.dump({"updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "tournaments": result},
              open(OUT, "w", encoding="utf-8"), separators=(",", ":"))
    print("privwars: saved", {k: len(v["wars"]) for k, v in result.items()})


if __name__ == "__main__":
    main()
