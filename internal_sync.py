#!/usr/bin/env python3
"""Internal 5v5 war tournaments (run by .github/workflows/internal.yml).
Reads internalTours from Firestore (public read), then writes internal.json with:
  pool:  each tournament clan's current members (GET /clans/{tag}/members) for the draft
  tours: for tournaments in status "live", every Regular War since startedAt (GET /clans/{tag}/currentwar): stars + destruction per player.
Needs COC_API_TOKEN (same secret as the other jobs) and firebase.projectId in config.js."""
import datetime as dt, json, os, re, urllib.parse, urllib.request

BASE = os.environ.get("COC_API_BASE", "https://cocproxy.royaleapi.dev/v1")
TOKEN = os.environ.get("COC_API_TOKEN", "")
q = urllib.parse.quote


def api(path):
    try:
        req = urllib.request.Request(BASE + path, headers={"Authorization": "Bearer " + TOKEN})
        return json.load(urllib.request.urlopen(req, timeout=30))
    except Exception as e:
        print("skip", path, e)
        return None


def tours():
    pid = re.search(r'projectId:\s*"([^"]+)"', open("config.js", encoding="utf-8").read()).group(1)
    url = f"https://firestore.googleapis.com/v1/projects/{pid}/databases/(default)/documents/internalTours?pageSize=200"
    out = []
    try:
        for d in json.load(urllib.request.urlopen(url, timeout=30)).get("documents", []):
            f = {k: next(iter(v.values())) for k, v in d.get("fields", {}).items()}
            out.append({"id": d["name"].split("/")[-1], "clanTag": f.get("clanTag", ""), "status": f.get("status", ""),
                        "startedAt": int(f.get("startedAt", 0) or 0), "warLimit": int(f.get("warLimit", 1) or 1)})
    except Exception as e:
        print("firestore", e)
    return out


def ms(s):  # 20261205T120000.000Z -> epoch ms
    return int(dt.datetime.strptime(s[:15], "%Y%m%dT%H%M%S").replace(tzinfo=dt.timezone.utc).timestamp() * 1000) if s else 0


def main():
    old = {}
    if os.path.exists("internal.json"):
        try:
            old = json.load(open("internal.json", encoding="utf-8"))
        except Exception:
            pass
    ts = tours()
    out = {"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "pool": {}, "tours": {}}
    for tag in sorted({t["clanTag"] for t in ts if t["clanTag"] and t["status"] in ("draft", "live")}):
        c = api(f"/clans/{q(tag)}/members")
        if c:
            out["pool"][tag] = [{"t": m["tag"], "n": m["name"], "r": m.get("role"), "th": m.get("townHallLevel")} for m in c.get("items", [])]
        else:
            out["pool"][tag] = old.get("pool", {}).get(tag, [])
    for t in ts:
        if t["status"] not in ("live", "done"):
            continue
        wars = dict((old.get("tours", {}).get(t["id"]) or {}).get("wars", {}))
        if t["status"] == "live" and len(wars) < t["warLimit"] + 1:
            w = api(f"/clans/{q(t['clanTag'])}/currentwar")
            if w and w.get("state") in ("inWar", "warEnded") and ms(w.get("endTime")) > t["startedAt"]:
                p = {}
                for m in w["clan"].get("members", []):
                    at = m.get("attacks", [])
                    p[m["tag"]] = {"s": sum(a["stars"] for a in at), "d": sum(a["destructionPercentage"] for a in at), "n": len(at)}
                wars[w["startTime"]] = {"start": w["startTime"], "end": w.get("endTime"), "state": w["state"], "size": w.get("teamSize"), "p": p}
        keep = sorted(wars)[: t["warLimit"]]
        out["tours"][t["id"]] = {"wars": {k: wars[k] for k in keep}}
    json.dump(out, open("internal.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("tours", len(ts), "pools", len(out["pool"]))


if __name__ == "__main__":
    main()
