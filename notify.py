"""Post every newly finished war to Discord, Telegram and/or any webhook. Standard library only.

Secrets (GitHub repository > Settings > Secrets and variables > Actions). Set only the ones you use:
  DISCORD_WEBHOOK_URL    Discord channel > Edit channel > Integrations > Webhooks > New webhook > Copy URL
  TELEGRAM_BOT_TOKEN     from @BotFather
  TELEGRAM_CHAT_ID       your channel like @tcpl_results (add the bot as an admin of the channel), or a group id
  WEBHOOK_URL            any other service (Make, Zapier, n8n ...). It receives JSON: {"title", "text", "url"}
  SITE_URL               optional (a variable or secret). Otherwise siteUrl from config.js is used.
Wars already posted are listed in notified.json, so nothing is posted twice. Without any secret nothing is sent,
but the wars are still marked as posted, so turning a channel on later does not flood it with old results.
Usage:  python notify.py --weekly  (the Monday "Week in review", used by weekly.yml)
        python notify.py           (normal run, used by the sync workflow)
        python notify.py --dry     (print the messages, send nothing, change nothing)
"""
import html, json, os, re, sys, time, urllib.request, datetime
import cards
import channels
import evtours
import push
try:
    import follow                       # Telegram "follow a clan" bot (follow.py)
except Exception:                       # pragma: no cover
    follow = None

DATA, SEEN = "data.json", "notified.json"
UA = "TCPL-bot/1.0 (+https://github.com)"
MAX_PER_RUN = 12

def tl(t):
    return t.get("label") or f"{t['size']}v{t['size']}"

def finished(m):
    return m.get("state") == "warEnded" or m.get("source") == "manual"

def winner(m):
    if m.get("ff") in ("a", "b"):
        return "b" if m["ff"] == "a" else "a"
    if m["aStars"] != m["bStars"]:
        return "a" if m["aStars"] > m["bStars"] else "b"
    ap, bp = m.get("aPct") or 0, m.get("bPct") or 0
    return "a" if ap > bp else "b" if bp > ap else "d"

def uid(t, m):
    return f"{t['id']}|{m.get('id', '')}|{m.get('startTime', '')}|{m['a']}|{m['b']}"

def site_url():
    u = os.environ.get("SITE_URL", "").strip().rstrip("/")
    if u:
        return u
    try:
        mt = re.search(r'siteUrl:\s*"([^"]*)"', open("config.js", encoding="utf-8").read())
        return mt.group(1).strip().rstrip("/") if mt else ""
    except OSError:
        return ""

def war_mvp(m):
    best = None
    for side in "ab":
        for p in (m.get("pl") or {}).get(side, []):
            st = sum(x[0] for x in p["a"]); th = sum(1 for x in p["a"] if x[0] == 3); pc = sum(x[1] for x in p["a"])
            if not best or (st, th, pc) > (best[1], best[2], best[3]):
                best = (p["n"], st, th, pc, len(p["a"]), m[side])
    return best if best and best[1] > 0 else None

WC_IDS = ("wc", "wc15")
CPL_IDS = ("cpl30", "cpl15")

def wc_alt(t):
    """Phones that chose the topic "wc" get every World Cup message."""
    if t.get("id") in CPL_IDS:
        return ("cpl",)                      # the bell on cpl.html
    return ("wc",) if t.get("id") in WC_IDS else ()

def wc_link(t, url):
    """World Cup messages open the World Cup page."""
    page = "/worldcup.html" if t.get("id") in WC_IDS else "/cpl.html" if t.get("id") in CPL_IDS else ""
    return url.rstrip("/") + page if url and page else url

