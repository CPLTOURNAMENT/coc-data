#!/usr/bin/env python3
"""10 Discord messages every day (run by .github/workflows/discord-daily.yml). Uses discord_alerts.py to send.

Only real things are posted: the site rules, war days, registration times, website pages, attack tips and REAL clans.
Bot (practice) clans and their scores are never posted.

  python discord_daily.py          normal run: sends the next message that is due (one per run, so they never arrive in a bunch)
  python discord_daily.py --dry    prints today's 10 messages, sends nothing
  python discord_daily.py --one    sends the latest due message now as a test (not remembered)

Webhook: secret DISCORD_DAILY_WEBHOOK_URL (another channel) or, if that is empty, DISCORD_TOURNAMENT_WEBHOOK_URL.
To change the times or the number of messages, edit SLOTS at the bottom.
"""
import datetime as dt, json, os, sys

import discord_alerts as da

STATE = "discord_daily_state.json"
UTC, IST = dt.timezone.utc, da.IST
FIRST_CYCLE = (2027, 3)          # first CPL + World Cup qualification month (same as events.py)

TIPS = [
    "Scout the whole base before you attack: Town Hall, Clan Castle, heroes and air defences.",
    "Make a funnel first. Clear the side buildings so your main army walks into the core, not around it.",
    "Lure the enemy Clan Castle troops out and finish them before your main army arrives.",
    "Watch a clanmate's earlier attack on the same base. You will see where the traps are.",
    "Keep a few cheap troops for the end to clean up the outside buildings.",
    "Do not use all your spells at the start. Keep one for the surprise.",
    "Practise your war army in a Friendly Challenge before you use it in war.",
    "Do not leave both attacks for the last hour.",
    "Tell the clan which base you will hit, so two people do not waste attacks on it.",
    "A safe 2 stars helps the war more than a risky attack that ends in 1 star.",
    "Plan how your army will reach the Town Hall before you drop the first troop.",
    "Drop your cleanup troops early enough, so you do not run out of time.",
    "Check troops, spells and Siege Machine before you press Attack.",
    "Change your war base now and then. A layout used every war gets studied.",
    "Keep your Clan Castle deep inside your war base, so it is harder to lure.",
    "Donate your best troops to your clanmates' war Clan Castles on preparation day.",
    "Watch your defence replays. They show where your base breaks.",
    "Do not use hero abilities too early. Wait for the moment they change the fight.",
    "Drop Rage a little ahead of your troops, so they walk into it.",
    "Save Freeze for the defence that is doing the most damage to your army.",
    "Follow your leader's war plan. If you want a different base, ask first.",
    "For your second attack, go for the stars the clan still needs.",
    "Never leave a war attack unused.",
    "Air army? Count the air defences and look for likely air trap spots first.",
    "Ground army? Check the wall layout and decide where your first walls will open.",
]

QUESTIONS = [
    "What is your favourite war army right now?",
    "Which defence gives you the most trouble?",
    "Ground attack or air attack: which do you trust in war?",
    "What is your Town Hall level, and what are you upgrading now?",
    "Which hero do you upgrade first?",
    "What was your best war attack this month?",
    "What do you ask for in your war Clan Castle?",
    "Which troop should be buffed, in your opinion?",
    "How long have you been playing Clash of Clans?",
    "What makes a good clan leader?",
    "Do you attack early or wait for the second half of war day?",
    "Which Siege Machine do you use most?",
    "What is the hardest base layout you have attacked?",
    "Which clan game task do you like least?",
    "What would you like to see next on the MSK website?",
    "15v15 or 30v30: which war size do you enjoy more?",
    "What advice would you give a new member of your clan?",
    "Which Town Hall level was the most fun for you?",
    "Do you design your own base or copy a layout?",
    "Which spell can you never leave behind?",
    "What is your clan's rule for missed war attacks?",
    "Capital raids: which district do you like attacking?",
    "Who is the most reliable attacker in your clan?",
    "What is one mistake you have stopped making in war?",
    "Legend League or war leagues: what do you care about more?",
]

HOWTO = [
    ("Register your clan", "Only the leader or a co-leader can do it. Open **Register your clan**, sign in, type your clan tag and your player tag, and tick the declaration."),
    ("Verify your clan", "The Clan hub shows a code like MSK-AB12CD. Write it in your clan description in the game and save. The site checks it at the next sync."),
    ("Make your war log public", "In the game: open your clan > Edit clan > War log > **Public**. Keep it public for the whole season, or your wars cannot be read."),
    ("Join a league", "Open the Leagues page, sign in and press **Join** while registration is open. Only the captain or vice captain of a verified clan can join."),
    ("Add vice captains", "The captain can appoint up to 2 vice captains in the Clan hub, so somebody can always manage the clan."),
    ("Get into the chat", "Open the Chat page, type your clan tag and your player tag, and press **Ask for approval**. Your captain or vice captain approves you."),
    ("Run an Internal 5v5", "The captain or vice captain picks the members and builds 5-player squads. 20, 25, 30, 40 or 50 players make 4, 5, 6, 8 or 10 squads."),
    ("Make your war count", "Start a normal clan war inside the fixture's time window. Friendly wars and CWL do not count in the leagues."),
    ("Report a wrong score", "Use **Report a problem** within 2 days and attach a screenshot."),
]

