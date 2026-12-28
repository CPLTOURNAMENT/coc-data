#!/usr/bin/env python3
"""Tournament alerts for the #tournament-updates Discord channel (run by .github/workflows/discord.yml).

  1. New clan registers   -> a Discord embed: Clan Name, Tag, Format (e.g. 30v30) and the Clash of Clans badge as thumbnail.
                             CPL      = a new document in Firestore `entries` (an approved registration)
                             Internal = a new document in Firestore `internalTours`
  2. Date alerts (UTC)  -> 11th 12:00: registration closed + tournaments started, 12th 12:00: CPL and Internal 5v5 registration open.
  3. --test [all|registration|internal|d11|d12]  -> sends sample embeds so you can check the text and the pictures.

Only PNG/JPG pictures are used (Discord does not draw SVG). Standard library only; `google-auth` is optional (lets the job read
Firestore even when the rules are closed).

Secrets / variables (GitHub > Settings > Secrets and variables > Actions):
  DISCORD_TOURNAMENT_WEBHOOK_URL   webhook of #tournament-updates (Edit channel > Integrations > Webhooks)   [required]
  FIREBASE_SERVICE_ACCOUNT         optional, same secret the other jobs use
  COC_API_TOKEN                    optional, to read the clan name and badge from the game (else directory.json is used)
  SITE_URL                         optional, else siteUrl from config.js
  DISCORD_INCLUDE_EVENTS=1         optional, also announce World Cup / Knockout / Triseries / Four Squares registrations
State (what was already posted) is kept in discord_state.json, so nothing is posted twice.
"""
import datetime as dt, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

STATE = "discord_state.json"

import cards, channels
UA = "MSK-discord-alerts/1.0"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
GOLD, BLUE, GREEN = 0xF2B93B, 0x2F5BD0, 0x2ECC71
MAX_PER_RUN = 10
COC = os.environ.get("COC_API_BASE", "https://cocproxy.royaleapi.dev/v1")

EVENTS = {9030: ("World Cup 30v30", "wc"), 9038: ("Mini World Cup 15v15", "wc15"), 9032: ("Knockout 30v30", "ko30"),
          9033: ("Knockout 15v15", "ko15"), 9035: ("Triseries 30v30", "tri30"), 9034: ("Triseries 15v15", "tri15"),
          9037: ("Four Squares 30v30", "four30"), 9036: ("Four Squares 15v15", "four15")}

SCHEDULE = {   # UTC day of month (the message goes out at 12:00 UTC or later that day) -> (title, exact text, colour, banner candidates, author icon candidates)
    11: ("Registration CLOSED - tournaments have STARTED",
         "Registration is now CLOSED (11th, 12:00 UTC). CPL, MSK Trophy & Internal 5v5 Tournaments have officially STARTED! View live brackets on the website. Registration opens again on the 12th at 12:00 UTC.",
         GREEN, ["img/logo/trophy.png", "img/logo/cpl.png"], ["img/logo/cpl.png"]),
    12: ("Registration is OPEN (CPL and Internal 5v5)",
         "Registration for next month's CPL and Internal 5v5 is now OPEN! It stays open until the 11th at 12:00 UTC. (Academy: apply any time, an admin approves.)",
         GOLD, ["img/logo/cpl.png"], ["img/ui/internal.png", "img/logo/cpl.png"]),
}


# ---------------------------------------------------------------- helpers
def now_utc():
    return dt.datetime.now(dt.timezone.utc)


def iso(t=None):
    return (t or now_utc()).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def read(path, default=""):
    try:
        return open(path, encoding="utf-8").read()
    except OSError:
        return default


def site_url():
    u = os.environ.get("SITE_URL", "").strip().rstrip("/")
    if u:
        return u
    m = re.search(r'siteUrl:\s*"([^"]*)"', read("config.js"))
    return m.group(1).strip().rstrip("/") if m else ""


def asset(*cands):
    """Public URL of the first picture that exists in the repo. Only PNG/JPG: Discord does not render SVG."""
    base = site_url()
    for c in cands:
        if base and c.lower().endswith((".png", ".jpg", ".jpeg")) and os.path.exists(c):
            return f"{base}/{c}"
    return None


def picture_ok(url):
    return bool(url) and url.startswith("https://") and url.split("?")[0].lower().endswith((".png", ".jpg", ".jpeg"))


def norm_tag(t):
    t = str(t or "").strip().upper().replace("O", "0")
    return "#" + t.lstrip("#") if t else ""


def webhook():
    return os.environ.get("DISCORD_TOURNAMENT_WEBHOOK_URL", "").strip()