def build(t, m, url):
    url = wc_link(t, url)
    size = tl(t)
    w = winner(m)
    if t.get("isEvent"):
        stage = t.get("stage_names", {}).get(m["stage"], m["stage"])
    elif m["stage"] == "league":
        f = next((x for x in t.get("fixtures", []) if {x["a"], x["b"]} == {m["a"], m["b"]}), None)
        stage = "League" + (f" · Round {f['round']}" if f else "")
    else:
        stage = {"SF": "Semi-final", "F": "Final", "extra": "Extra war"}.get(m["stage"], m["stage"])
    final = m["stage"] in ("F", "f") and (not t.get("isEvent") or t["id"].startswith("ko") or m["stage"] == "f")
    icon = "🏆" if final else "⚔️"
    title = f"{icon} {size} · {stage}"
    pa, pb = m.get("aPct"), m.get("bPct")
    fa = f" ({pa:.1f}%)" if pa is not None else ""
    fb = f" ({pb:.1f}%)" if pb is not None else ""
    lines = [("a", f"{m['a']}  {m['aStars']}★{fa}"), ("b", f"{m['b']}  {m['bStars']}★{fb}")]
    result = "Draw" if w == "d" else f"Winner: {m[w]}"
    mv = war_mvp(m)
    mvp = f"MVP: {mv[0]} ({mv[5]}) · {mv[1]}★ in {mv[4]} attack{'s' if mv[4] != 1 else ''}" if mv else ""
    champ = f"🏆 {m[w]} are the {size} champions!" if final and w != "d" else ""
    plain = "\n".join([title] + [x[1] for x in lines] + [result] + ([mvp] if mvp else []) + ([champ] if champ else []) + ([url] if url else []))
    return dict(title=title, lines=lines, result=result, mvp=mvp, champ=champ, w=w, url=url, plain=plain, topic="results", clans=[next((x.get("tag", "") for x in t["teams"] if x["name"] == m[k]), "") for k in ("a", "b")], alt=wc_alt(t))

def post(url, payload, headers=None):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.status

def md(s):
    return re.sub(r"([\\*_~`|>])", r"\\\1", str(s))

def send(msg):
    msg = dict(msg, title=cards.clean(msg["title"]), lines=[(k, cards.clean(x)) for k, x in msg["lines"]],
               **{k: cards.clean(msg[k]) for k in ("result", "mvp", "champ", "plain")})
    admin = msg.get("topic") == "admin"
    png = None
    if not admin:
        lines = [f"**{x}**" if msg["w"] == k else x for k, x in msg["lines"]] + [msg["result"], msg["mvp"], msg["champ"]]
        png = cards.render(msg["title"], lines, 0xFFD66B if msg["champ"] else 0x1B5FD6, site=site_url())
    ok, tried = False, False
    d = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if d:
        tried = True
        desc = "\n".join(f"**{md(x[1])}**" if msg["w"] == x[0] else md(x[1]) for x in msg["lines"])
        desc += "\n" + msg["result"] + (f"\n{md(msg['mvp'])}" if msg["mvp"] else "") + (f"\n{msg['champ']}" if msg["champ"] else "")
        emb = dict(title=msg["title"], description=desc, color=0xFFD66B if msg["champ"] else 0x1B5FD6,
                   footer=dict(text="MSK Tournaments"), timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat())
        if msg["url"]:
            emb["url"] = msg["url"]
        if png and cards.discord(d, png, f"<{msg['url']}>" if msg["url"] else ""):
            ok = True
        else:
            try:
                post(d, dict(username="MSK Tournaments", embeds=[emb])); ok = True
            except Exception as e:
                print("  Discord failed:", e)
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if tok and chat:
        tried = True
        e = html.escape
        body = f"<b>{e(msg['title'])}</b>\n" + "\n".join(f"<b>{e(x[1])}</b>" if msg["w"] == x[0] else e(x[1]) for x in msg["lines"])
        body += "\n" + e(msg["result"]) + (f"\n{e(msg['mvp'])}" if msg["mvp"] else "") + (f"\n{e(msg['champ'])}" if msg["champ"] else "") + (f"\n{e(msg['url'])}" if msg["url"] else "")
        if png and cards.telegram(tok, chat, png, msg["url"]):
            ok = True
        else:
            try:
                post(f"https://api.telegram.org/bot{tok}/sendMessage", dict(chat_id=chat, text=body, parse_mode="HTML", disable_web_page_preview=True)); ok = True
            except Exception as ex:
                print("  Telegram failed:", str(ex).replace(tok, "***"))
    if not admin:                                  # sync errors never go to the public WhatsApp channel
        wa = cards.whatsapp(png, msg["url"]) if png else None
        if not wa:
            wa = channels.whatsapp(msg["plain"])
        if wa is not None:
            tried = True; ok = ok or wa
    w = os.environ.get("WEBHOOK_URL", "").strip()
    if w:
        tried = True
        try:
            post(w, dict(title=msg["title"], text=msg["plain"], url=msg["url"])); ok = True
        except Exception as e:
            print("  Webhook failed:", e)
    if msg.get("topic") != "admin" and push.enabled():
        tried = True
        body = "\n".join([x[1] for x in msg["lines"] if x[0] in ("a", "b")] + [msg["result"]]) if msg["result"] else "\n".join(x[1] for x in msg["lines"])
        if push.send_all(msg["title"], body, msg["url"], msg.get("topic", "results"), msg.get("clans", ()), msg.get("alt", ())):
            ok = True
    return ok, tried

