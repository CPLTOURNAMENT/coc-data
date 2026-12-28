"""WhatsApp Channel and Telegram senders. Standard library only.
  TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID   bot from @BotFather (admin of the channel), chat like @yourchannel
  WHAPI_TOKEN, WHATSAPP_CHANNEL_ID       token from whapi.cloud, channel id like 1203...@newsletter
Run "python channels.py" to send one test message to every channel that is set up."""
import json, os, sys, urllib.request
import cards

def env(k):
    return os.environ.get(k, "").strip()

def _post(name, url, payload, headers=None, secret=""):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "tcpl-bot", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=25):
            return True
    except Exception as e:
        if hasattr(e, "read"):                       # the service's own reason, e.g. "Forbidden: ..."
            e = f"{e} {e.read().decode(errors='replace')[:300]}"
        print(f"  {name} failed:", str(e).replace(secret, "***") if secret else e)
        return False

def whatsapp(text):
    """True = sent, False = failed, None = not set up."""
    tok, to = env("WHAPI_TOKEN"), env("WHATSAPP_CHANNEL_ID")
    if not (tok and to):
        return None
    return _post("WhatsApp", "https://gate.whapi.cloud/messages/text", {"to": to, "body": text},
                 {"Authorization": "Bearer " + tok}, tok)

def telegram(text):
    tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        return None
    return _post("Telegram", f"https://api.telegram.org/bot{tok}/sendMessage", {"chat_id": chat, "text": text}, secret=tok)

def discord(text):
    url = env("DISCORD_WEBHOOK_URL")
    if not url:
        return None
    return _post("Discord", url, {"content": text[:1900]}, secret=url)

if __name__ == "__main__":
    text = "Test message: MSK Tournaments channel connected."
    png = cards.render("Channel connected", [text])
    if png:
        d, tok, chat = env("DISCORD_WEBHOOK_URL"), env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
        results = {"Discord": cards.discord(d, png) if d else None,
                   "Telegram": cards.telegram(tok, chat, png) if tok and chat else None, "WhatsApp": cards.whatsapp(png)}
    else:
        results = {n: f(text) for n, f in (("Discord", discord), ("Telegram", telegram), ("WhatsApp", whatsapp))}
    for n, r in results.items():
        print(n, "- not set up" if r is None else "- sent" if r else "- FAILED")
    sys.exit(1 if False in results.values() or all(r is None for r in results.values()) else 0)