def embed(title, desc="", color=GOLD, fields=None, author="", author_icon=None, thumb=None, banner=None, url=None):
    e = {"title": title[:250], "color": color, "timestamp": iso(), "footer": {"text": "MSK Tournaments"}}
    if desc:
        e["description"] = desc[:3800]
    if url:
        e["url"] = url
    if author:
        e["author"] = {"name": author[:250]}
        if picture_ok(author_icon):
            e["author"]["icon_url"] = author_icon
    if picture_ok(thumb):
        e["thumbnail"] = {"url": thumb}
    if picture_ok(banner):
        e["image"] = {"url": banner}
    if fields:
        e["fields"] = [{"name": n[:250], "value": (str(v) or "-")[:1000], "inline": True} for n, v in fields]
    return e


def post_card(url, e, content):
    """One embed as one picture. False = could not, so the normal text embed is used."""
    lines = [e.get("description", "")] + [f"{x['name']}: {x['value']}" for x in e.get("fields", [])]
    png = cards.render(e.get("title", ""), lines, e.get("color", GOLD), (e.get("thumbnail") or {}).get("url"), site=site_url())
    link = e.get("url", "")
    if not png or not cards.discord(url, png, "\n".join(x for x in (cards.clean(content), f"<{link}>" if link else "") if x)):
        return False
    if not e.get("title", "").startswith("TEST"):        # TEST samples stay on Discord
        tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), os.environ.get("TELEGRAM_CHAT_ID", "").strip()
        if tok and chat:
            cards.telegram(tok, chat, png, link)
        cards.whatsapp(png, link)
    return True


def text_only(e):
    """The same embed with the unwanted words removed (used when a picture cannot be drawn)."""
    if isinstance(e, dict):
        return {k: (v if k.endswith("url") else text_only(v)) for k, v in e.items()}
    if isinstance(e, list):
        return [text_only(v) for v in e]
    return cards.clean(e) if isinstance(e, str) else e


def forward_text(embeds):
    for e in embeds:
        if e.get("title", "").startswith("TEST"):
            continue
        lines = [e.get("title", ""), e.get("description", "").replace("**", "")]
        lines += [f"{x['name']}: {x['value']}" for x in e.get("fields", [])] + [e.get("url", "")]
        text = "\n".join(x for x in lines if x)
        channels.telegram(text)
        channels.whatsapp(text)


def post(embeds, content=""):
    """Send to the webhook (waits and retries when Discord says slow down). Returns True when it was delivered."""
    url = webhook()
    if not url:
        return False
    embeds = list(embeds)
    while embeds and post_card(url, embeds[0], content):
        embeds, content = embeds[1:], ""
        time.sleep(1.2)
    if not embeds:
        return True
    embeds, content = text_only(embeds), cards.clean(content)
    body = {"username": "MSK Tournaments", "embeds": embeds}
    av = asset("img/logo/cpl.png")
    if av:
        body["avatar_url"] = av
    if content:
        body["content"] = content[:1900]
    for attempt in range(4):
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": UA})
        try:
            urllib.request.urlopen(req, timeout=25).read()
            forward_text(embeds)
            return True
        except urllib.error.HTTPError as e:
            if e.code == 429:
                try:
                    wait = float(json.loads(e.read()).get("retry_after", 2))
                except Exception:
                    wait = 2.0
                time.sleep(min(wait + 0.5, 30))
                continue
            print("  Discord HTTP", e.code, e.read()[:200])
            return False
        except Exception as e:  # network
            print("  Discord failed:", e)
            time.sleep(2)
    return False


# ---------------------------------------------------------------- clan info (name + badge)
_dir = {}


def directory():
    if not _dir:
        try:
            d = json.loads(read("directory.json", "{}"))
            items = d if isinstance(d, list) else (d.get("clans") or list(d.values()))
            for c in items:
                if isinstance(c, dict) and c.get("t"):
                    _dir[norm_tag(c["t"])] = c
        except ValueError:
            pass
    return _dir


def clan_info(tag):
    """-> (name, badge PNG url or None). Game API first, then directory.json."""
    tag = norm_tag(tag)
    token = os.environ.get("COC_API_TOKEN", "")
    name, badge = "", None
    if token and tag:
        try:
            req = urllib.request.Request(COC + "/clans/" + urllib.parse.quote(tag), headers={"Authorization": "Bearer " + token})
            j = json.load(urllib.request.urlopen(req, timeout=25))
            name = j.get("name", "")
            b = j.get("badgeUrls") or {}
            badge = b.get("large") or b.get("medium") or b.get("small")
        except Exception as e:
            print("  clan lookup skipped", tag, e)
    c = directory().get(tag) or {}
    name = name or c.get("n", "")
    if not picture_ok(badge):
        b = str(c.get("b", ""))
        badge = b if picture_ok(b) else (asset(b) if b and not b.startswith("http") else None)
    return name or "Unknown clan", (badge if picture_ok(badge) else None)