def text_msg(title, body, url="", topic="reminders"):
    return dict(topic=topic, title=title, lines=[("x", l) for l in body.split("\n")], result="", mvp="", champ="", w="x", url=url,
                plain="\n".join([title, body] + ([url] if url else [])))

def t12(s):
    h, m = [int(x) for x in s.split(":")]
    return f"{h % 12 or 12}:{m:02d} {'PM' if h >= 12 else 'AM'}"

def ist_t(hm):
    """A UTC clock time (HH:MM) as an India-time clock time in 12-hour form. A push message has no way to know the reader's time zone, so it names IST and UTC."""
    h, m = [int(x) for x in hm.split(":")]
    t = (h * 60 + m + 330) % 1440
    return t12(f"{t // 60}:{t % 60:02d}")

def reminders(D, known, order, url, dry, configured):
    """One message about 1 hour before a fixture window opens (fixture times are UTC)."""
    IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    now = datetime.datetime.now(IST)
    sent = 0
    for t in D["tournaments"]:
        for f in t.get("fixtures", []):
            if not (f.get("date") and f.get("start")):
                continue
            try:
                st = datetime.datetime.fromisoformat(f"{f['date']}T{f['start']}:00+00:00")
            except ValueError:
                continue
            key = f"rem|{t['id']}|{f['round']}|{f['a']}|{f['b']}|{f['date']}"
            left = (st - now).total_seconds() / 60
            if key in known or not (0 < left <= 65):
                continue
            body = (f"Every war of this round must start between {t12(f['start'])} and {t12(f.get('end') or '00:00')} UTC = {ist_t(f['start'])} and {ist_t(f.get('end') or '00:00')} IST ({f['date']}).\nA clan that does not start inside the window scores 0." if t.get("isEvent") else f"{f['a']} vs {f['b']}\nStart your war between {ist_t(f['start'])} and {ist_t(f.get('end') or '00:00')} IST = {t12(f['start'])} and {t12(f.get('end') or '00:00')} UTC ({f['date']}).\nA clan that does not start inside the window loses.")
            msg = text_msg((f"⏰ {tl(t)} · {f['a']} · {f['b']} opens in about 1 hour" if t.get("isEvent") else f"⏰ {tl(t)} · Round {f['round']} opens in about 1 hour"), body, wc_link(t, url))
            msg["alt"] = wc_alt(t)
            if dry:
                print(msg["plain"], "\n"); continue
            if configured:
                ok, tried = send(msg)
                if not ok and tried:
                    continue
                sent += 1 if ok else 0; time.sleep(1.2 if ok else 0)
            if follow and os.environ.get("TELEGRAM_BOT_TOKEN", "").strip():
                tg = {x["name"]: (x.get("tag") or "").upper() for x in t["teams"]}
                follow.dm([tg.get(f["a"], ""), tg.get(f["b"], "")], msg["plain"])
            known.add(key); order.append(key)
    return sent

