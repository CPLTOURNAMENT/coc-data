"""Copies the clan profiles that the captains wrote in Clan HQ (Firebase collection clanProfiles) into clanprofiles.json,
so the site shows them without reading Firebase for every visitor. Standard library only, no secret (the profiles are public).
Everything is cleaned again here: text is shortened, and a link is kept only when it is https and from Discord, WhatsApp or Telegram.
Needs firebase.projectId in config.js. Usage:  python clanprofiles_sync.py"""
import json, os, re, urllib.parse, urllib.request

OUT = "clanprofiles.json"
HOSTS = ("discord.gg", "discord.com", "chat.whatsapp.com", "whatsapp.com", "wa.me", "t.me", "telegram.me")

def project():
    try:
        mt = re.search(r'projectId:\s*"([^"]+)"', open("config.js", encoding="utf-8").read())
        return mt.group(1) if mt else ""
    except OSError:
        return ""

def link(v):
    v = (v or "").strip()
    try:
        u = urllib.parse.urlparse(v)
    except ValueError:
        return ""
    host = (u.hostname or "").lower()
    return v[:200] if u.scheme == "https" and any(host == h or host.endswith("." + h) for h in HOSTS) else ""

def text(v, n):
    return re.sub(r"\s+", " ", (v or "")).strip()[:n]

def main():
    pid = project()
    if not pid:
        print("clan profiles: no firebase.projectId, skipped")
        return
    base = os.environ.get("FIRESTORE_BASE", "https://firestore.googleapis.com")      # the variable is only for tests
    url = f"{base}/v1/projects/{pid}/databases/(default)/documents/clanProfiles?pageSize=300"
    profiles, token = {}, ""
    try:
        while True:
            r = json.load(urllib.request.urlopen(urllib.request.Request(url + (f"&pageToken={token}" if token else ""), headers={"User-Agent": "msk-profiles"}), timeout=30))
            for d in r.get("documents", []):
                key = d["name"].rsplit("/", 1)[-1].upper()
                f = {k: (v.get("stringValue") if "stringValue" in v else v.get("booleanValue")) for k, v in d.get("fields", {}).items()}
                if not re.fullmatch(r"[0289PYLQGRJCUV]{3,12}", key):
                    continue
                p = dict(about=text(f.get("about"), 300), discord=link(f.get("discord")), whatsapp=link(f.get("whatsapp")), telegram=link(f.get("telegram")),
                         looking=bool(f.get("looking")), need=text(f.get("need"), 120))
                if p["about"] or p["discord"] or p["whatsapp"] or p["telegram"] or p["looking"]:
                    profiles["#" + key] = p
            token = r.get("nextPageToken", "")
            if not token:
                break
    except Exception as e:
        print("clan profiles: could not read Firebase:", str(e)[:100])
        return
    try:
        old = json.load(open(OUT, encoding="utf-8")).get("profiles")
    except (OSError, ValueError):
        old = None
    if old != profiles:
        json.dump(dict(profiles=profiles), open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"clan profiles: {len(profiles)} ({'changed' if old != profiles else 'same'})")

if __name__ == "__main__":
    main()