# ---------------------------------------------------------------- embeds
def emb_cpl(tag, size, name=None, badge=None, test=False):
    if name is None:
        name, badge = clan_info(tag)
    fmt = f"{int(size)}v{int(size)}"
    p = "TEST - " if test else ""
    return embed(f"{p}New clan registered for CPL", color=GOLD,
                 desc=f"**{name}** has joined the Clan Premier League.",
                 fields=[("Clan Name", name), ("Tag", norm_tag(tag)), ("Format", fmt)],
                 author="MSK - Clan Premier League", author_icon=asset("img/logo/cpl.png"),
                 thumb=badge, banner=asset(f"img/logo/cpl{int(size)}.png", "img/logo/cpl.png"), url=site_url() or None)


def emb_event(tag, size, name=None, badge=None):
    label, logo = EVENTS.get(int(size), ("MSK Trophy event", "trophy"))
    if name is None:
        name, badge = clan_info(tag)
    return embed(f"New clan registered for {label}", color=GOLD, desc=f"**{name}** has joined **{label}**.",
                 fields=[("Clan Name", name), ("Tag", norm_tag(tag)), ("Format", label.split()[-1])],
                 author="MSK Trophy", author_icon=asset("img/logo/trophy.png"), thumb=badge,
                 banner=asset(f"img/logo/{logo}.png", "img/logo/trophy.png"), url=site_url() or None)


def emb_internal(tag, fmt, teams=None, tname="", name=None, badge=None, test=False):
    if name is None:
        name, badge = clan_info(tag)
    f = [("Clan Name", name), ("Tag", norm_tag(tag)), ("Format", fmt or "5v5")]
    if teams:
        f.append(("Teams", teams))
    if tname:
        f.append(("Tournament", tname))
    p = "TEST - " if test else ""
    return embed(f"{p}New clan registered for Internal 5v5", color=BLUE, desc=f"**{name}** opened an Internal 5v5 tournament.",
                 fields=f, author="MSK - Internal 5v5", author_icon=asset("img/ui/internal.png", "img/logo/cpl.png"),
                 thumb=badge, banner=asset("img/ui/internal.png", "img/logo/cpl.png"), url=site_url() or None)


def emb_schedule(day, test=False):
    title, text, color, banners, icons = SCHEDULE[day]
    return embed(("TEST - " if test else "") + title, desc=text, color=color, author="MSK Tournaments",
                 author_icon=asset(*icons), banner=asset(*banners), url=site_url() or None)


# ---------------------------------------------------------------- Firestore (read only)
def project_id():
    m = re.search(r'projectId:\s*"([^"]+)"', read("config.js"))
    return m.group(1) if m else ""


def fs_token():
    raw = os.environ.get("FIREBASE_SERVICE_ACCOUNT", "").strip()
    if not raw:
        return None
    try:
        from google.oauth2 import service_account
        from google.auth.transport.requests import Request
        c = service_account.Credentials.from_service_account_info(json.loads(raw), scopes=["https://www.googleapis.com/auth/datastore"])
        c.refresh(Request())
        return c.token
    except Exception as e:
        print("  Firestore service account not used:", e)
        return None


def fv(v):
    k, x = next(iter(v.items()))
    if k == "integerValue":
        return int(x)
    if k == "doubleValue":
        return float(x)
    if k == "mapValue":
        return {a: fv(b) for a, b in (x.get("fields") or {}).items()}
    if k == "arrayValue":
        return [fv(i) for i in x.get("values", [])]
    if k == "nullValue":
        return None
    return x   # string, boolean, timestamp (ISO text)