def live_pushes(D, known, order, url, dry):
    """A phone alert (only phones, not Discord) when a war goes live."""
    if not push.enabled():
        return 0
    sent = 0
    for t in D["tournaments"]:
        for m in t["matches"]:
            key = f"live|{uid(t, m)}"
            if m.get("state") != "inWar" or key in known:
                continue
            title = f"🔴 {tl(t)} is live"
            body = f"{m['a']} vs {m['b']}"
            if dry:
                print(title, body); continue
            if push.send_all(title, body, wc_link(t, url), "live", [next((x.get("tag", "") for x in t["teams"] if x["name"] == m[k]), "") for k in ("a", "b")], wc_alt(t)):
                known.add(key); order.append(key); sent += 1
    return sent

def attack_pushes(D, known, order, url, dry):
    """One phone alert to a clan's followers when its war ends within 70 minutes and attacks are unused."""
    if not push.enabled():
        return 0
    now, sent = datetime.datetime.now(datetime.timezone.utc), 0
    for t in D["tournaments"]:
        for m in t["matches"]:
            if m.get("state") != "inWar" or not m.get("endTime"):
                continue
            left = (datetime.datetime.fromisoformat(m["endTime"].replace("Z", "+00:00")) - now).total_seconds()
            if not 0 < left <= 4200:
                continue
            for s in ("a", "b"):
                key = f"atk|{uid(t, m)}|{s}"
                miss = [p["n"] for p in (m.get("pl") or {}).get(s, []) if len(p["a"]) < m.get("apm", 2)]
                tag = next((x.get("tag", "") for x in t["teams"] if x["name"] == m[s]), "")
                if key in known or not miss or not tag:
                    continue
                if dry:
                    print(m[s], miss); continue
                if push.send_all(f"⏰ {m[s]}: attack pannunga", "Innum pannala: " + ", ".join(miss), wc_link(t, url), "attack", [tag]):
                    known.add(key); order.append(key); sent += 1
    return sent

def new_bests(D, known, now):
    """Players whose best single war (stars, then destruction) was set in a war that ended in the last 24 hours."""
    wars = sorted((m for t in D["tournaments"] for m in t["matches"] if finished(m) and m.get("endTime")), key=lambda m: m["endTime"])
    best, out = {}, {}
    for m in wars:
        age = (now - datetime.datetime.fromisoformat(m["endTime"].replace("Z", "+00:00"))).total_seconds()
        for p in [p for s in ("a", "b") for p in (m.get("pl") or {}).get(s, [])]:
            score = (sum(a[0] for a in p["a"]), sum(a[1] for a in p["a"]))
            old = best.get(p["t"])
            if old and score > old and 0 <= age < 86400 and f"pb|{p['t']}|{m['endTime']}" not in known:
                out[p["t"]] = (m["endTime"], score[0], p["n"])
            best[p["t"]] = max(old or score, score)
    return out

def follow_pushes(D, known, order, url, dry):
    """Tells followers when a player has made a new attack in a running war."""
    if dry or not push.enabled():
        return 0
    msgs, keys = {}, {}
    for t in D["tournaments"]:
        for m in t["matches"]:
            if m.get("state") != "inWar":
                continue
            for side in ("a", "b"):
                for p in (m.get("pl") or {}).get(side, []):
                    n, tag = len(p.get("a") or []), p.get("t")
                    k = f"flw:{m['id']}:{tag}:{n}"
                    if n and k not in known:
                        stars, pct = p["a"][-1]
                        msgs[tag], keys[tag] = (f"{p.get('n')} attacked", f"{stars}★ {pct}% for {m[side]}"), k
    sent = push.send_players(msgs, url, "pushFollow") if msgs else set()
    for tag in sent:
        known.add(keys[tag]); order.append(keys[tag])
    return len(sent)


