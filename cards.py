"""Channel messages as picture cards (HTML + CSS -> PNG with the Chrome that GitHub's ubuntu runner already has).

  clean(text)   removes the word "bot" from anything that is about to be posted (practice clans stay "practice clans")
  render(...)   -> PNG bytes, or None when it cannot draw (the caller then sends normal text, so nothing is lost)
  discord() / telegram() / whatsapp()  upload that PNG
Set CARDS=0 to go back to text messages. Preview on your PC:  python cards.py  -> card_preview.png
"""
import base64, datetime as dt, html, json, os, re, shutil, subprocess, tempfile, time, urllib.error, urllib.request, uuid

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
UA = "MSK-Tournaments/1.0"

# ------------------------------------------------------------ words
def clean(s):
    parts = re.split(r"(https?://\S+)", str(s or ""))          # links are never touched
    for i in range(0, len(parts), 2):
        t = re.sub(r"\bbot clans \(marked bot\) are practice clans that\b", "Practice clans", parts[i], flags=re.I)
        t = re.sub(r"\s*#BOT[0-9A-F]+\b", "", t)
        t = re.sub(r"\s*\((?:marked\s+)?bots?\)|\s*\(marked\s+bots?\)|,?\s*marked\s+BOT\b|\s*\[bots?\]", "", t, flags=re.I)
        t = re.sub(r"\bbot(\s+(?:clan|team)s?)\b", r"practice\1", t, flags=re.I)
        t = re.sub(r"\s*\bbots?\b", "", t, flags=re.I)
        t = re.sub(r"\bpractice practice\b", "practice", t, flags=re.I)
        parts[i] = re.sub(r"(^|[.!?]\s+)practice\b", r"\1Practice", t)
    return "".join(parts)

# ------------------------------------------------------------ picture
def _when(m):
    t = dt.datetime.fromtimestamp(int(m.group(1)), IST)
    s = m.group(2) or "f"
    if s == "t": return t.strftime("%I:%M %p IST").lstrip("0")
    if s == "D": return t.strftime("%d %B %Y")
    if s == "R": return t.strftime("%d %b")
    return t.strftime("%d %b %Y, %I:%M %p IST")

def _rich(line):
    """One message line -> safe HTML (Discord marks are turned into real styling)."""
    line = re.sub(r"<t:(\d+)(?::(\w))?>", _when, clean(line))
    line = re.sub(r"\\([\\*_~`|>])", "\\1", line)
    line = re.sub(r"https?://\S+", "", line).strip()           # links cannot be tapped in a picture: they go in the caption
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(line, quote=False))

def _src(u):
    if not u:
        return ""
    if u.startswith("https://"):
        return html.escape(u)
    if os.path.exists(u):
        ext = "jpeg" if u.lower().endswith((".jpg", ".jpeg")) else u.rsplit(".", 1)[-1].lower()
        return f"data:image/{ext};base64," + base64.b64encode(open(u, "rb").read()).decode()
    return ""

def emblem(text):
    """The site's own emblem for the competition named in the message."""
    t = text.lower()
    size = re.search(r"\b(50|40|30|25|20|15|10|5)\s*v", t)
    n = size.group(1) if size else ""
    if "world cup" in t: name = "wc15" if n == "15" else "wc"
    elif "knockout" in t: name = "ko15" if n == "15" else "ko30"
    elif "triseries" in t or "tri series" in t: name = "tri15" if n == "15" else "tri30"
    elif "four square" in t or "foursquare" in t: name = "four15" if n == "15" else "four30"
    elif "trophy" in t: name = "trophy"
    else: name = "cpl" + n
    return f"img/logo/{name}.png"

def _img(path, site):
    """The file when it is in this repository, else the same file on the website."""
    return _src(path) or (html.escape(site.rstrip("/") + "/" + path) if site.startswith("https://") else "")

PAGE = """<!doctype html><meta charset="utf-8"><style>
*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1080px;overflow:hidden;background:#0b1430;color:#eef2ff;
 font-family:Inter,'Segoe UI',Roboto,'Noto Sans','Noto Sans Tamil','Noto Color Emoji',sans-serif}
.card{position:absolute;inset:36px;border-radius:40px;border:3px solid @C;display:flex;flex-direction:column;overflow:hidden;
 background:radial-gradient(900px 500px at 85% -10%,@C33,transparent),linear-gradient(160deg,#17244d,#0d1738)}
header{display:flex;align-items:center;gap:22px;padding:36px 52px;border-bottom:2px solid #ffffff1c}
.bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.2}
.card>header,.card>main,.card>footer{position:relative}
header img{width:128px;height:128px;margin:-18px 0;object-fit:contain}
header span{font-size:34px;font-weight:800;letter-spacing:3px;color:@C}
main{flex:1;min-height:0;padding:40px 52px;display:flex;flex-direction:column;justify-content:center;overflow:hidden}
.badge{width:170px;height:170px;object-fit:contain;align-self:center;margin-bottom:28px;flex:none}
h1{font-size:1.6em;line-height:1.22;margin-bottom:.6em;text-align:center}
p{line-height:1.42;text-align:center;margin:.18em 0;overflow-wrap:anywhere}
b{color:@C}
footer{padding:26px 52px;font-size:28px;color:#9fb0dc;display:flex;justify-content:space-between;background:#00000033}
</style><div class="card">@BG<header>@LOGO<span>MSK TOURNAMENTS</span></header>
<main id="m">@BADGE<h1>@TITLE</h1>@BODY</main><footer><span>@SITE</span><span>@DATE</span></footer></div>
<script>var m=document.getElementById('m'),s=46;m.style.fontSize=s+'px';
while(m.scrollHeight>m.clientHeight&&s>18){m.style.fontSize=(--s)+'px'}</script>"""

