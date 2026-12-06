"""Tiny Discord helper shared by clangames_sync.py and warbot_sync.py (standard library only)."""
import json, os, urllib.request

def discord(url, content="", title="", desc="", color=0x1B5FD6):
    url = (url or os.environ.get("DISCORD_WEBHOOK_URL", "")).strip()
    if not url:
        return False
    body = {"content": content[:1900], "embeds": [{"title": title[:250], "description": desc[:3800], "color": color}]}
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "tcpl-bot"})
    try:
        urllib.request.urlopen(req, timeout=25).read()
        return True
    except Exception as e:
        print("  Discord failed:", e)
        return False
