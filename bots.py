"""BOT clans. They fill the empty places of a tournament, one by one, so every tournament can be played even when fewer than all its
clans registered. A bot is always shown with a BOT chip to the admin only; everybody else sees a normal clan.

Model (v2, "real Clash of Clans" profile model, Town Hall 19 edition)
  * 7 strength levels (1 Very weak ... 7 Very strong) with a bell curve share 5/12/20/26/20/12/5 %. A pool of 250 permanent bot clans is
    created once (same tag and name for ever) and kept in bots.json.
  * Every clan has a full clan profile (description, requirements, created date, war record, win streak, CWL league, capital hall,
    location, language, 30 last wars) and every member a full player profile (TH + defender skin, XP, trophies, ranked league, 6 heroes
    inside the TH caps, war stars, donated / received, war preference, label x3, skill, rushed). Everything is seeded from the tag, so a
    reload never changes a thing.
  * Weekly churn (weekly()): 1-3 members leave and join, trophies and donations drift, a good member gets Elder, some upgrade their
    Town Hall, a clan sometimes levels up. Seeded by tag + week number, so the same week always gives the same roster.
  * Wars (war() / _simulate()): two attack passes (mirror, then clean up), a fixed skill per player, TH matchups, timestamps that follow an
    IST day, destruction that matches the stars, 1.5 % dropouts, 5 % one unused attack, a good or bad form per war. Calibrated so that
    the average share of the possible stars of a level matches the table (selftest()).
A bot tag always starts with #BOT, which a real clan tag can never do."""
import datetime, hashlib, json, math, random, sys

FILE = "bots.json"
UTC = "%Y-%m-%dT%H:%M:%S.000Z"
VER = 2
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
EPOCH = datetime.date(2024, 1, 1)

# level: name, average share of the possible stars, share of the bots, town hall range, centre of the town hall curve
LV = {
    7: dict(name="Very strong", stars=.90, share=.05, th=(17, 19), mu=18.2),
    6: dict(name="Strong", stars=.80, share=.12, th=(15, 19), mu=17.4),
    5: dict(name="Upper normal", stars=.71, share=.20, th=(14, 18), mu=16.5),
    4: dict(name="Normal", stars=.62, share=.26, th=(14, 17), mu=15.6),
    3: dict(name="Below normal", stars=.52, share=.20, th=(13, 16), mu=14.6),
    2: dict(name="Weak", stars=.42, share=.12, th=(12, 15), mu=13.6),
    1: dict(name="Very weak", stars=.32, share=.05, th=(11, 14), mu=12.6),
}
LEVELS = {k: v["name"] for k, v in LV.items()}
OLD_REMAP = {1: 1, 2: 2, 3: 4, 4: 6, 5: 7}
# attack quality of an average player of the level against the same town hall, 0 .. 1 (calibrated with selftest())
Q = {1: .167, 2: .327, 3: .373, 4: .473, 5: .552, 6: .614, 7: .703}

HERO_CAPS = {
    19: (115, 115, 100, 90, 60, 30), 18: (105, 105, 90, 80, 50, 20), 17: (100, 100, 85, 75, 45, 10), 16: (95, 95, 80, 70, 45, 0),
    15: (90, 90, 70, 65, 40, 0), 14: (85, 85, 60, 60, 30, 0), 13: (75, 75, 50, 50, 25, 0), 12: (65, 65, 40, 40, 0, 0), 11: (50, 50, 30, 20, 0, 0)}
HEROES = ("king", "queen", "minion_prince", "warden", "rc", "dragon_duke")
SKINS = ["Original Hall", "Barbarian Hall", "Archer Hall", "Wizard Hall"]
LABELS = ["Clan Wars", "Clan War League", "Friendly", "Active Donator", "Clan Games", "Veteran", "Trophy Pushing", "Competitive"]
CWL = ["Bronze League III", "Bronze League II", "Bronze League I", "Silver League III", "Silver League II", "Silver League I", "Gold League III",
       "Gold League II", "Gold League I", "Crystal League III", "Crystal League II", "Crystal League I", "Master League III", "Master League II",
       "Master League I", "Champion League III", "Champion League II", "Champion League I"]

FIRST = ["Iron", "Night", "Storm", "Royal", "Shadow", "Golden", "Crimson", "Frost", "Thunder", "Silent", "Savage", "Ancient", "Wild", "Dark",
         "Blazing", "Steel", "Mystic", "Rogue", "Lucky", "Grand", "Phantom", "Wicked", "Brave", "Ember", "Titan", "Venom", "Solar", "Lunar"]
SECOND = ["Phoenix", "Wolves", "Dragons", "Legion", "Knights", "Raiders", "Titans", "Hawks", "Reapers", "Guardians", "Vikings", "Barbarians",
          "Wizards", "Giants", "Lions", "Eagles", "Cobras", "Hunters", "Kings", "Warriors", "Ninjas", "Rebels", "Archers", "Sharks"]
CITY = ["Chennai", "Madurai", "Trichy", "Coimbatore", "Salem", "Tirunelveli", "Vellore", "Erode", "Thanjavur", "Tamil", "Chola", "Pandya", "Chera",
        "Kongu", "Thala", "Namma", "Madras", "Nellai", "Kovai", "Pollachi", "Karur", "Hosur", "Tiruppur", "Kanyakumari"]
TAIL_C = ["Warriors", "Kings", "Legends", "Titans", "Squad", "Army", "Empire", "United", "Force", "Brothers", "Pasanga", "Gang", "Lions", "Tigers",
          "Raiders", "Esports", "Clashers", "Nation", "Strikers", "Wolves"]
