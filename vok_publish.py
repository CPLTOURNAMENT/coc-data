"""Verified clans -> Firestore mskVok/all. firestore.rules and the site read it: not in the list, no Coins / My clan / Internal."""
import json, sys
import hubsync, push

if not push.enabled():
    sys.exit("FIREBASE_SERVICE_ACCOUNT is not set")
clans = hubsync.fetch()
if not clans:
    sys.exit("No registered clans could be read: the old list stays")
json.load(open("clans.json", encoding="utf-8"))          # unreadable file: stop here, the old list stays
tags = sorted({c["tag"].lstrip("#").upper() for c in clans if c.get("tag") and hubsync.verified(c)})
url = f"https://firestore.googleapis.com/v1/projects/{push._sa()['project_id']}/databases/(default)/documents/mskVok/all"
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