PAGES = [
    ("Home", "", "Live results, league tables, player stats and records."),
    ("Leagues", "leagues.html", "The regional leagues: tables, fixtures and results, and where your clan joins."),
    ("CPL", "cpl.html", "Clan Premier League, 30v30 and 15v15: bracket, fixtures and clans."),
    ("World Cup", "worldcup.html", "Groups, knockout bracket and fixtures of the MSK World Cup."),
    ("Internal 5v5", "internal.html", "Your clan's own 5-player squads, scored from its regular wars."),
    ("Academy", "academy.html", "5v5 and 10v10 friendly-war tournaments with points tables."),
    ("Player awards", "awards.html", "See who is leading the player awards."),
    ("War tracker", "wars.html", "Follow Clash of Clans wars."),
    ("My clan", "myclan.html", "Clan hub, war room, war logs, war plan, capital raids and member profiles."),
    ("Base layouts", "layouts.html", "Browse base layouts for your next war."),
]


# ---------------------------------------------------------------- dates
def reg_open(now):
    """League registration: 12th 12:00 UTC to the next month's 11th 12:00 UTC."""
    u = now.astimezone(UTC)
    return not ((u.day == 11 and u.hour >= 12) or (u.day == 12 and u.hour < 12))


def next_at(now, day):
    """The next time it is 12:00 UTC on this day of a month."""
    u = now.astimezone(UTC)
    t = u.replace(day=day, hour=12, minute=0, second=0, microsecond=0)
    if t <= u:
        y, m = (u.year + 1, 1) if u.month == 12 else (u.year, u.month + 1)
        t = t.replace(year=y, month=m)
    return t


def is_war_day(d):
    return d.day % 2 == 1 and 11 <= d.day <= 27


def next_war_day(d):
    while not is_war_day(d):
        d += dt.timedelta(days=1)
    return d


def window(d):
    a = dt.datetime(d.year, d.month, d.day, 12, tzinfo=UTC)
    return a, a + dt.timedelta(hours=6)


def stamp(t, style):
    """Discord shows this in every reader's own time zone."""
    return f"<t:{int(t.timestamp())}:{style}>"