IN_FIRST = ["Arjun", "Karthik", "Vikram", "Surya", "Dinesh", "Naveen", "Praveen", "Ganesh", "Hari", "Manoj", "Sathish", "Vijay", "Ajay", "Ravi",
            "Kumar", "Sanjay", "Bala", "Mohan", "Rahul", "Deepak", "Muthu", "Siva", "Vetri", "Gokul", "Ashwin", "Kavin", "Santhosh", "Ajith", "Mani",
            "Anand", "Raghav", "Prabhu", "Selva", "Tamil", "Arun", "Vignesh", "Hariharan", "Sakthi", "Barath", "Dhanush", "Lokesh", "Madhan", "Nithin",
            "Pradeep", "Yuvan", "Jeeva", "Kishore", "Elango", "Gowtham", "Harish", "Ilaya", "Jagan", "Kamal", "Logesh", "Mithun", "Nandha", "Om", "Pavan"]
GL_FIRST = ["Aman", "Nikhil", "Rohit", "Kabir", "Zayn", "Omar", "Leo", "Max", "Alex", "Ryu", "Kai", "Sora", "Finn", "Jack", "Noah", "Ethan", "Liam", "Hugo",
            "Luca", "Diego", "Mateo", "Ali", "Hamza", "Tariq", "Imran", "Yash", "Ivan", "Tomas", "Emre", "Joao", "Kenji", "Minho", "Adam", "Felix"]
WORDS = ["Kaala", "Thalaivar", "Singam", "Veeran", "Mass", "Rowdy", "Kutty", "Thambi", "Machan", "Vettri", "Thunder", "Tiger", "Sniper", "Ghost",
         "Beast", "Legend", "Hunter", "Warrior", "Killer", "Destroyer", "Boss", "Gamer", "Star", "Ninja", "Rider", "Hawk", "Dragon", "Wolf"]
COUNTRY = {"IN": "India", "US": "United States", "ID": "Indonesia", "BR": "Brazil", "DE": "Germany", "TR": "Turkey", "SA": "Saudi Arabia", "FR": "France",
           "PH": "Philippines", "MY": "Malaysia", "GB": "United Kingdom", "ES": "Spain", "PK": "Pakistan", "BD": "Bangladesh", "LK": "Sri Lanka",
           "RU": "Russia", "EG": "Egypt", "MX": "Mexico", "VN": "Vietnam", "TH": "Thailand", "AE": "United Arab Emirates", "CA": "Canada", "AU": "Australia",
           "JP": "Japan", "KR": "South Korea"}
OTHER_CC = [c for c in COUNTRY if c != "IN"]
LANG = {"IN": ["Tamil", "Tamil", "Tamil", "English", "Hindi", "Telugu", "Malayalam"], "US": ["English"], "ID": ["Indonesian"], "BR": ["Portuguese"],
        "DE": ["German", "English"], "TR": ["Turkish"], "SA": ["Arabic"], "FR": ["French"], "PH": ["Filipino", "English"], "MY": ["Malay", "English"],
        "GB": ["English"], "ES": ["Spanish"], "PK": ["Urdu", "English"], "BD": ["Bengali"], "LK": ["Tamil", "English"], "RU": ["Russian"], "EG": ["Arabic"],
        "MX": ["Spanish"], "VN": ["Vietnamese"], "TH": ["Thai"], "AE": ["Arabic", "English"], "CA": ["English", "French"], "AU": ["English"],
        "JP": ["Japanese"], "KR": ["Korean"]}
POOL = 250
CLANLV = {1: 3, 2: 4, 3: 2, 4: 8, 5: 2, 6: 2, 7: 12, 8: 4, 9: 12, 10: 9, 11: 7, 12: 4, 13: 8, 14: 13, 15: 9, 16: 8, 17: 10, 18: 11, 19: 9, 20: 7, 21: 8, 22: 5, 23: 5, 24: 4, 25: 6, 26: 6, 27: 6, 28: 6, 29: 8, 30: 4}      # clan-level badge pictures in img/clanlv: L<level>-1.webp ... (the real clan badge frame of that level)


def badge_for(tag, level):
    """The badge picture of a bot clan: always a picture of ITS clan level, picked by the tag so it never changes."""
    lv = max(1, min(30, int(level or 10)))
    n = CLANLV.get(lv, 0)
    return f"img/clanlv/L{lv}-{int(hashlib.md5(str(tag).encode()).hexdigest(), 16) % n + 1}.webp" if n else ""


OPEN_STRONG = ["Serious war & CWL clan.", "Top Tamil war clan.", "Max base only, no rushed bases.", "Competitive clan, daily wars, CWL Champion push.",
               "Pro Tamil family, we win every war."]
OPEN_MID = ["Active war clan!", "Namma Tamil Clan!", "Daily wars, daily donations.", "Friendly war & CWL clan.", "Tamil + English clan, fun and serious.",
            "Chill & active clan.", "Weekly wars, fast donations."]
OPEN_WEAK = ["New & growing clan.", "Casual clan, learn and grow.", "Friendly family clan, everyone is welcome.", "Come, upgrade with us.",
             "Small friendly clan, no pressure."]
MID_RULES = ["Both attacks mandatory in war.", "Donate before you request.", "Follow the war plan and use the full army.", "Respect the elders.",
             "Clan Games 100%.", "CWL every month, all must attack.", "Use both attacks, no skipping.", "Request only needed troops.",
             "Inactive for 7 days = kicked.", "War opt-in only if you attack."]
CLOSE = ["Join our squad!", "Tamil & English.", "Discord on request.", "Vaanga, join pannunga!", "Be active, be loyal.", "Let's win together.",
         "No drama, only wars.", "Ask for Elder after 2 wars.", "Thala style war, Mass clan."]
OPP = ["Alpha Squad", "Phoenix Force", "Royal Tamizha", "Salem Titans", "Night Owls", "Blaze Army", "Dark Lords", "Kovai Kings", "Elite Crew", "War Machines",
       "Iron Legion", "Storm Riders", "Madurai Mass", "Thanjai Raiders", "Delta Force", "Chennai Gang", "Victory Club", "Legend Era", "Savage Souls", "Hawk Eyes"]


def is_bot(tag):
    return str(tag or "").upper().startswith("#BOT")


def _rng(*parts):
    return random.Random(int(hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:16], 16))


def week_of(now=None):
    d = (now or datetime.datetime.now(datetime.timezone.utc)).date()
    return (d - EPOCH).days // 7


