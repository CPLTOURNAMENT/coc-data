"""Clans that registered on the site (Firebase collection "clans", readable by everybody). Used by clanmeta.py and directory.py.
Needs firebase.projectId in config.js. Without it, or when Firebase cannot be reached, it returns an empty list and nothing breaks."""
import json, os, re, urllib.request

UA = "msk-tournaments-sync"
LIMIT = 1000          # the site holds at most 1000 clans (the oldest registrations win)


def project():
    try:
        return re.search(r'projectId:\s*"([^"]+)"', open("config.js", encoding="utf-8").read()).group(1)
    except (OSError, AttributeError):
        return ""


def _v(x):
    for k in ("stringValue", "integerValue", "booleanValue", "timestampValue"):
        if k in x:
            return x[k]
    if "mapValue" in x:
        return {a: _v(b) for a, b in x["mapValue"].get("fields", {}).items()}
    if "arrayValue" in x:
        return [_v(i) for i in x["arrayValue"].get("values", [])]
    return None


_cache = []


def fetch():
    """Registered clans, read once per run."""
    if not _cache:
        _cache.append(_fetch())
    return _cache[0]


def choice(c, month, key, fallback=None):
    """What the captain chose for a month: the 3-month calendar first, the older single choice (join) second."""
    p = (c.get("plan") or {}).get(month) or {}
    if key in p:
        return p[key]
    return (c.get("join") or {}).get(key, fallback)


def verified(c):
    """A clan that registered with a verification code plays only after clanmeta.py found that code in the real clan description
    (clans.json: vok). Clans from before the codes (no vcode) are accepted as they were."""
    if not c.get("vcode"):
        return True
    try:
        return bool(((json.load(open("clans.json", encoding="utf-8")).get("clans") or {}).get(c["tag"].lstrip("#").upper()) or {}).get("vok"))
    except (OSError, ValueError):
        return False


def events(c, month):
    """The MSK Trophy events the clan chose for a month (two 10-day blocks, or one whole-month event)."""
    if not plays(c, month):
        return set()
    p = (c.get("plan") or {}).get(month)
    if p is None:
        p = c.get("join") or {}
    ev = p.get("evs")
    if not isinstance(ev, list):
        ev = [p.get("b1"), p.get("b2"), p.get("ev")]
    return {str(x) for x in ev if x}


def plays(c, month):
    """False when the captain chose 'we skip' for this month in the 3-month plan."""
    p = (c.get("plan") or {}).get(month) or {}
    return p.get("play") is not False


def _fetch():
    pid = project()
    if not pid:
        return []
    base = os.environ.get("FIRESTORE_BASE", "https://firestore.googleapis.com")      # the variable is only for tests
    out, tok = [], ""
    try:
        while True:
            url = f"{base}/v1/projects/{pid}/databases/(default)/documents/clans?pageSize=300" + (f"&pageToken={tok}" if tok else "")
            j = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30))
            for d in j.get("documents", []):
                f = {a: _v(b) for a, b in d.get("fields", {}).items()}
                if str(f.get("tag", "")).startswith("#"):
                    f["at"] = f.get("createdAt") or d.get("createTime", "")
                    out.append(f)
            tok = j.get("nextPageToken", "")
            if not tok:
                break
    except Exception as e:
        print("  registered clans not read:", str(e)[:80])
        return []
    out.sort(key=lambda c: c.get("at", ""))
    return out[:LIMIT]
