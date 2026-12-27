"""Counts the fans' predictions. Runs inside the sync workflow, standard library only, no secret needed.

Fans save a pick in Firebase (collection "predictions", rules in firestore.rules). To keep the Firebase free quota safe, the site
never reads all picks. This script reads only the NEW picks since the last run, adds them up, scores the finished wars, and writes
  predictions.json   what the site shows: vote split of the open wars and the top 50 fans
  predstate.json     the script's own memory (picks of wars that are not finished yet, and the cursor)
Needs firebase.projectId in config.js. Without it the script does nothing.
Usage:  python predictions_sync.py
"""
import datetime, json, os, re, sys, urllib.request

STATE, OUT = "predstate.json", "predictions.json"
UA = "msk-predictions"

def finished(m):
    return m.get("state") == "warEnded" or m.get("source") == "manual"

def winner(m):
    if m["aStars"] != m["bStars"]:
        return "a" if m["aStars"] > m["bStars"] else "b"
    ap, bp = m.get("aPct") or 0, m.get("bPct") or 0
    return "a" if ap > bp else "b" if bp > ap else "d"

def project():
    try:
        mt = re.search(r'projectId:\s*"([^"]+)"', open("config.js", encoding="utf-8").read())
        return mt.group(1) if mt else ""
    except OSError:
        return ""

def load(path, default):
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return default

def new_docs(pid, cursor):
    """All prediction documents created after the cursor, oldest first."""
    base = os.environ.get("FIRESTORE_BASE", "https://firestore.googleapis.com")      # the variable is only for tests
    url = f"{base}/v1/projects/{pid}/databases/(default)/documents:runQuery"
    out = []
    while True:
        q = dict(from_=[dict(collectionId="predictions")], orderBy=[dict(field=dict(fieldPath="createdAt"), direction="ASCENDING")], limit=500)
        if cursor:
            q["where"] = dict(fieldFilter=dict(field=dict(fieldPath="createdAt"), op="GREATER_THAN", value=dict(timestampValue=cursor)))
        body = json.dumps(dict(structuredQuery={("from" if k == "from_" else k): v for k, v in q.items()})).encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "User-Agent": UA}, method="POST")
        rows = json.load(urllib.request.urlopen(req, timeout=30))
        docs = [r["document"] for r in rows if "document" in r]
        for d in docs:
            f = d.get("fields", {})
            g = lambda k: (f.get(k, {}).get("stringValue") or "")
            ts = f.get("createdAt", {}).get("timestampValue", "")
            out.append(dict(uid=g("uid"), nick=g("nick"), fx=g("fx"), pick=g("pick"), sd=f.get("sd", {}).get("integerValue"), ts=ts))
            cursor = ts or cursor
        if len(docs) < 500:
            return out, cursor

DIFF = {}


def result_of(D, fx):
    """'a' = the first clan (sorted by name), 'b' = the second, 'd' = draw, None = not finished (or not found)."""
    try:
        tid, stage, pair = fx.split(":", 2)
        n0, n1 = sorted(pair.split("~"))
    except ValueError:
        return None
    t = next((x for x in D["tournaments"] if str(x["id"]) == tid), None)
    if not t:
        return None
    m = next((x for x in t["matches"] if x["stage"] == stage and {x["a"], x["b"]} == {n0, n1} and finished(x)), None)
    if not m:
        return None
    DIFF[fx] = abs(int(m.get("aStars") or 0) - int(m.get("bStars") or 0))
    w = winner(m)
    return "d" if w == "d" else ("a" if m[w] == n0 else "b")

def main():
    pid = project()
    if not pid:
        print("predictions: no firebase.projectId in config.js, skipped")
        return
    D = load("data.json", None)
    if not D:
        return
    import evtours
    D["tournaments"] = D["tournaments"] + evtours.load()
    S = load(STATE, {})
    S.setdefault("cursor", ""); S.setdefault("picks", {}); S.setdefault("fans", {}); S.setdefault("first", {})
    try:
        docs, S["cursor"] = new_docs(pid, S["cursor"])
    except Exception as e:
        print("predictions: could not read Firebase:", str(e)[:120])
        return
    today = datetime.date.today().isoformat()
    for d in docs:
        if not (d["uid"] and d["fx"] and d["pick"] in ("a", "b", "d")):
            continue
        fx = S["picks"].setdefault(d["fx"], {})
        if d["uid"] in fx:
            continue
        fx[d["uid"]] = d["pick"]
        if d.get("sd") is not None:
            S.setdefault("sd", {}).setdefault(d["fx"], {})[d["uid"]] = int(d["sd"])
        S["first"].setdefault(d["fx"], today)
        f = S["fans"].setdefault(d["uid"], dict(n=d["nick"], ok=0, done=0, p=0))
        f["n"] = d["nick"] or f["n"]; f["p"] += 1
    counts = {}
    for fx in list(S["picks"]):
        res = result_of(D, fx)
        if res is not None:                                   # finished: score it and forget the picks
            for uid, p in S["picks"][fx].items():
                f = S["fans"].setdefault(uid, dict(n="Fan", ok=0, done=0, p=0))
                f["done"] += 1; f["ok"] += 1 if p == res else 0
                if p == res and p != "d" and S.get("sd", {}).get(fx, {}).get(uid) == DIFF.get(fx):
                    f["b"] = f.get("b", 0) + 1
            del S["picks"][fx]; S["first"].pop(fx, None)
        elif (datetime.date.today() - datetime.date.fromisoformat(S["first"].get(fx, today))).days > 60:
            del S["picks"][fx]; S["first"].pop(fx, None)      # season was closed, the war will never finish
        else:
            c = counts.setdefault(fx, dict(a=0, b=0, d=0))
            for p in S["picks"][fx].values():
                c[p] += 1
    top = sorted(S["fans"].items(), key=lambda kv: (-(kv[1]["ok"] + kv[1].get("b", 0)), -(kv[1]["ok"] / kv[1]["done"] if kv[1]["done"] else 0), -kv[1]["p"]))[:50]
    pub = dict(updated=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), counts=counts,
               fans=[dict(u=uid, n=f["n"], ok=f["ok"], b=f.get("b", 0), done=f["done"], p=f["p"]) for uid, f in top if f["p"]])
    json.dump(S, open(STATE, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(pub, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"predictions: {len(docs)} new pick(s), {len(counts)} open war(s), {len(pub['fans'])} fan(s) on the board")

if __name__ == "__main__":
    main()