def load():
    try:
        d = json.load(open(FILE, encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    for k in ("bots", "plan", "frozen", "wars"):
        d.setdefault(k, {})
    d.setdefault("pool", [])
    for t, x in d["bots"].items():                  # every bot shows the badge of its own clan level
        want = badge_for(t, x.get("clanLevel"))
        if want and x.get("badge") != want:
            x["badge"] = want
    return d


def save(d):
    json.dump(d, open(FILE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def info(tag, B=None):
    return ((B or load())["bots"]).get(str(tag).upper())


# ---------------------------------------------------------------- strength levels
def _quota(n, shares):
    raw = [n * s for s in shares]
    out = [int(x) for x in raw]
    for i in sorted(range(len(raw)), key=lambda i: raw[i] - out[i], reverse=True)[: n - sum(out)]:
        out[i] += 1
    return out


def _mix(n, key):
    """n levels following the 5/12/20/26/20/12/5 % bell curve; the order is shuffled but always the same for one key."""
    q = _quota(n, [LV[k]["share"] for k in range(1, 8)])
    out = [k for k, c in zip(range(1, 8), q) for _ in range(c)]
    _rng("lv", key, n).shuffle(out)
    return out


def _levels(n, fk):
    return _mix(n, fk)


# ---------------------------------------------------------------- names, texts
def _name(r, used, tamil):
    first = IN_FIRST if tamil else GL_FIRST
    for _ in range(40):
        n = r.choice(first) if r.random() < .8 else r.choice(IN_FIRST + GL_FIRST)
        s = r.randrange(18)
        if s == 0: v = n
        elif s == 1: v = f"{n}_YT"
        elif s == 2: v = f"{n}OP"
        elif s == 3: v = f"TN_{n}"
        elif s == 4: v = f"{n}_{r.randint(1, 99)}"
        elif s == 5: v = f"{n}{r.randint(2, 99):02d}"
        elif s == 6: v = f"{r.choice(WORDS)}_{n}"
        elif s == 7: v = f"{n}_{r.choice(WORDS)}"
        elif s == 8: v = f"{n}.tn" if tamil else f"{n}.gg"
        elif s == 9: v = f"{n}_Gaming"
        elif s == 10: v = f"x{n}x"
        elif s == 11: v = f"{n}{r.randint(100, 999)}"
        elif s == 12: v = f"{r.choice(WORDS)}{n}"
        elif s == 13: v = f"{n}_FF"
        elif s == 14: v = f"{n}_Official"
        elif s == 15: v = f"Mr_{n}"
        elif s == 16: v = f"{n}_{r.choice(['07', '18', '24', '99', '777'])}"
        else: v = f"{r.choice(WORDS)}_{r.randint(1, 999)}"
        if not v[-1].isdigit() and r.random() < .85:                  # most gamer names carry a number: far fewer doubles over 250 clans
            v += r.choice(["", "_"]) + str(r.choice([r.randint(1, 99), r.randint(100, 9999)]))
        if v not in used:
            used.add(v)
            return v
    v = f"{r.choice(WORDS)}_{r.randint(1000, 9999)}"
    used.add(v)
    return v


def _desc(r, lvl, tamil):
    op = OPEN_STRONG if lvl >= 6 else OPEN_WEAK if lvl <= 2 else OPEN_MID
    rules = r.sample(MID_RULES, 2)
    cl = r.choice(CLOSE if tamil else [c for c in CLOSE if "Vaanga" not in c and "Thala" not in c and "Tamil" not in c] or CLOSE)
    return " ".join([r.choice(op)] + rules + [cl])[:200]


def _league(tr):
    return "Legend League" if tr >= 5500 else "Titan League" if tr >= 4700 else "Champion League" if tr >= 3800 else "Master League" if tr >= 3000 else "Crystal League"


# ---------------------------------------------------------------- one player
def _heroes(r, th, rushed):
    caps = HERO_CAPS.get(th, HERO_CAPS[11])
    out = []
    for c in caps:
        if not c:
            out.append(0)
        elif rushed:
            out.append(r.randint(max(1, int(c * .62)), max(2, int(c * .84))))
        else:
            out.append(min(c, max(1, int(c * r.triangular(.86, 1.0, .97)))))
    return out


def _player(r, tag, name, th, rushed, tenure=None):
    """The fixed part of a player profile. The quota parts (role, skill, donations, war preference, labels) are set by the clan."""
    base_trophies = 2200 + (th - 10) * 430
    tr = max(1800, r.randint(base_trophies - 350, base_trophies + 450) - (250 if rushed else 0))
    if th >= 19:
        tr = max(tr, 5520)
    xp = r.randint(90 + (th - 10) * 20 - 15, 90 + (th - 10) * 20 + 25) - (15 if rushed else 0)
    ten = tenure if tenure is not None else r.randint(1, 160)         # weeks in the clan
    ws = int(r.uniform((th - 9) * 70, (th - 9) * 240) * min(1.0, .25 + ten / 60))
    return dict(t=tag, n=name, r="member", th=th, xp=max(40, xp), tr=tr, bt=tr + r.randint(30, 560), lg=_league(tr), hr=_heroes(r, th, rushed),
                ws=ws, wp=1, dn=0, rc=0, sk="n", ru=1 if rushed else 0, lb=[], sd=(r.randrange(4) if th == 19 else -1), tn=ten)


def _labels(r, m):
    w = {l: 1.0 for l in LABELS}
    if m["dn"] >= 2500: w["Active Donator"] += 4
    if m["wp"]: w["Clan Wars"] += 2; w["Clan War League"] += 1.5
    if m["tr"] >= 5000: w["Trophy Pushing"] += 2; w["Competitive"] += 1.5
    if m["tn"] > 100: w["Veteran"] += 3
    if m["sk"] == "w": w["Friendly"] += 1.5
    pick = []
    for _ in range(3):
        l = r.choices(list(w), weights=list(w.values()))[0]
        pick.append(LABELS.index(l))
        w.pop(l)
    return pick


def _fix_pref(m):
    m["lg"] = _league(m["tr"])
    m["bt"] = max(m["bt"], m["tr"])


# ---------------------------------------------------------------- one clan
def _th_pick(r, lvl):
    lo, hi = LV[lvl]["th"]
    mu = LV[lvl]["mu"]
    ths = list(range(lo, hi + 1))
    th = r.choices(ths, weights=[math.exp(-((t - mu) / 1.05) ** 2 / 2) + .03 for t in ths])[0]
    if r.random() < .07:                                      # a few low outliers (new joiners, alts)
        th = max(11, th - r.choice([1, 1, 2]))
    return th


def _stats(c):
    ms = c["members"]
    ms.sort(key=lambda m: -m["tr"])
    c["pts"] = int(sum(m["tr"] for m in ms[:10]) * .5 + sum(m["tr"] for m in ms[10:20]) * .25)


def _assign(r, c):
    """Roles, skills, donations, war preference and labels of a whole clan, by quota like a real clan (called after the members exist)."""
    ms, n, lvl = c["members"], len(c["members"]), c["level"]
    idx = list(range(n))
    r.shuffle(idx)
    ns, nw = (round(n * .25), round(n * .25)) if lvl >= 6 else (round(n * .15), round(n * .5)) if lvl <= 2 else (round(n * .2), round(n * .25))
    sk = ["s"] * ns + ["w"] * nw + ["n"] * (n - ns - nw)
    r.shuffle(sk)
    for i, s in zip(idx, sk):
        ms[i]["sk"] = s
    for m in ms:                                              # a rushed base is rarely a strong player
        if m["ru"] and m["sk"] == "s":
            m["sk"] = "w" if r.random() < .6 else "n"
    # donations: 3-5 top donors, 2-3 new members with 0 / 0, about a fifth takes more than gives, the rest in between
    order = idx[:]
    top = r.randint(3, 5) if lvl >= 3 else r.randint(2, 4)
    for k, i in enumerate(order):
        m = ms[i]
        if k < top:
            m["dn"], m["rc"] = r.randint(3000, 8500), r.randint(800, 3500)
        elif k < top + r.randint(2, 3):
            m["dn"], m["rc"], m["tn"] = 0, 0, r.randint(0, 2)
            m["ws"] = int(m["ws"] * .1)
        elif k < top + 2 + round(n * .2):
            m["dn"], m["rc"] = r.randint(0, 150), r.randint(600, 2200)
        else:
            m["dn"], m["rc"] = r.randint(200, 1800), r.randint(200, 1800)
    out = round(n * r.uniform(.2, .3))                        # red shields: rushed first
    cand = sorted(range(n), key=lambda i: (-ms[i]["ru"], r.random()))
    for i in cand[:out]:
        ms[i]["wp"] = 0
    for m in ms:
        m["lb"] = _labels(r, m)
        _fix_pref(m)
    _stats(c)
    ms = c["members"]
    lead = r.choice(range(min(8, n)))                         # the leader is not always the top trophy player
    ms[0], ms[lead] = ms[lead], ms[0]
    for m in ms:
        m["r"] = "member"
    ms[0]["r"], ms[0]["tn"] = "leader", max(ms[0]["tn"], 60)
    co = r.randint(1, 3) if lvl <= 2 else r.randint(2, 4)
    rest = [i for i in range(1, n)]
    for i in sorted(rest[:18], key=lambda i: r.random())[:co]:
        ms[i]["r"] = "coLeader"
        ms[i]["tn"] = max(ms[i]["tn"], 40)
    el = int(n * r.uniform(.2, .3))
    rest = sorted([m for m in ms if m["r"] == "member" and m["tn"] >= 8], key=lambda m: -(m["dn"] / 40 + m["ws"] / 12 + m["tn"] + r.random() * 30))
    for m in rest[:el]:
        m["r"] = "admin"
    c["members"] = ms
    _stats(c)


def _warlog(r, c, lvl):
    rate = LV[lvl]["stars"]
    rate = .12 + .8 * rate if lvl < 4 else rate - .02                # win rate of the clan from the strength
    total = r.randint(35, 80)
    log, hot = [], 0.0
    for k in range(min(total, 30)):
        hot = hot * .6 + r.uniform(-.09, .09)                        # a little momentum: streaks happen
        win = r.random() < min(.95, max(.04, rate + hot))
        res = 1 if win else 0
        if r.random() < .04:
            res = 2
        size = r.choice([15, 15, 15, 20, 25, 30]) if lvl >= 3 else r.choice([10, 15, 15, 20])
        a = max(3 * size * .35, 3 * size * (LV[lvl]["stars"] * r.uniform(.75, 1.1)))
        cs = int(min(3 * size, a if res == 1 else a * .8))
        os_ = int(min(3 * size, cs + r.randint(1, 5) if res == 0 else cs - r.randint(1, 6) if res == 1 else cs))
        os_ = max(0, min(3 * size, os_))
        cd, od = round(min(100, 62 + cs / (3 * size) * 37 + r.uniform(-3, 3)), 1), round(min(100, 62 + os_ / (3 * size) * 37 + r.uniform(-3, 3)), 1)
        log.append([res, cs, os_, cd, od, size, r.choice(OPP)])
    wins_log = sum(1 for e in log if e[0] == 1)
    older = total - len(log)
    ww = wins_log + round(older * min(.95, rate))
    wl = total - ww - sum(1 for e in log if e[0] == 2)
    st = 0
    for e in log:
        if e[0] == 1:
            st += 1
        else:
            break
    return log, ww, max(0, wl), st


def build(tag, name, level, badge="", cc=None, wk=None, fk="pool"):
    """One full bot clan (profile + members). Same tag + level always gives the same clan."""
    r = _rng("bot2", tag)
    wk = week_of() if wk is None else wk
    if not cc:
        cc = "IN" if r.random() < .68 else r.choice(OTHER_CC)
    tamil = cc in ("IN", "LK")
    lo, hi = {1: (35, 46), 2: (36, 47), 3: (38, 48), 4: (40, 49), 5: (42, 50), 6: (44, 50), 7: (46, 50)}[level]
    n = r.randint(lo, hi)
    used, members = set(), []
    for j in range(n):
        th = _th_pick(r, level)
        rushed = r.random() < (.10 if level >= 5 else .15) and th >= 13
        members.append(_player(r, f"#BOT{tag[4:]}{j:02d}", _name(r, used, tamil if r.random() < .93 else not tamil), th, rushed))
    age = max(.5, r.uniform(.6, 2.6) + (level - 1) * .38 + r.uniform(-.3, .3))
    created = (datetime.date(2026, 12, 1) - datetime.timedelta(days=int(age * 365))).isoformat()
    c = dict(tag=tag, name=name, level=level, badge=badge, cc=cc, members=members, bot=True, ver=VER, wk=wk, nx=n, cr=created)
    _assign(r, c)
    ms = c["members"]
    med = sorted(m["tr"] for m in ms)[len(ms) // 4]
    clan_level = int(round(7 + level * 1.4 + age * 1.3 + r.uniform(-2.5, 2.5)))
    log, ww, wl, st = _warlog(r, c, level)
    lo_th = min(m["th"] for m in ms)
    freq = "always" if level >= 5 else r.choice(["always", "always", "twice", "once"]) if level >= 3 else r.choice(["twice", "twice", "once"])
    i = {7: 16, 6: 15, 5: 14, 4: 12, 3: 11, 2: 10, 1: 9}[level] + r.randint(-1, 1)
    c.update(
        desc=_desc(r, level, tamil), clanLevel=max(10, min(28, clan_level)), reqTh=max(9, min(18, lo_th + (1 if level >= 6 else 0) - r.randint(0, 1))),
        reqTr=int(max(1200, med * (.55 + level * .04)) // 50 * 50), wf=freq, loc=COUNTRY.get(cc, "International"), lang=r.choice(LANG.get(cc, ["English"])),
        ww=ww, wl=wl, wst=st, cwl=CWL[max(0, min(len(CWL) - 1, i + r.randint(-1, 1) if level < 7 else 16 + r.randint(0, 1)))],
        ch=max(5, min(10, 4 + int(level * .6 + age * .9 + r.uniform(-.5, .7)))), wlog=log)
    c["badge"] = badge_for(tag, c["clanLevel"]) or badge  # the clan-level-correlated badge picture (img/clanlv/)
    return c


def make(fk, i, level):
    """A new bot clan for a place that has no pool clan left (same tag formula as always)."""
    r = _rng("bot", fk, i)
    tag = "#BOT" + hashlib.sha256(f"{fk}|{i}".encode()).hexdigest()[:6].upper()
    name = f"{r.choice(CITY)} {r.choice(TAIL_C)}" if r.random() < .6 else f"{r.choice(FIRST)} {r.choice(SECOND)}"
    return build(tag, name, level)


def _pool_levels(n=POOL):
    return _mix(n, "pool")


def upgrade(B):
    """Old bots.json (5 levels, plain members) -> v2 profiles. Tags, names, badges stay; a bot that is in a plan keeps its place."""
    plv = _pool_levels(max(POOL, len(B["pool"])))
    wk = week_of()
    for k, t in enumerate(B["pool"]):
        b = B["bots"].get(t)
        if b:
            B["bots"][t] = build(t, b["name"], plv[k], b.get("badge", ""), None, wk)
    for t, b in list(B["bots"].items()):
        if b.get("ver") != VER:
            B["bots"][t] = build(t, b["name"], OLD_REMAP.get(b.get("level", 4), 4), b.get("badge", ""), b.get("cc") or None, wk)
    B["ver"] = VER
    repair(B)
    return B


def ensure_pool(B=None, n=POOL):
    """The permanent pool of 250 bot clans (shown in the Teams list). Always the same clans, created once and kept in bots.json."""
    own = B is None
    B = B or load()
    if B.get("ver") != VER and B["bots"]:
        upgrade(B)
    changed = False
    if len(B["pool"]) < n:
        plv = _pool_levels(n)
        for i in range(n):
            tag = "#BOT" + hashlib.sha256(f"pool|{i}".encode()).hexdigest()[:6].upper()
            if tag not in B["pool"]:
                b = make("pool", i, plv[i])
                B["bots"].setdefault(b["tag"], b)
                B["pool"].append(b["tag"])
        B["ver"] = VER
        changed = True
    if own and changed:
        save(B)
    return B


# ---------------------------------------------------------------- weekly churn
def _new_member(r, c, j):
    th = max(11, _th_pick(r, c["level"]) - r.choice([0, 1, 1, 2]))
    tamil = c["cc"] in ("IN", "LK")
    used = {m["n"] for m in c["members"]}
    m = _player(r, f"#BOT{c['tag'][4:]}{j:02d}", _name(r, used, tamil), th, r.random() < .2 and th >= 13, tenure=0)
    m.update(tr=int(m["tr"] * r.uniform(.85, .97)), dn=0, rc=0, ws=0, wp=1 if r.random() < .8 else 0, sk=r.choice(["n", "n", "w", "s"]))
    m["lb"] = _labels(r, m)
    _fix_pref(m)
    return m


def _churn(c):
    c["wk"] += 1
    r = _rng("churn", c["tag"], c["wk"])
    ms, lvl = c["members"], c["level"]
    for m in ms:
        m["tn"] += 1
        m["tr"] = max(1800, m["tr"] + r.randint(-90, 120))
        if r.random() < .05 and m["th"] < 19:                      # a town hall upgrade, the heroes start lower
            m["th"] += 1
            m["hr"] = _heroes(r, m["th"], True)
            m["xp"] += r.randint(8, 14)
            if m["th"] == 19:
                m["sd"] = r.randrange(4)
        else:
            m["hr"] = [min(cap, h + (1 if r.random() < .25 else 0)) for h, cap in zip(m["hr"], HERO_CAPS.get(m["th"], HERO_CAPS[11]))]
        if m["dn"] or m["rc"]:
            m["dn"] = int(m["dn"] * r.uniform(.7, 1.25))
            m["rc"] = int(m["rc"] * r.uniform(.7, 1.25))
        m["ws"] += r.randint(0, 6) if m["wp"] else 0
        _fix_pref(m)
    k = r.randint(2, 3) if lvl <= 2 else r.randint(1, 2) if lvl >= 6 else r.randint(1, 3)
    leavers = [m for m in ms if m["r"] in ("member", "admin")]
    r.shuffle(leavers)
    for m in leavers[:k]:
        ms.remove(m)
    for _ in range(k):
        ms.append(_new_member(r, c, c["nx"]))
        c["nx"] += 1
    el = [m for m in ms if m["r"] == "admin"]
    best = sorted([m for m in ms if m["r"] == "member" and m["tn"] >= 8], key=lambda m: -(m["dn"] / 40 + m["ws"] / 12 + m["tn"]))
    if best and len(el) < len(ms) * .3 and r.random() < .7:        # a good active member becomes an Elder
        best[0]["r"] = "admin"
    if r.random() < .03 and c["clanLevel"] < 28:
        c["clanLevel"] += 1
    _stats(c)


def weekly(B=None, now=None, save_it=True):
    """Move every bot clan to the current week (1-3 members change each week). Call it from the hourly job; it is a no-op inside the same week."""
    own = B is None
    B = B or load()
    cur = week_of(now)
    moved = 0
    for c in B["bots"].values():
        if c.get("ver") != VER:
            continue
        if cur - c["wk"] > 12:
            c["wk"] = cur - 12
        while c["wk"] < cur:
            _churn(c)
            moved += 1
    if moved and own and save_it:
        save(B)
    return moved


def _grow(b, size):
    """A war of 50 needs 50 members: a clan below that takes new members first (kept, so it stays the same)."""
    r = _rng("grow", b["tag"], size)
    while len(b["members"]) < min(50, size):
        b["members"].append(_new_member(r, b, b["nx"]))
        b["nx"] += 1
    _stats(b)


# ---------------------------------------------------------------- last seen (an IST day)
def last_seen(tag, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    ist = now.astimezone(IST)
    h, we = ist.hour, ist.weekday() >= 5
    r = _rng("seen", tag, int(now.timestamp() // 900))
    on = (.34 if we else .26) if 18 <= h < 24 else (.17 if we else .12) if 12 <= h < 18 else (.12 if we else .08) if 8 <= h < 12 else .05 if 5 <= h < 8 else .02
    x = r.random()
    if x < on:
        return "Active recently"
    if x < on + .08:
        return f"{r.randint(5, 55)}m ago"
    if 18 <= h < 24:
        return f"{r.randint(1, 3)}h ago" if x < .72 else f"{r.randint(4, 12)}h ago" if x < .93 else f"{r.randint(1, 3)}d ago"
    if h < 6:
        return f"{r.randint(3, 6)}h ago" if x < .85 else f"{r.randint(7, 14)}h ago" if x < .96 else f"{r.randint(1, 3)}d ago"
    return f"{r.randint(1, 8)}h ago" if x < .85 else f"{r.randint(1, 3)}d ago"


# ---------------------------------------------------------------- the pool is taken by tournaments
def _used(B, month, extra=()):
    """Every bot already placed in a tournament of this month (plans + the registration ramp + `extra`): a clan plays one tournament per month."""
    u = set(extra)
    for k, pl in B["plan"].items():
        if k.endswith("@" + month):
            u |= {p["tag"] for p in pl}
    for k, pl in (B.get("ramp") or {}).get("joined", {}).items():
        if k.endswith("@" + month):
            u |= {p["tag"] for p in pl}
    return u


def _take(B, fk, i, lvl, extra=()):
    """A bot for a place in one tournament: an unused pool clan of that strength (a clan plays one tournament per month), else a new one."""
    used = _used(B, fk.split("@")[-1], extra)
    ensure_pool(B)
    for want in (lvl, None):
        for t in B["pool"]:
            if t not in used and (want is None or B["bots"][t]["level"] == want):
                return B["bots"][t]
    b = make(fk, i, lvl)
    B["bots"][b["tag"]] = b
    return b


def repair(B):
    """The registration ramp of the old version could give one clan to several tournaments of a month (or twice to one). Every double is
    replaced by a free pool clan of the same strength (the registration is still open, so nothing played is changed)."""
    R = (B.get("ramp") or {}).get("joined", {})
    fixed = 0
    months = sorted({k.split("@")[-1] for k in R})
    for mo in months:
        seen = set()
        for k in sorted(R):
            if not k.endswith("@" + mo) or k in B["frozen"]:
                continue
            for p in R[k]:
                if p["tag"] in seen:
                    lv = (B["bots"].get(p["tag"]) or {}).get("level", 4)
                    p["tag"] = _take(B, k, len(seen), lv, extra=seen)["tag"]
                    fixed += 1
                seen.add(p["tag"])
    return fixed


def _dt(s):
    return datetime.datetime.strptime(s, UTC).replace(tzinfo=datetime.timezone.utc)


SCHEDULE_FILE = "bot_schedule.json"      # {"start": "YYYY-MM-DD" (empty = the day the ramp first ran), "bots": [day 1 total, day 2 total, ...]}
DEFAULT_RAMP = [10, 25, 50, 75, 100, 125, 150, 175, 200]


def ramp_target(B, now):
    """How many bot clans should have joined (in total, over all tournaments) by `now`. Day 1 = 10, day 2 = 25, ... then the last number stays."""
    try:
        S = json.load(open(SCHEDULE_FILE, encoding="utf-8"))
    except (OSError, ValueError):
        S = {}
    days = [int(x) for x in (S.get("bots") or DEFAULT_RAMP)]
    R = B.setdefault("ramp", {"reg": {}, "joined": {}})
    start = S.get("start") or R.setdefault("start", now[:10])
    d = (datetime.date.fromisoformat(now[:10]) - datetime.date.fromisoformat(start)).days
    return 0 if d < 0 or not days else days[min(d, len(days) - 1)]


def _known(now):
    """Every tournament that can take bots (data.json tournaments + events with a calendar month), so the new bots are spread over all of them."""
    out = {}
    try:
        cal = json.load(open("schedule.json", encoding="utf-8")).get("calendar") or {}
    except (OSError, ValueError):
        cal = {}
    try:
        for t in json.load(open("data.json", encoding="utf-8")).get("tournaments", []):
            out[f"{t['size']}@{cal.get('league') or now[:7]}"] = 8
        import ast
        for n in ast.walk(ast.parse(open("events.py", encoding="utf-8").read())):
            if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "EVT" and isinstance(n.value, ast.Call):
                for kw in n.value.keywords:
                    if cal.get(kw.arg):
                        out[f"{kw.arg}@{cal[kw.arg]}"] = ast.literal_eval(kw.value)[2]
    except (OSError, ValueError, SyntaxError, IndexError):
        pass
    return out


def ramp_tick(B, fk, cap, nreal, now):
    """Bots join the registration of random tournaments, day by day (staggered: each bot has its own join time, a few early, most in the
    last day). One global count (ramp_target) shared by every tournament. Kept in bots.json, so a bot never leaves."""
    R = B.setdefault("ramp", {"reg": {}, "joined": {}})
    for k, c in _known(now).items():
        R["reg"].setdefault(k, dict(cap=c, real=0))
    R["reg"][fk] = dict(cap=cap, real=nreal)
    joined = R["joined"]
    total = sum(len(v) for v in joined.values())
    todo = ramp_target(B, now) - total
    r = _rng("ramp", total, now[:10])
    while todo > 0:
        open_ = [(k, v["cap"] - v["real"] - len(joined.get(k, []))) for k, v in sorted(R["reg"].items())]
        open_ = [(k, n) for k, n in open_ if n > 0]
        if not open_:
            break
        k = r.choices([k for k, _ in open_], weights=[n for _, n in open_])[0]
        lv = _levels(R["reg"][k]["cap"], k)
        b = _take(B, k, len(joined.get(k, [])), lv[len(joined.get(k, [])) % R["reg"][k]["cap"]])      # (_take skips every clan of this month)
        joined.setdefault(k, []).append(dict(tag=b["tag"], at=now))
        todo -= 1
        total += 1
    return [p["tag"] for p in joined.get(fk, [])][: max(0, cap - nreal)]


def fill(key, real, cap, month, now):
    """Final clan list of one tournament. real = registered clan tags, cap = clans needed, month = 'YYYY-MM' (None = no bots),
    now = UTC string. Bots join one by one between 10:00 and 12:00 UTC on the 11th (a few earlier). At 12:00 the list is frozen."""
    real = list(real)
    if not month:
        return real
    try:
        y, m = map(int, month.split("-"))
        start = datetime.datetime(y, m, 11, 10, tzinfo=datetime.timezone.utc)
    except (ValueError, AttributeError):
        return real
    end = start + datetime.timedelta(hours=2)
    n = _dt(now)
    fk = f"{key}@{month}"
    B = load()
    if B.get("ver") != VER and B["bots"]:
        ensure_pool(B)
    elif repair(B):
        save(B)
    fr = B["frozen"].get(fk)
    if fr:
        return fr["real"] + fr["bots"]
    real = real[:cap]
    ramp = ramp_tick(B, fk, cap, len(real), now)          # bots that joined during the registration days
    if n < start:
        if ramp:
            save(B)
        return real + ramp
    ramp_plan = [dict(tag=t, at=p["at"]) for t, p in zip(ramp, B["ramp"]["joined"].get(fk, []))]
    need = cap - len(real)
    if need <= 0:
        if n >= end:
            B["frozen"][fk] = dict(real=real, bots=[])
            save(B)
        return real
    plan = B["plan"].get(fk)
    if not plan:
        r = _rng("join", fk)
        offs = sorted(r.uniform(4, 116) for _ in range(cap))        # minutes after 10:00: a few at a time, never all together
        lv = _levels(cap, fk)
        plan = B["plan"][fk] = list(ramp_plan)                       # the bots that already joined stay; the rest join on the start day
        for i in range(len(plan), cap):
            b = _take(B, fk, i, lv[i], extra=[p["tag"] for p in plan])
            plan.append(dict(tag=b["tag"], at=(start + datetime.timedelta(minutes=offs[i])).strftime(UTC)))
        save(B)
    use = plan[:need]
    if n >= end:
        B["frozen"][fk] = dict(real=real, bots=[p["tag"] for p in use])
        save(B)
        return real + [p["tag"] for p in use]
    return real + [p["tag"] for p in use if p["at"] <= now]


# ---------------------------------------------------------------- wars
def war(tag, w, now, size):
    """The simulated war of a bot in a fixture window w = (start, end) UTC strings. None while the window is still open."""
    B = load()
    b = (B["bots"]).get(str(tag).upper())
    if not b or not w or now <= w[1]:
        return None
    key = f"{str(tag).upper()}|{w[0]}|{int(size)}"
    if key in B["wars"]:                                   # a finished bot war is stored forever, like a real clan's war
        return B["wars"][key]
    if b.get("ver") != VER:
        ensure_pool(B)
        b = B["bots"][str(tag).upper()]
    _grow(b, int(size))
    res = _simulate(b, tag, w, size)
    B["wars"][key] = res
    save(B)
    return res


def _p(att_th, def_th, skill, lvl, form, hot):
    d = max(-3, min(3, att_th - def_th))
    q = Q[lvl] + .07 * d + {"s": .10, "n": 0.0, "w": -.12}.get(skill, 0) + form * .08 + hot * 2
    if def_th >= 19 and att_th < 19:
        q -= .06
    q = max(0.0, min(1.0, q))
    p3 = .9 * q ** 2.2
    p2 = (1 - p3) * min(.8, .1 + .85 * q)
    p1 = (1 - p3 - p2) * min(.9, .25 + .7 * q)
    return p3, p2, p1


def _hit(r, p3, p2, p1):
    x = r.random()
    if x < p3:
        return 3, 100.0
    if x < p3 + p2:
        return 2, float(r.randint(60, 88) if r.random() < .88 else r.randint(89, 97))
    if x < p3 + p2 + p1:
        return 1, float(r.randint(30, 49))
    return 0, float(r.randint(5, 25))


def _minutes(r, start, n):
    """Attack times (minutes after the war start, 24 h): 20-30 % soon after the start, an IST evening peak, quiet nights, a rush at the end."""
    try:
        h0 = (_dt(start).astimezone(IST).hour * 60 + _dt(start).astimezone(IST).minute)
    except (ValueError, TypeError):
        h0 = 0

    def wgt(m):
        h = ((h0 + m) // 60) % 24
        x = .15 if 1 <= h < 6 else .5 if h < 8 else .8 if h < 12 else .7 if h < 17 else 1.5 if h < 23 else .6
        if m < 90: x += 1.4
        if m > 1440 - 150: x += 1.2
        return x
    out = []
    while len(out) < n:
        m = r.randint(2, 1438)
        if r.random() < wgt(m) / 3.0:
            out.append(m)
    return out


def _simulate(b, tag, w, size):
    r = _rng("war", tag, w[0])
    lvl = b["level"]
    form = r.uniform(-1, 1)                                # every war has its own form: a good or a bad day
    if r.random() < .22:                                   # about one war in five is played one step above or below the strength
        lvl = max(1, min(7, lvl + r.choice([-1, 1])))
    hot = (_rng("hot", tag, w[0][:7], w[0][8:10]).uniform(-.04, .04))      # mild momentum inside a few days
    n = int(size)
    mem = sorted(b["members"], key=lambda m: (-m["th"], -m["xp"]))[:n]
    n = len(mem)
    drop = r.random() < .015                               # a clan that forgot the war
    skip = r.choice([0, 0, 0, .03, .06, .1])
    pool = [m["th"] for m in mem]
    defth = sorted((max(10, min(19, r.choice(pool) + r.choice([-1, 0, 0, 0, 1]))) for _ in range(n)), reverse=True)
    best = [(0, 0.0)] * n
    atk = [[] for _ in range(n)]
    left = [2] * n
    sk = lambda m: m.get("sk", "n")

    def put(i, d, pas):
        left[i] -= 1
        p3, p2, p1 = _p(mem[i]["th"], defth[d], sk(mem[i]), lvl, form, hot)
        s, p = _hit(r, p3, p2, p1)
        atk[i].append((d, s, p, pas))
        if (s, p) > best[d]:
            best[d] = (s, p)

    if not drop:
        for i in range(n):                                 # pass 1: the mirror, member i attacks base i
            if r.random() >= skip:
                put(i, i, 1)
        free = sorted([i for i in range(n) if left[i] > 0], key=lambda i: (sk(mem[i]) == "s", mem[i]["th"]), reverse=True)
        if r.random() < .05 and free:                      # one attack stays unused
            free.pop()
        for i in free:                                     # pass 2: clean up the bases that are not 3-starred yet
            open_ = [d for d in range(n) if best[d][0] < 3]
            if not open_:
                if r.random() < .6:
                    continue
                open_ = list(range(n))
            ok = [d for d in open_ if defth[d] <= mem[i]["th"] + 1] or open_
            d = r.choice(ok[:2]) if sk(mem[i]) == "w" and r.random() < .25 else ok[0] if sk(mem[i]) != "w" else ok[-1]
            put(i, d, 2)
    times = _minutes(r, w[0], sum(len(a) for a in atk))
    r.shuffle(times)
    tl = []
    for i in range(n):
        for k, a in enumerate(atk[i]):
            tl.append((times.pop() if a[3] == 1 or True else 0, i, k))
    tl.sort()
    order = {(i, k): o + 1 for o, (_, i, k) in enumerate(tl)}
    at = {(i, k): m for m, i, k in tl}
    rows = []
    for i in range(n):
        row = dict(t=mem[i]["t"], n=mem[i]["n"], h=mem[i]["th"], p=i + 1, a=[[s, p] for _, s, p, _ in atk[i]])
        if atk[i]:
            row["d"] = [[d + 1, defth[d], order[(i, k)]] for k, (d, _, _, _) in enumerate(atk[i])]
            row["m"] = [at[(i, k)] for k in range(len(atk[i]))]
        rows.append(row)
    stars = sum(s for s, _ in best)
    pct = round(sum(p for _, p in best) / n, 2) if n else 0.0
    return dict(id=w[0], battle=w[0], state="warEnded", opp="", size=n, stars=stars, pct=pct, apm=2, pl=rows, end=w[1], bot=True)


# ---------------------------------------------------------------- self test (python bots.py test)
def selftest(wars=300):
    ok = True
    print("level  target  simulated  3-star/attack")
    for lv in range(1, 8):
        sh, t3 = [], []
        for i in range(wars):
            c = build(f"#BOTT{lv}{i:04d}", "x", lv, wk=week_of())
            res = _simulate(c, c["tag"], (f"2026-12-{1 + i % 27:02d}T{(i * 7) % 24:02d}:00:00.000Z", "x"), 15)
            if not res["pl"] or not any(p["a"] for p in res["pl"]):
                continue
            sh.append(res["stars"] / (3 * res["size"]))
            t3.append(sum(1 for p in res["pl"] for a in p["a"] if a[0] == 3) / max(1, sum(len(p["a"]) for p in res["pl"])))
        avg = sum(sh) / len(sh)
        good = abs(avg - LV[lv]["stars"]) < .035
        ok &= good
        print(f"{lv} {LV[lv]['name']:<13}{LV[lv]['stars']:.2f}   {avg:.3f}   {sum(t3) / len(t3):.2f} {'OK' if good else '<-- off'}")
    a = build("#BOTTEST01", "t", 5, wk=1)
    print("deterministic clan:", a == build("#BOTTEST01", "t", 5, wk=1))
    return ok


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        sys.exit(0 if selftest() else 1)