def best_pushes(D, known, order, url, dry):
    if not push.enabled():
        return 0
    found = new_bests(D, known, datetime.datetime.now(datetime.timezone.utc))
    if not found or dry:
        return 0
    sent = push.send_players({tag: ("🎉 Pudhu personal best!", f"{n}: oru war-la {stars}★") for tag, (_, stars, n) in found.items()}, url)
    for tag in sent:
        key = f"pb|{tag}|{found[tag][0]}"
        known.add(key); order.append(key)
    return len(sent)

def tags_of(t, m):
    tg = {x["name"]: (x.get("tag") or "").upper() for x in t["teams"]}
    return [tg.get(m["a"], ""), tg.get(m["b"], "")]

def dm_results(new, known, order, url, dry):
    """Private message to the followers of each clan in a newly finished war."""
    if not follow or not os.environ.get("TELEGRAM_BOT_TOKEN", "").strip() or dry:
        return 0
    n = 0
    for t, m in new:
        key = "dm|" + uid(t, m)
        if key in known:
            continue
        msg = build(t, m, url)
        n += follow.dm(tags_of(t, m), "Result of a clan you follow\n" + msg["plain"])
        known.add(key); order.append(key)
    return n

def weekly(D, url, dry):
    """Week in review: wars, MVP, biggest win, closest war, table leaders, and what is coming next."""
    from coc_sync import standings
    now = datetime.datetime.now(datetime.timezone.utc)
    wk = now.isocalendar()
    key = f"weekly|{wk[0]}-W{wk[1]:02d}"
    try:
        seen = json.load(open(SEEN, encoding="utf-8")).get("ids", [])
    except (OSError, ValueError):
        seen = []
    if key in seen and not dry:
        print("Weekly digest already sent this week"); return
    since = (now - datetime.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")
    ms = [(t, m) for t in D["tournaments"] for m in t["matches"] if finished(m) and (m.get("startTime") or "") >= since]
    lines = []
    if not ms:
        lines.append("No wars finished this week.")
    else:
        lines.append(f"Wars finished: {len(ms)}")
        diffs = sorted(ms, key=lambda x: -abs(x[1]["aStars"] - x[1]["bStars"]))
        t, m = diffs[0]; w = winner(m)
        if w != "d":
            lo = "b" if w == "a" else "a"
            lines.append(f"💪 Biggest win: {m[w]} beat {m[lo]} {m[w+'Stars']}★ to {m[lo+'Stars']}★ ({t['size']}v{t['size']})")
        close = sorted(ms, key=lambda x: abs(x[1]["aStars"] - x[1]["bStars"]))[0]
        t, m = close
        lines.append(f"😮 Closest war: {m['a']} {m['aStars']}★ vs {m['bStars']}★ {m['b']} ({t['size']}v{t['size']})")
        P = {}
        for t, m in ms:
            for side in "ab":
                for p in (m.get("pl") or {}).get(side, []):
                    r = P.setdefault(p.get("t") or p["n"], dict(n=p["n"], clan=m[side], st=0, th=0, pc=0, att=0))
                    r["st"] += sum(x[0] for x in p["a"]); r["th"] += sum(1 for x in p["a"] if x[0] == 3)
                    r["pc"] += sum(x[1] for x in p["a"]); r["att"] += len(p["a"])
        if P:
            mv = sorted(P.values(), key=lambda r: (-r["st"], -r["th"], -r["pc"]))[0]
            lines.append(f"🏅 Member of the week: {mv['n']} ({mv['clan']}) · {mv['st']}★, {mv['th']}× 3★ in {mv['att']} attacks")
    for t in D["tournaments"]:
        lg = [m for m in t["matches"] if m["stage"] == "league" and finished(m)]
        if lg:
            top = standings(dict(t, matches=lg))[0]
            lines.append(f"📊 {t['size']}v{t['size']} leader: {top['team']} ({top['pts']} pts, {top['p']} played)")
    nxt = []
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).date()
    for t in D["tournaments"]:
        for f in t.get("fixtures", []):
            try:
                d = datetime.date.fromisoformat(f.get("date") or "")
            except ValueError:
                continue
            if 0 <= (d - today).days < 7 and not any(m["stage"] == "league" and {m["a"], m["b"]} == {f["a"], f["b"]} and finished(m) for m in t["matches"]):
                nxt.append(f"• {f['date']} {t['size']}v{t['size']}: {f['a']} vs {f['b']}")
    if nxt:
        lines.append("📅 This week:\n" + "\n".join(nxt[:10]))
    msg = text_msg("📰 MSK Tournaments · Week in review", "\n".join(lines), url, "results")
    if dry:
        print(msg["plain"]); return
    ok, tried = send(msg)
    if ok or not tried:
        seen.append(key)
        json.dump(dict(ids=seen[-5000:]), open(SEEN, "w", encoding="utf-8"))
    print("Weekly digest sent" if ok else "Weekly digest: no channel set up" if not tried else "Weekly digest failed")