def chrome():
    for n in (os.environ.get("CHROME_BIN"), "google-chrome", "chromium-browser", "chromium", "chrome"):
        if n and shutil.which(n):
            return shutil.which(n)
    return None

def render(title, lines, color=0xF2B93B, badge=None, logo=None, site=""):
    exe = chrome()
    if os.environ.get("CARDS") == "0" or not exe:
        return None
    body = "".join(f"<p>{h}</p>" for h in (_rich(x) for l in lines for x in str(l).split("\n")) if h)
    mark = _img(logo or emblem(str(title) + " " + " ".join(map(str, lines))), site)
    back = _img("img/og.jpg", site)
    fill = {"@BG": f'<img class="bg" src="{back}" onerror="this.remove()">' if back else "",
            "@C": "#%06x" % (color if color != 0x1B5FD6 and color != 0x2F5BD0 else 0x6F9BFF),
            "@LOGO": f'<img src="{mark}" onerror="this.remove()">' if mark else "",
            "@BADGE": f'<img class="badge" src="{_src(badge)}" onerror="this.remove()">' if _src(badge) else "",
            "@SITE": html.escape(re.sub(r"^https?://|/$", "", site or "")),
            "@DATE": dt.datetime.now(IST).strftime("%d %b %Y"),
            "@TITLE": _rich(title), "@BODY": body}
    page = re.sub("|".join(sorted(fill, key=len, reverse=True)), lambda m: fill[m.group(0)], PAGE)  # one pass: message text is never re-read
    try:
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "c.html"), os.path.join(d, "c.png")
            open(src, "w", encoding="utf-8").write(page)
            subprocess.run([exe, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--window-size=1080,1080",
                            "--virtual-time-budget=8000", f"--user-data-dir={d}/u", f"--screenshot={out}", "file://" + src],
                           check=True, capture_output=True, timeout=60)
            return open(out, "rb").read()
    except Exception as e:
        print("  card not drawn, sending text:", str(e)[:150])
        return None

# ------------------------------------------------------------ upload
def _multipart(url, fields, name, png):
    b = uuid.uuid4().hex
    body = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items())
    body += f'--{b}\r\nContent-Disposition: form-data; name="{name}"; filename="msk.png"\r\nContent-Type: image/png\r\n\r\n'.encode() + png + f"\r\n--{b}--\r\n".encode()
    return urllib.request.Request(url, data=body, method="POST", headers={"Content-Type": "multipart/form-data; boundary=" + b, "User-Agent": UA})

def _go(name, req, secret=""):
    for _ in range(3):
        try:
            urllib.request.urlopen(req, timeout=40).read()
            return True
        except urllib.error.HTTPError as e:
            why = e.read().decode(errors="replace")
            if e.code == 429:
                m = re.search(r'"retry_after":\s*([\d.]+)', why)
                time.sleep(min(float(m.group(1)) + 0.5 if m else 3, 30))
                continue
            print(f"  {name} picture failed:", e.code, why[:200].replace(secret or "\0", "***"))
            return False
        except Exception as e:
            print(f"  {name} picture failed:", str(e).replace(secret or "\0", "***"))
            return False
    return False

def discord(url, png, content="", extra=None):
    payload = {"username": "MSK Tournaments", "content": content[:1900], **(extra or {})}
    return _go("Discord", _multipart(url, {"payload_json": json.dumps(payload)}, "files[0]", png), url)

def telegram(tok, chat, png, caption=""):
    return _go("Telegram", _multipart(f"https://api.telegram.org/bot{tok}/sendPhoto", {"chat_id": chat, "caption": caption[:1000]}, "photo", png), tok)

def whatsapp(png, caption=""):
    """True = sent, False = failed, None = not set up."""
    tok, to = os.environ.get("WHAPI_TOKEN", "").strip(), os.environ.get("WHATSAPP_CHANNEL_ID", "").strip()
    if not (tok and to):
        return None
    body = {"to": to, "media": "data:image/png;base64," + base64.b64encode(png).decode(), "caption": caption}
    return _go("WhatsApp", urllib.request.Request("https://gate.whapi.cloud/messages/image", data=json.dumps(body).encode(), method="POST",
                                                   headers={"Content-Type": "application/json", "Authorization": "Bearer " + tok, "User-Agent": UA}), tok)

if __name__ == "__main__":
    p = render("⚔️ 30v30 · Semi-final", ["**Tamil Rockers  87★ (94.2%)**", "Night Raiders  82★ (90.1%)", "Winner: Tamil Rockers", "MVP: Siva_833 · 6★ in 2 attacks"])
    if p:
        open("card_preview.png", "wb").write(p)
    print("card_preview.png written" if p else "Chrome not found")
