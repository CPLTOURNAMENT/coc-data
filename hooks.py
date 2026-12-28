"""Tiny Discord helper shared by clangames_sync.py and warbot_sync.py (standard library only)."""
import json, os, urllib.request
import cards

def discord(url, content="", title="", desc="", color=0x1B5FD6):
    url = (url or os.environ.get("DISCORD_WEBHOOK_URL", "")).strip()
    if not url:
        return False
    content, title, desc = cards.clean(content), cards.clean(title), cards.clean(desc)
    if "<@" not in desc:                       # a tag (@member) only works in text, so those messages stay text
        png = cards.render(title, [desc], color)
        if png and cards.discord(url, png, content):
            return True
    body = {"username": "MSK Tournaments", "content": content[:1900], "embeds": [{"title": title[:250], "description": desc[:3800], "color": color}]}
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "tcpl-bot"})
    try:
        urllib.request.urlopen(req, timeout=25).read()
        return True
    except Exception as e:
        print("  Discord failed:", e)
        return False
