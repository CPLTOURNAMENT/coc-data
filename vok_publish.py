"""Verified clans -> Firestore mskVok/all. firestore.rules and the site read it: not in the list, no Coins / My clan / Internal.
Also each verified clan's in-game members -> mskMembers/<clan tag>: firestore.rules lets an account claim a player tag's coins only
when the tag is in its own clan. mskMembers/_index keeps a hash per clan, so only changed lists are written."""
import hashlib, json, sys, urllib.parse
import hubsync, push

if not push.enabled():
    sys.exit("FIREBASE_SERVICE_ACCOUNT is not set")
clans = hubsync.fetch()
if not clans:
    sys.exit("No registered clans could be read: the old list stays")
info = json.load(open("clans.json", encoding="utf-8")).get("clans") or {}          # unreadable file: stop here, the old list stays
tags = sorted({c["tag"].lstrip("#").upper() for c in clans if c.get("tag") and hubsync.verified(c)})
root = f"https://firestore.googleapis.com/v1/projects/{push._sa()['project_id']}/databases/(default)/documents"
url = root + "/mskVok/all"
st, js = push._http("GET", url)
if st not in (200, 404):
    sys.exit(f"Could not read mskVok/all ({st})")
old = [v.get("stringValue") for v in js.get("fields", {}).get("tags", {}).get("arrayValue", {}).get("values", [])]
if st == 200 and old == tags:
    print("verified clans: no change,", len(tags))
else:
    st, js = push._http("PATCH", url, {"fields": {"tags": {"arrayValue": {"values": [{"stringValue": t} for t in tags]}}}})
    if st != 200:
        sys.exit(f"Could not save mskVok/all ({st}): {js}")
    print("verified clans saved:", len(tags))

def strings(values): return {"arrayValue": {"values": [{"stringValue": x} for x in values]}}

st, js = push._http("GET", root + "/mskMembers/_index")
if st not in (200, 404):
    sys.exit(f"Could not read mskMembers/_index ({st})")
seen = {k: x.get("stringValue") for k, x in js.get("fields", {}).get("h", {}).get("mapValue", {}).get("fields", {}).items()}
done, failed = dict(seen), []
for t in tags:          # same tag form as coinTag() in firestore.rules
    members = sorted({m["t"].upper().replace("#", "").replace("O", "0") for m in (info.get(t) or {}).get("members", []) if m.get("t")})
    digest = hashlib.sha1(",".join(members).encode()).hexdigest()
    if not members or seen.get(t) == digest:          # nothing read for this clan: the old list stays
        continue
    st, _ = push._http("PATCH", f"{root}/mskMembers/{urllib.parse.quote(t)}", {"fields": {"tags": strings(members)}})
    if st == 200:
        done[t] = digest
    else:
        failed.append(t)
if done != seen:
    st, js = push._http("PATCH", root + "/mskMembers/_index", {"fields": {"h": {"mapValue": {"fields": {k: {"stringValue": x} for k, x in done.items()}}}}})
    if st != 200:
        sys.exit(f"Could not save mskMembers/_index ({st}): {js}")
print("clan member lists saved:", sum(done[k] != seen.get(k) for k in done))
if failed:
    sys.exit(f"Could not save the member list of {len(failed)} clans")
