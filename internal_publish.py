"""107: internal tournament data -> Firestore internalFiles/<clan tag without #>, readable only by that clan and staff."""
import glob, hashlib, json, sys
import push

def load(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}

if not push.enabled():
    sys.exit("FIREBASE_SERVICE_ACCOUNT is not set")
tours = dict(load("internal.json").get("tours", {}))
for f in glob.glob("internal/t/*.json"):
    d = load(f); tours[d["id"]] = d
recs = dict(load("internal_records.json").get("items", {}))
for f in glob.glob("internal/records/*.json"):
    recs.update(load(f).get("items", {}))
clans = {}
for kind, items in (("tours", tours), ("records", recs)):
    for tid, t in items.items():
        if kind == "tours" and tid in recs:
            continue
        clans.setdefault(tid.split("_")[0], {"tours": {}, "records": {}})[kind][tid] = t
base = f"https://firestore.googleapis.com/v1/projects/{push._sa()['project_id']}/databases/(default)/documents/internalFiles/"
H, done = load("internal_pub_hash.json"), 0
for ck, v in clans.items():
    h = hashlib.sha1(json.dumps(v, sort_keys=True).encode()).hexdigest()
    if H.get(ck) == h:
        continue
    st, js = push._http("PATCH", base + ck, {"fields": {"json": {"stringValue": json.dumps(v, ensure_ascii=False)}}})
    if st != 200:
        print(f"write failed {ck} {st} {str(js)[:120]}")
        continue
    H[ck] = h; done += 1
if done:
    with open("internal_pub_hash.json", "w", encoding="utf-8") as f:
        json.dump(H, f)
print("internal files:", done, "of", len(clans), "clan(s) written")