def fs_list(coll, token):
    """All documents of a collection -> list of dicts with _id. Returns None when it could not be read."""
    pid, out, page = project_id(), [], ""
    if not pid:
        return None
    while True:
        url = f"https://firestore.googleapis.com/v1/projects/{pid}/databases/(default)/documents/{coll}?pageSize=300" + (f"&pageToken={page}" if page else "")
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token} if token else {})
        try:
            j = json.load(urllib.request.urlopen(req, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return out
            print(f"  Firestore {coll}: HTTP {e.code}")
            return None
        except Exception as e:
            print(f"  Firestore {coll}:", e)
            return None
        for d in j.get("documents", []):
            f = {k: fv(v) for k, v in (d.get("fields") or {}).items()}
            f["_id"] = d["name"].split("/")[-1]
            f["_t"] = d.get("createTime", "")
            out.append(f)
        page = j.get("nextPageToken", "")
        if not page:
            return out


# ---------------------------------------------------------------- state
def load_state():
    try:
        return json.loads(read(STATE, "{}")) or {}
    except ValueError:
        return {}


def save_state(s):
    s["sched"] = dict(sorted((s.get("sched") or {}).items())[-24:])
    s["seen"] = sorted(set(s.get("seen", [])))
    open(STATE, "w", encoding="utf-8").write(json.dumps(s, indent=1, sort_keys=True) + "\n")


def keys_and_embeds(entries, internals, include_events):
    """-> list of (state key, builder) for every registration document, oldest first."""
    rows = []
    for d in entries or []:
        size = d.get("size")
        if not isinstance(size, int):
            continue
        key = "entry:" + d["_id"]
        if size > 9000:
            if include_events:
                rows.append((d["_t"], key, lambda d=d, size=size: emb_event(d.get("tag") or "#" + d["_id"], size)))
        else:
            rows.append((d["_t"], key, lambda d=d, size=size: emb_cpl(d.get("tag") or "#" + d["_id"], size)))
    for d in internals or []:
        key = "internal:" + d["_id"]
        rows.append((d["_t"], key, lambda d=d: emb_internal(d.get("clanTag", ""), str(d.get("format") or "5v5"), d.get("teamCount"), str(d.get("name") or ""))))
    rows.sort(key=lambda r: r[0])
    return [(k, b) for _, k, b in rows]


def check_registrations(state, dry=False):
    token = fs_token()
    entries, internals = fs_list("entries", token), fs_list("internalTours", token)
    if entries is None and internals is None:
        print("Registrations: Firestore could not be read, nothing done.")
        return False
    rows = keys_and_embeds(entries, internals, os.environ.get("DISCORD_INCLUDE_EVENTS") == "1")
    seen = set(state.get("seen", []))
    if "baseline" not in state:       # first run: remember what exists, do not announce old clans
        state["baseline"] = iso()
        state["seen"] = sorted(seen | {k for k, _ in rows})
        print(f"Registrations: first run, {len(rows)} existing registrations marked as already posted.")
        return True
    new = [(k, b) for k, b in rows if k not in seen]
    print(f"Registrations: {len(new)} new.")
    changed = False
    for k, build in new[:MAX_PER_RUN]:
        e = build()
        if dry:
            print(json.dumps(e, indent=1))
            continue
        if post([e]):
            seen.add(k)
            changed = True
            time.sleep(1.2)
        else:
            print("  not delivered, will retry next run:", k)
    state["seen"] = sorted(seen)
    return changed


def check_schedule(state, dry=False, today=None):
    t = today or now_utc()                                   # UTC: the registration window changes at 12:00 UTC on the 11th (closes) and on the 12th (opens)
    day, key = t.day, t.strftime("%Y-%m-%d")
    if day not in SCHEDULE or t.hour < 12:
        return False
    done = state.setdefault("sched", {})
    if key in done:
        return False
    e = emb_schedule(day)
    print(f"Schedule: {key} UTC, posting the day-{day} message.")
    if dry:
        print(json.dumps(e, indent=1))
        return False
    if post([e]):
        done[key] = iso()
        return True
    print("  not delivered, will retry next run")
    return False


def send_test(kind):
    kind = (kind or "all").lower()
    name, badge = "Sample Clan", None
    for tag, c in directory().items():
        if picture_ok(str(c.get("b", ""))):
            name, badge = c.get("n", name), c["b"]
            sample = tag
            break
    else:
        sample = "#2PP"
    es = []
    if kind in ("all", "registration"):
        es.append(emb_cpl(sample, 30, name, badge, test=True))
    if kind in ("all", "internal"):
        es.append(emb_internal(sample, "5v5", 4, "Sample tournament", name, badge, test=True))
    for d in (11, 12):
        if kind in ("all", f"d{d}"):
            es.append(emb_schedule(d, test=True))
    if not es:
        print("Unknown test kind:", kind)
        return 1
    if not webhook():
        print("DISCORD_TOURNAMENT_WEBHOOK_URL is not set.")
        return 1
    ok = all(post(es[i:i + 4], "Test from the MSK admin panel (sample data)" if i == 0 else "") for i in range(0, len(es), 4))
    print("Test sent." if ok else "Test failed.")
    return 0 if ok else 1


def main(argv):
    dry = "--dry" in argv
    if "--test" in argv:
        i = argv.index("--test")
        return send_test(argv[i + 1] if len(argv) > i + 1 and not argv[i + 1].startswith("--") else os.environ.get("TEST_KIND", "all"))
    if not webhook() and not dry:
        print("DISCORD_TOURNAMENT_WEBHOOK_URL is not set. Nothing sent, nothing marked as posted.")
        return 0
    state = load_state()
    before = json.dumps(state, sort_keys=True)
    check_registrations(state, dry)
    check_schedule(state, dry)
    if not dry and json.dumps(state, sort_keys=True) != before:
        save_state(state)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