def push_wins():
    """Clan war wins (awards.json) -> Firestore stats/wins, read by the jersey rule."""
    try:
        if not push.enabled():
            return
        wins = json.load(open("awards.json", encoding="utf-8")).get("wins", {})
        url = "https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents/stats/wins" % push._sa()["project_id"]
        code = push._http("PATCH", url, {"fields": {t: {"integerValue": str(n)} for t, n in wins.items()}})[0]
        print("wins -> Firestore:", code)
    except Exception as e:
        print("wins -> Firestore failed:", str(e)[:100])

def main():
    push_wins()
    if "--alert" in sys.argv:
        i = sys.argv.index("--alert")
        send(text_msg("⚠️ MSK sync problem", " ".join(sys.argv[i + 1:]) or "The score sync failed. Open the Actions tab on GitHub.", site_url(), "admin"))
        return
    dry = "--dry" in sys.argv
    D = json.load(open(DATA, encoding="utf-8"))
    if "--weekly" in sys.argv:
        weekly(D, site_url(), dry)
        return
    D["tournaments"] = D["tournaments"] + evtours.load()      # World Cup and Knockout series: same alerts as the leagues
    try:
        seen = json.load(open(SEEN, encoding="utf-8")).get("ids", [])
    except (OSError, ValueError):
        seen = []
    known, url = set(seen), site_url()
    order = list(seen)
    configured = any(os.environ.get(k, "").strip() for k in ("DISCORD_WEBHOOK_URL", "TELEGRAM_BOT_TOKEN", "WHAPI_TOKEN", "WEBHOOK_URL")) or push.enabled()
    live = live_pushes(D, known, order, url, dry) + attack_pushes(D, known, order, url, dry) + best_pushes(D, known, order, url, dry) + follow_pushes(D, known, order, url, dry)
    rem = reminders(D, known, order, url, dry, configured)
    new = [(t, m) for t in D["tournaments"] for m in t["matches"] if finished(m) and uid(t, m) not in known]
    new.sort(key=lambda x: x[1].get("startTime") or "")
    dms = dm_results(new, known, order, url, dry)
    if not new:
        if (rem or live or dms) and not dry:
            json.dump(dict(ids=order[-5000:]), open(SEEN, "w", encoding="utf-8"))
        print("Nothing new to post")
        return
    sent = 0
    for t, m in new:
        if dry:
            print(build(t, m, url)["plain"], "\n")
            continue
        if configured and sent < MAX_PER_RUN:
            ok, tried = send(build(t, m, url))
            if not ok and tried:                  # a channel is set up but the post failed: try again next run
                print("  not posted, will try again next run:", m["a"], "vs", m["b"])
                continue
            sent += 1 if ok else 0
            time.sleep(1.2)                   # Discord allows about 5 messages per 2 seconds
        elif configured:
            continue                           # over the limit for this run: stays in the queue
        known.add(uid(t, m)); order.append(uid(t, m))
    if dry:
        return
    json.dump(dict(ids=order[-5000:]), open(SEEN, "w", encoding="utf-8"))
    print(f"Posted {sent} result(s)" if configured else f"No channel set up: {len(new)} finished war(s) marked as done without posting")

if __name__ == "__main__":
    main()
