"""Publishes the PRIVATE page data of every clan to Firestore: clanPrivate/<TAG>  (roster + stats for the "My clan" page).
Why Firestore and not a JSON file: every file in this public repo can be opened by anybody. A Firestore document is protected by firestore.rules,
which only let the members of that clan (and the staff) read clanPrivate/<their own tag>.
Needs the GitHub secret FIREBASE_SERVICE_ACCOUNT and `pip install google-auth requests` (the other jobs already use them).
Only clans whose data changed are written (the hashes are kept in private_hash.json, which holds no clan data)."""
import datetime, hashlib, json, os, sys
import push                                           # reuses the service account login of the phone alerts

ROSTER, WARLOG, HASHES = "roster.json", "warlog.json", "private_hash.json"
MAX_PER_RUN = 150                                      # the Firestore free plan allows 20,000 writes a day

def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default

def ct_of(tag):                                        # Firestore document id: the tag without #, like the chat rooms
    return str(tag).strip().upper().replace("#", "").replace("O", "0")

def streak(items):
    s = 0
    for w in sorted(items, key=lambda x: x.get("e", 0), reverse=True):
        r = w.get("r")
        if r not in ("win", "lose"):
            break
        d = 1 if r == "win" else -1
        if s and (s > 0) != (d > 0):
            break
        s += d
    return s

def build(tag, c, wl):
    players = c.get("players", {})
    members = [{"t": t, "n": p.get("n", ""), "h": int(p.get("h") or 0), "r": p.get("role", "member"), "a": bool(p.get("active")), "l": p.get("last", ""), "f": p.get("first", "")}
               for t, p in players.items()]
    items = (wl or {}).get("items", [])
    wins = sum(1 for w in items if w.get("r") == "win"); losses = sum(1 for w in items if w.get("r") == "lose"); draws = sum(1 for w in items if w.get("r") == "tie")
    ths = [m["h"] for m in members if m["h"]]
    old = sorted((w for w in items if w.get("e")), key=lambda w: w["e"])
    ev, run, best = [], 0, 0
    if old:
        ev.append({"at": old[0]["e"], "t": "Mudhal pathivaana war: " + str(old[0].get("opp", ""))})
    won = [w for w in old if w.get("r") == "win"]
    if won:
        b = max(won, key=lambda w: w.get("cs", 0) - w.get("os", 0))
        ev.append({"at": b["e"], "t": f'Periya vetri: {b.get("opp", "")} ({b.get("cs")}-{b.get("os")})'})
    for w in old:
        run = run + 1 if w.get("r") == "win" else 0
        if run > best:
            best, at = run, w["e"]
    if best > 2:
        ev.append({"at": at, "t": f"{best} war thodar vetri"})
    since = datetime.datetime.now().timestamp() - 30 * 86400
    return {"timeline": ev, "w30": sum(1 for w in old if w["e"] > since), "tag": tag, "name": c.get("name", tag), "updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M"),
            "members": members,
            "stats": {"members": len(members), "active": sum(1 for m in members if m["a"]), "avgTh": round(sum(ths) / len(ths), 1) if ths else 0,
                      "wars": len(items), "wins": wins, "losses": losses, "draws": draws, "streak": streak(items)}}

def fv(v):                                             # Python value -> Firestore REST value
    if v is None: return {"nullValue": None}
    if isinstance(v, bool): return {"booleanValue": v}
    if isinstance(v, int): return {"integerValue": str(v)}
    if isinstance(v, float): return {"doubleValue": v}
    if isinstance(v, str): return {"stringValue": v}
    if isinstance(v, list): return {"arrayValue": {"values": [fv(x) for x in v]}}
    return {"mapValue": {"fields": {k: fv(x) for k, x in v.items()}}}

def main():
    if not push.enabled():
        print("clan private data: FIREBASE_SERVICE_ACCOUNT is not set, skipped"); return 0
    R, W = load(ROSTER, {}).get("clans", {}), load(WARLOG, {}).get("clans", {})
    H = load(HASHES, {}); pid = push._sa()["project_id"]
    base = f"https://firestore.googleapis.com/v1/projects/{pid}/databases/(default)/documents/clanPrivate/"
    done = 0
    for tag, c in R.items():
        if tag.startswith("#BOT") or c.get("bot") or not c.get("players"):
            continue
        ct = ct_of(tag); doc = build(tag, c, W.get(tag))
        h = hashlib.sha1(json.dumps({k: v for k, v in doc.items() if k != "updated"}, sort_keys=True).encode()).hexdigest()
        if H.get(ct) == h:
            continue
        if done >= MAX_PER_RUN:
            print("clan private data: limit reached, the rest follows in the next run"); break
        st, js = push._http("PATCH", base + ct, {"fields": {k: fv(v) for k, v in doc.items()}})
        if st == 200:
            H[ct] = h; done += 1
        else:
            print("  could not write", ct, st, str(js)[:120])
    if done:
        with open(HASHES, "w", encoding="utf-8") as f:
            json.dump(H, f, sort_keys=True)
    print(f"clan private data: {done} clan(s) written")
    return 0

if __name__ == "__main__":
    sys.exit(main())
