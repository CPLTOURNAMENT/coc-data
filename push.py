"""Phone push notifications through Firebase Cloud Messaging (FCM). Used by notify.py.
Needs the GitHub secret FIREBASE_SERVICE_ACCOUNT (the whole service account JSON) and `pip install google-auth requests`.
The phones that turned alerts on are saved by the website in Firestore (pushTokens). Without the secret nothing happens."""
import datetime, json, os, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

_cache = {}

def _sa():
    raw = os.environ.get("FIREBASE_SERVICE_ACCOUNT", "").strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        print("  push: FIREBASE_SERVICE_ACCOUNT is not valid JSON")
        return None

def enabled():
    if not _sa():
        return False
    try:
        import google.oauth2.service_account, google.auth.transport.requests   # noqa: F401
    except ImportError:
        print("  push: google-auth is not installed (pip install google-auth requests)")
        return False
    return True

def _token():
    if "t" not in _cache:
        from google.oauth2 import service_account
        from google.auth.transport.requests import Request
        c = service_account.Credentials.from_service_account_info(_sa(), scopes=["https://www.googleapis.com/auth/cloud-platform"])
        c.refresh(Request())
        _cache["t"] = c.token
    return _cache["t"]

def _http(method, url, body=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), method=method,
                                 headers={"Authorization": "Bearer " + _token(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}

def subscribers():
    pid = _sa()["project_id"]
    base = f"https://firestore.googleapis.com/v1/projects/{pid}/databases/(default)/documents/pushTokens"
    out, page = [], ""
    while len(out) < 1000:
        st, js = _http("GET", base + "?pageSize=300" + (("&pageToken=" + urllib.parse.quote(page)) if page else ""))
        if st != 200:
            print("  push: could not read the phone list, status", st)
            break
        for d in js.get("documents", []):
            f = d.get("fields", {})
            tok = f.get("token", {}).get("stringValue", "")
            tp = [v.get("stringValue", "") for v in f.get("topics", {}).get("arrayValue", {}).get("values", [])]
            if tok:
                out.append((d["name"], tok, tp))
        page = js.get("nextPageToken", "")
        if not page:
            break
    return out

def is_quiet(q, now=None):
    """True when this phone's own local time is inside its quiet hours."""
    try:
        hm = (now or datetime.datetime.now(datetime.timezone.utc)).astimezone(ZoneInfo(q["tz"])).strftime("%H:%M")
        a, b = q["from"], q["to"]
    except Exception:
        return False
    return a <= hm < b if a <= b else hm >= a or hm < b

def quiet_hours():
    """{token: {from, to, tz}} from Firestore pushQuiet."""
    base = f"https://firestore.googleapis.com/v1/projects/{_sa()['project_id']}/databases/(default)/documents/pushQuiet"
    out, page = {}, ""
    while True:
        st, js = _http("GET", base + "?pageSize=300" + (("&pageToken=" + urllib.parse.quote(page)) if page else ""))
        if st != 200:
            return out
        for d in js.get("documents", []):
            f = {k: v.get("stringValue", "") for k, v in d.get("fields", {}).items()}
            out[f.get("token", "")] = f
        page = js.get("nextPageToken", "")
        if not page:
            return out

def send_players(messages, link, coll="pushPlayers"):
    """messages: {player tag: (title, body)}. Sends to phones that asked for that player. Returns the tags sent."""
    base = f"https://firestore.googleapis.com/v1/projects/{_sa()['project_id']}/databases/(default)/documents/{coll}"
    sleeping, sent, page = quiet_hours(), set(), ""
    while True:
        st, js = _http("GET", base + "?pageSize=300" + (("&pageToken=" + urllib.parse.quote(page)) if page else ""))
        if st != 200:
            return sent
        for d in js.get("documents", []):
            f = d.get("fields", {})
            tok, tag = f.get("token", {}).get("stringValue", ""), f.get("tag", {}).get("stringValue", "")
            if tag not in messages or (tok in sleeping and is_quiet(sleeping[tok])):
                continue
            msg = {"token": tok, "notification": {"title": messages[tag][0], "body": messages[tag][1]}}
            if link.startswith("https://"):
                msg["webpush"] = {"fcm_options": {"link": link}}
            if _http("POST", f"https://fcm.googleapis.com/v1/projects/{_sa()['project_id']}/messages:send", {"message": msg})[0] == 200:
                sent.add(tag)
        page = js.get("nextPageToken", "")
        if not page:
            return sent

def send_all(title, body, link, topic, clans=(), alt=()):
    """Send to every phone that chose this topic. Returns True when done (also when nobody is subscribed)."""
    if not enabled():
        return False
    sa = _sa(); pid = sa["project_id"]
    sent = dead = 0
    try:
        subs = subscribers()
        sleeping = quiet_hours()
    except Exception as e:
        print("  push: failed:", str(e)[:100])
        return False
    for name, tok, topics in subs:
        follow = any("clan:" + c.upper() in topics for c in clans if c)
        if topic and topics and topic not in topics and not follow and not any(a in topics for a in alt):
            continue
        if tok in sleeping and is_quiet(sleeping[tok]):
            continue
        msg = {"token": tok, "notification": {"title": title[:80], "body": body[:240]}}
        if link.startswith("https://"):
            msg["webpush"] = {"fcm_options": {"link": link}}
        st, js = _http("POST", f"https://fcm.googleapis.com/v1/projects/{pid}/messages:send", {"message": msg})
        if st == 200:
            sent += 1
        elif st in (400, 404) and any(x in json.dumps(js) for x in ("UNREGISTERED", "INVALID_ARGUMENT", "NOT_FOUND")):
            _http("DELETE", "https://firestore.googleapis.com/v1/" + name)      # the phone does not exist any more
            dead += 1
        else:
            print("  push: send failed, status", st)
    print(f"  push '{topic}': {sent} sent, {dead} removed")
    return True
