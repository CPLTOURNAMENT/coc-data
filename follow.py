"""Telegram "follow a clan" bot. Standard library only. No server needed: it runs inside the sync workflow.

Fans open your bot in Telegram and send:
  /follow Tamil Rockers      (a clan name or a clan tag)      /unfollow Tamil Rockers      /unfollow all      /mine      /help
Every run (about every 15 minutes) this script reads the new messages, answers them, and keeps the list in subs.json.
notify.py then sends a private message to the followers when their clan has a result or a war window opens.
Needs only the secret TELEGRAM_BOT_TOKEN (the same bot as for the channel is fine).
Note: subs.json is part of your repository. It holds numeric Telegram chat ids, no names or phone numbers.
Usage:  python follow.py            (read messages and answer)
"""
import json, os, re, sys, urllib.error, urllib.request

SUBS = "subs.json"
MAX_FOLLOW = 5
UA = "TCPL-bot/1.0"
API = os.environ.get("TELEGRAM_API", "https://api.telegram.org")     # the variable is only for tests

def load():
    try:
        s = json.load(open(SUBS, encoding="utf-8"))
    except (OSError, ValueError):
        s = {}
    s.setdefault("offset", 0)
    s.setdefault("subs", {})
    return s

def save(s):
    json.dump(s, open(SUBS, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)

def tg(method, payload=None, token=None):
    token = token or os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    req = urllib.request.Request(f"{API}/bot{token}/{method}", data=json.dumps(payload or {}).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": UA}, method="POST")
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)

def clans(D):
    out = {}
    for t in D["tournaments"]:
        for x in t["teams"]:
            tag = (x.get("tag") or "").upper()
            if tag and tag not in out:
                out[tag] = dict(name=x["name"], sizes=[])
            if tag:
                out[tag]["sizes"].append(f"{t['size']}v{t['size']}")
    return out

def find(D, q):
    q = q.strip()
    allc = clans(D)
    tag = "#" + q.lstrip("#").upper().replace("O", "0")
    if tag in allc:
        return [tag]
    ql = q.lower()
    exact = [k for k, v in allc.items() if v["name"].lower() == ql]
    return exact or [k for k, v in allc.items() if ql and ql in v["name"].lower()]

def label(D, tag):
    c = clans(D).get(tag)
    return f"{c['name']} ({', '.join(c['sizes'])})" if c else tag

HELP = ("MSK Tournaments bot\n"
        "/follow <clan name or tag> : get a message when that clan has a result or a war window opens\n"
        "/unfollow <clan name or tag> (or: /unfollow all)\n"
        "/mine : the clans you follow\n"
        f"You can follow up to {MAX_FOLLOW} clans. Answers can take up to 15 minutes.")

def answer(D, rec, text):
    parts = text.strip().split(None, 1)
    cmd = parts[0].split("@")[0].lower() if parts else ""
    arg = parts[1] if len(parts) > 1 else ""
    tags = rec["tags"]
    if cmd in ("/start", "/help"):
        return HELP
    if cmd == "/mine":
        return "You follow:\n" + "\n".join("• " + label(D, t) for t in tags) if tags else "You do not follow any clan yet. Send /follow and a clan name."
    if cmd == "/follow":
        if not arg:
            return "Send the clan name or tag, for example /follow Tamil Rockers"
        hit = find(D, arg)
        if not hit:
            return "No clan found with that name or tag."
        if len(hit) > 1:
            return "More than one clan matches. Send the tag of the one you want:\n" + "\n".join(f"• {label(D, t)}  {t}" for t in hit[:6])
        if hit[0] in tags:
            return f"You already follow {label(D, hit[0])}."
        if len(tags) >= MAX_FOLLOW:
            return f"You can follow up to {MAX_FOLLOW} clans. Use /unfollow first."
        tags.append(hit[0])
        return f"✅ Following {label(D, hit[0])}. I will message you about its results and war windows."
    if cmd == "/unfollow":
        if arg.strip().lower() == "all":
            tags.clear()
            return "You do not follow any clan now."
        hit = [t for t in find(D, arg) if t in tags] if arg else []
        if not hit:
            return "You do not follow a clan like that. Send /mine to see your list."
        tags.remove(hit[0])
        return f"Stopped following {label(D, hit[0])}."
    return "I did not understand that. " + HELP

def poll(D):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("TELEGRAM_BOT_TOKEN not set: follow bot skipped")
        return False
    S = load()
    try:
        upd = tg("getUpdates", dict(offset=S["offset"], timeout=0, allowed_updates=["message"]), token).get("result", [])
    except Exception as e:
        print("  getUpdates failed:", str(e).replace(token, "***"))
        return False
    changed = False
    for u in upd:
        S["offset"] = max(S["offset"], u["update_id"] + 1); changed = True
        m = u.get("message") or {}
        if (m.get("chat") or {}).get("type") != "private" or not m.get("text", "").startswith("/"):
            continue
        cid = str(m["chat"]["id"])
        rec = S["subs"].setdefault(cid, dict(tags=[]))
        try:
            tg("sendMessage", dict(chat_id=cid, text=answer(D, rec, m["text"])), token)
        except Exception as e:
            print("  reply failed:", str(e).replace(token, "***"))
        if not rec["tags"]:
            S["subs"].pop(cid, None)
    if changed:
        save(S)
    print(f"follow bot: {len(upd)} message(s), {len(S['subs'])} follower(s)")
    return changed

def dm(tags, text):
    """Send text to everybody who follows one of the clan tags. Returns how many were sent."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        return 0
    S, n, drop = load(), 0, []
    want = {t.upper() for t in tags if t}
    for cid, rec in S["subs"].items():
        if want & set(rec["tags"]):
            try:
                tg("sendMessage", dict(chat_id=cid, text=text, disable_web_page_preview=True), token); n += 1
            except urllib.error.HTTPError as e:
                if e.code in (400, 403):         # the person blocked the bot
                    drop.append(cid)
            except Exception as e:
                print("  dm failed:", str(e).replace(token, "***"))
    if drop:
        for c in drop:
            S["subs"].pop(c, None)
        save(S)
    return n

if __name__ == "__main__":
    poll(json.load(open("data.json", encoding="utf-8")))