def next_event(now, offset, day):
    """First 12:00 UTC of an event that repeats every 3 months from FIRST_CYCLE."""
    y, m = FIRST_CYCLE[0], FIRST_CYCLE[1] + offset
    while True:
        t = dt.datetime(y + (m - 1) // 12, (m - 1) % 12 + 1, day, 12, tzinfo=UTC)
        if t > now:
            return t
        m += 3


# ---------------------------------------------------------------- data
def load(path, default):
    try:
        return json.loads(da.read(path)) or default
    except ValueError:
        return default


def real_clans():
    d = load("directory.json", {})
    return [c for c in d.get("clans", []) if c.get("reg") and not str(c.get("t", "")).upper().startswith("#BOT")]


def rules():
    return [(s.get("section", "Rules"), i) for s in load("data.json", {}).get("rules", []) for i in s.get("items", [])]


def pick(items, now):
    return items[now.date().toordinal() % len(items)]


def link(path=""):
    base = da.site_url()
    return f"{base}/{path}" if base else None


def safe(text):
    return "".join("\\" + ch if ch in "\\*_~`|>" else ch for ch in str(text))


def card(title, desc, color=da.GOLD, path="", thumb=None):
    return da.embed(title, desc=desc, color=color, url=link(path), thumb=thumb)


# ---------------------------------------------------------------- the 10 messages
def m_registration(now):
    if reg_open(now):
        t = next_at(now, 11)
        return card("League registration is OPEN", f"Closes {stamp(t, 'F')} ({stamp(t, 'R')}).\nCaptains and vice captains of verified clans can join on the Leagues page.", da.GREEN, "leagues.html")
    t = next_at(now, 12)
    return card("League registration is closed", f"Opens again {stamp(t, 'F')} ({stamp(t, 'R')}).", da.BLUE, "leagues.html")


def m_rule(now):
    r = rules()
    if not r:
        return card("Rules reminder", "Keep your clan's war log public for the whole season.")
    section, item = pick(r, now)
    return card(f"Rule of the day: {section}", safe(item), da.BLUE)


def m_tip(now):
    return card("Attack tip of the day", pick(TIPS, now), da.GREEN)


def m_page(now):
    name, path, text = pick(PAGES, now)
    return card(f"On the website: {name}", text + (f"\n{link(path)}" if link(path) else ""), da.BLUE, path)


def m_event(now):
    events = [("CPL and World Cup Qualification", 0, 11, "cpl.html"), ("World Cup and Mini World Cup", 1, 11, "worldcup.html"),
              ("Knockout", 2, 11, ""), ("Foursquare", 2, 21, "")]
    name, offset, day, path = pick(events, now)
    t = next_event(now, offset, day)
    return card(f"Countdown: {name}", f"Starts {stamp(t, 'F')} ({stamp(t, 'R')}).", da.GOLD, path)


def m_clan(now):
    clans = real_clans()
    if not clans:
        return card("Attack tip", TIPS[(now.date().toordinal() + 12) % len(TIPS)], da.GREEN)
    c = pick(clans, now)
    facts = []
    if c.get("lv"):
        facts.append(f"Clan level {c['lv']}")
    if c.get("m"):
        facts.append(f"{c['m']} members")
    return card(f"Clan spotlight: {c.get('n', 'Unknown clan')}", " · ".join(facts) or "Registered on MSK Tournaments.", da.GOLD, thumb=c.get("b"))


def m_war(now):
    today = now.astimezone(UTC).date()
    start, end = window(today)
    if is_war_day(today) and now < end:
        return card("League war day today", f"Start your war between {stamp(start, 't')} and {stamp(end, 't')}.\nA war started outside this window does not count.", 0xE67E22, "leagues.html")
    start, end = window(next_war_day(today + dt.timedelta(days=1)))
    return card("Next league war day", f"{stamp(start, 'D')}, start between {stamp(start, 't')} and {stamp(end, 't')} ({stamp(start, 'R')}).\nCheck that your war log is public.", da.BLUE, "leagues.html")


def m_question(now):
    return card("Question of the day", pick(QUESTIONS, now) + "\n\nReply below.", da.GOLD)


def m_howto(now):
    title, text = pick(HOWTO, now)
    return card(f"How to: {title}", text, da.BLUE)


def m_tomorrow(now):
    tomorrow = now.astimezone(UTC).date() + dt.timedelta(days=1)
    lines = ["**Tomorrow is a league war day.** Get your war army ready." if is_war_day(tomorrow) else "No league war tomorrow."]
    n = len(real_clans())
    lines.append(f"Real clans registered so far: **{n}**." if n else "")
    lines.append("Bring your clan: a practice (bot) clan is replaced when a real clan takes its place.")
    return card("Before you sleep", "\n".join(x for x in lines if x), da.GREEN)


SLOTS = [   # (India time, message)
    ("08:00", m_registration), ("09:30", m_rule), ("11:00", m_tip), ("12:30", m_page), ("14:00", m_event),
    ("15:30", m_clan), ("17:00", m_war), ("18:30", m_question), ("20:00", m_howto), ("21:30", m_tomorrow),
]


# ---------------------------------------------------------------- run
def due_count(now):
    hm = now.astimezone(IST).strftime("%H:%M")
    return sum(1 for t, _ in SLOTS if t <= hm)


def run(state, now, send):
    """Send at most one due message. Changes state only when something was delivered or on the very first run."""
    today = now.astimezone(IST).strftime("%Y-%m-%d")
    due = due_count(now)
    first_ever = not state.get("date")
    if state.get("date") != today:
        # first run ever: do not catch up on the whole day, start from the latest slot
        state.update(date=today, sent=list(range(max(due - 1, 0))) if first_ever else [])
    todo = [i for i in range(due) if i not in state["sent"]]
    if not todo:
        print(f"Nothing due. Sent today: {len(state['sent'])}/{len(SLOTS)}.")
        return
    i = todo[0]
    if send([SLOTS[i][1](now.astimezone(IST))]):
        state["sent"].append(i)
        print(f"Sent message {i + 1}/{len(SLOTS)} ({SLOTS[i][0]} IST).")
    else:
        print("Not delivered, will retry next run.")


def main(argv):
    now = da.now_utc().astimezone(IST)
    if "--dry" in argv:
        for t, build in SLOTS:
            h, m = map(int, t.split(":"))
            e = build(now.replace(hour=h, minute=m))
            print(f"--- {t} IST | {e['title']}\n{e.get('description', '')}\n")
        return 0
    daily = os.environ.get("DISCORD_DAILY_WEBHOOK_URL", "").strip()
    if daily:
        os.environ["DISCORD_TOURNAMENT_WEBHOOK_URL"] = daily
    if not da.webhook():
        print("::notice::No webhook secret is set, nothing sent.")
        return 0
    if "--one" in argv:
        ok = da.post([SLOTS[max(due_count(now) - 1, 0)][1](now)])
        print("Test sent." if ok else "Test failed.")
        return 0 if ok else 1
    state = load(STATE, {})
    before = json.dumps(state, sort_keys=True)
    run(state, now, da.post)
    if json.dumps(state, sort_keys=True) != before:
        with open(STATE, "w", encoding="utf-8") as f:
            f.write(json.dumps(state) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
