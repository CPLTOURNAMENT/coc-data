"""Pull real clan wars from the Clash of Clans API into data.json.

Every team in data.json that has a clan tag is checked. When its current war is against another team of
the SAME tournament, and the war size matches the tournament, the result is saved.

Environment
  COC_API_TOKEN  key from developer.clashofclans.com   (required)
  COC_API_BASE   default https://cocproxy.royaleapi.dev/v1
Usage
  python coc_sync.py                  normal run
  python coc_sync.py --file war.json --tag "#AAA"   test with a saved currentwar response for that clan tag
Standard library only.
"""
import json, os, re, sys, urllib.request, urllib.parse, datetime, calendar

BASE = os.environ.get("COC_API_BASE", "https://cocproxy.royaleapi.dev/v1")
DATA = "data.json"
ROSTER = "roster.json"
MAX_PLAYERS = 100   # kept per clan: current members first, then the most recently seen former members

def finished(m):
    return m.get("state") == "warEnded" or m.get("source") == "manual"

def winner(m):
    if m.get("ff") in ("a", "b"):              # that clan did not start its war inside the window: the other clan wins
        return "b" if m["ff"] == "a" else "a"
    if m["aStars"] != m["bStars"]:
        return "a" if m["aStars"] > m["bStars"] else "b"
    ap, bp = m.get("aPct") or 0, m.get("bPct") or 0
    return "a" if ap > bp else "b" if bp > ap else "d"

def standings(t):
    win, draw = t.get("win", 3), t.get("draw", 1)
    rows = {x["name"]: dict(team=x["name"], p=0, w=0, d=0, l=0, sf=0, sa=0, pct=0.0, pts=0) for x in t["teams"]}
    for m in t["matches"]:
        if m["stage"] != "league" or not finished(m):
            continue
        a, b = rows.get(m["a"]), rows.get(m["b"])
        if not a or not b:
            continue
        w = winner(m)
        for r, own, opp, pc, res in ((a, m["aStars"], m["bStars"], m.get("aPct") or 0, "a"), (b, m["bStars"], m["aStars"], m.get("bPct") or 0, "b")):
            r["p"] += 1; r["sf"] += own; r["sa"] += opp; r["pct"] += pc
            if w == "d": r["d"] += 1; r["pts"] += draw
            elif w == res: r["w"] += 1; r["pts"] += win
            else: r["l"] += 1
    return sorted(rows.values(), key=lambda r: (-r["pts"], -(r["sf"] - r["sa"]), -r["sf"], -(r["pct"] / r["p"] if r["p"] else 0)))

def classify(t, a, b):
    pair = frozenset((a, b))
    league = [m for m in t["matches"] if m["stage"] == "league"]
    if pair not in {frozenset((m["a"], m["b"])) for m in league}:
        return "league"
    n = len(t["teams"])
    if sum(1 for m in league if finished(m)) < n * (n - 1) // 2:
        return "extra"
    top = [r["team"] for r in standings(t)[:4]]
    sf_pairs = [frozenset((top[0], top[3])), frozenset((top[1], top[2]))]
    sf = [m for m in t["matches"] if m["stage"] == "SF"]
    if pair in sf_pairs and not any(frozenset((m["a"], m["b"])) == pair for m in sf):
        return "SF"
    done = [m for m in sf if finished(m)]
    if len(done) >= 2 and not any(m["stage"] == "F" for m in t["matches"]):
        w = [m["a"] if winner(m) != "b" else m["b"] for m in done]
        if pair == frozenset(w):
            return "F"
    return "extra"

def api(path):
    token = os.environ.get("COC_API_TOKEN")
    if not token:
        sys.exit("Set COC_API_TOKEN")
    req = urllib.request.Request(BASE + path, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def players(side, opp=None):
    """Compact player rows: t=tag n=name h=town hall p=map position a=[[stars, destruction %], ...]
    d=[[defender map position, defender town hall, attack order], ...] (same order as a; only when the opponent is known)."""
    info = {m.get("tag"): (m.get("mapPosition"), m.get("townhallLevel")) for m in ((opp or {}).get("members") or [])}
    out = []
    for m in sorted(side.get("members") or [], key=lambda m: m.get("mapPosition") or 0):
        atk = m.get("attacks") or []
        row = dict(t=m.get("tag"), n=m.get("name"), h=m.get("townhallLevel"), p=m.get("mapPosition"),
                   a=[[x.get("stars", 0), x.get("destructionPercentage", 0)] for x in atk],
                   s=[x.get("duration") for x in atk])
        if opp is not None and atk:
            row["d"] = [[info.get(x.get("defenderTag"), (None, None))[0], info.get(x.get("defenderTag"), (None, None))[1], x.get("order")] for x in atk]
        out.append(row)
    return out

def schedule(names):
    """Round robin (circle method): 8 clans give 7 rounds of 4 wars."""
    arr, n, rounds = list(names), len(names), []
    for _ in range(n - 1):
        rounds.append([(arr[i], arr[n - 1 - i]) for i in range(n // 2)])
        arr = [arr[0]] + [arr[-1]] + arr[1:-1]
    return rounds

import bots, hubsync

CLANS = "clans.txt"

ACTIVE_SIZES = (15, 20, 25, 30, 40, 50)       # the league formats (config.js CPL_KEEP shows the same ones)
FIRST_CYCLE = "2027-03"                       # first MSK Trophy qualification month; then every 3 months (Mar, Jun, Sep, Dec)
_RC = {}

def auto_calendar(S, now=None):
    """Everything runs by itself every month: the league month is the current UTC month (leagues start on the 11th, 12:00 UTC), the Trophy cycle is the
    latest Mar / Jun / Sep / Dec. A month typed by an admin still counts, but only for the future (an old month is ignored)."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    cal = S.setdefault("calendar", {})
    cur = f"{now.year}-{now.month:02d}"
    if not cal.get("league") or cal["league"] < cur:
        cal["league"] = cur
    y, m = now.year, max([q for q in (3, 6, 9, 12) if q <= now.month] or [0])
    if m == 0:
        y, m = y - 1, 12
    wc = f"{y}-{m:02d}"
    if wc >= FIRST_CYCLE and (not cal.get("wc") or cal["wc"] < wc):
        cal["wc"] = wc
    cal.setdefault("slot", 12)
    return S

def sched():
    return auto_calendar(json.load(open("schedule.json", encoding="utf-8")))

REGIONS_FROM = "2026-12"                       # first month of the regional leagues

def regions_on():
    """Regional leagues are on from REGIONS_FROM. calendar.regions = false in schedule.json switches them off (one league per size, as before)."""
    try:
        cal = sched().get("calendar") or {}
        return bool(cal.get("regions", True)) and cal.get("league", "") >= REGIONS_FROM
    except (OSError, ValueError):
        return False

def _regions():
    try:
        import regions                     # regions.py: the 6 regions and their countries
        return regions
    except ImportError:
        return None

def region_for(tag, hint=None, D=None):
    """The region of a clan: the one saved on its entry, else the country of the clan in the game. None when unknown."""
    R = _regions()
    if not R:
        return None
    if hint in R.REGIONS:
        return hint
    cache = D.setdefault("regionOf", {}) if D is not None else _RC
    if tag not in cache:
        try:
            loc = ((api(f"/clans/{urllib.parse.quote(tag)}") or {}).get("location") or {}).get("name") or ""
        except Exception:
            return None
        alias = {"United States": "United States of America", "Czech Republic": "Czechia (Czech Republic)", "Czechia": "Czechia (Czech Republic)", "Vatican City": "Holy See (Vatican City)", "Russian Federation": "Russia"}
        r = R.region_of(alias.get(loc, loc))
        if not r:
            return None
        cache[tag] = r
    return cache[tag]

def _key(size, tag, hint, D):
    """Where a clan is listed: its size, or region:size when the regional leagues are on."""
    if not (regions_on() and str(size).isdigit() and int(size) in ACTIVE_SIZES):
        return str(size)
    r = region_for(tag, hint, D)
    return f"{r}:{size}" if r else None

def write_region_files(D):
    """data.json stays the one file every script reads. The website reads a small copy per region (data_<region>.json): that region's leagues
    plus Academy and the shared parts, about 1/6 of the size. A file is written only when its content changed."""
    R = _regions()
    if not R or not any(t.get("region") for t in D.get("tournaments", [])):
        return
    base = {k: v for k, v in D.items() if k != "tournaments"}
    for r in R.REGIONS:
        part = dict(base, tournaments=[t for t in D["tournaments"] if not t.get("region") or t["region"] == r])
        txt = json.dumps(part, ensure_ascii=False, separators=(",", ":"))
        fn = f"data_{r}.json"
        try:
            same = open(fn, encoding="utf-8").read() == txt
        except OSError:
            same = False
        if not same:
            open(fn, "w", encoding="utf-8").write(txt)

def tkey(t):
    return f"{t['region']}:{t['size']}" if t.get("region") else str(t["size"])

def _put(fn, obj):
    """Write a JSON file only when its content changed (no git commit noise)."""
    d = os.path.dirname(fn)
    if d:
        os.makedirs(d, exist_ok=True)
    txt = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    try:
        if open(fn, encoding="utf-8").read() == txt:
            return
    except OSError:
        pass
    open(fn, "w", encoding="utf-8").write(txt)

def write_split_files(D):
    """data.json stays the full file (backup, ranking, Excel scripts). The website home page reads summary.json (no player details)
    and the player details per tournament from p<size>.json (or p<region>_<size>.json): { match id: pl }."""
    base = {k: v for k, v in D.items() if k != "tournaments"}
    light = []
    for t in D.get("tournaments", []):
        pl, ms = {}, []
        for m in t.get("matches") or []:
            ms.append({k: v for k, v in m.items() if k != "pl"})     # match without player details
            if m.get("pl") is not None:
                pl[str(m["id"])] = m["pl"]                           # player details by match id
        light.append(dict(t, matches=ms))
        _put("p%s.json" % tkey(t).replace(":", "_"), pl)            # p15.json (or puscpl_15.json)
    _put("summary.json", dict(base, tournaments=light))

# ---- home.json: what the Home page needs from the player details (Top attackers, Top performers, Member of the week, news) ----
# Same maths as board() / awards() / X.mvp in the site JS, so Home needs no p<id>.json files at all.
def _finished(m):
    return m.get("state") == "warEnded" or m.get("source") == "manual"

def _tl(t):
    return f"Academy {t['size']}v{t['size']}" if int(t["size"]) <= 10 else f"League {t['size']}v{t['size']}"

def _board(tours):
    P = {}
    for t in tours:
        for m in t.get("matches") or []:
            if not m.get("pl"):
                continue
            fin = _finished(m)
            for side in ("a", "b"):
                team = m.get(side)
                for p in (m["pl"].get(side) or []):
                    k = p.get("t") or p.get("n")
                    r = P.get(k)
                    if r is None:
                        r = P[k] = {"key": k, "tag": p.get("t"), "name": p.get("n"), "clans": [], "th": 0, "wars": 0, "att": 0,
                                    "stars": 0, "three": 0, "perfect": 0, "pctSum": 0, "missed": 0, "best": 0}
                    r["name"] = p.get("n")
                    r["th"] = max(r["th"], p.get("h") or 0)
                    cl = f"{team} ({_tl(t)})"
                    if cl not in r["clans"]:
                        r["clans"].append(cl)
                    ws = 0
                    for a in (p.get("a") or []):
                        sc, pc = a[0], a[1]
                        r["att"] += 1; r["stars"] += sc; ws += sc
                        if sc == 3: r["three"] += 1
                        if pc >= 100: r["perfect"] += 1
                        r["pctSum"] += pc
                    r["wars"] += 1
                    if fin:
                        r["missed"] += max(0, (m.get("apm") or 2) - len(p.get("a") or []))
                    r["best"] = max(r["best"], ws)
    rows = list(P.values())
    for r in rows:
        r["avg"] = r["pctSum"] / r["att"] if r["att"] else 0
    rows.sort(key=lambda r: (-r["stars"], -r["three"], -r["avg"], (r["name"] or "").lower()))
    return rows

def _pick(b, fn, mn):
    best = None
    for r in b:
        if r["att"] < (mn or 1):
            continue
        v = fn(r)
        if not v > 0:
            continue
        if best is None or v > best[0] or (v == best[0] and r["stars"] > best[1]["stars"]):
            best = (v, r)
    return best[1] if best else None

def _slim(rows):
    out, seen = [], set()
    for r in rows:
        if r and r["key"] not in seen:
            seen.add(r["key"]); out.append(r)
    out.sort(key=lambda r: (-r["stars"], -r["three"], -r["avg"], (r["name"] or "").lower()))
    return out

def write_home_file(D):
    tours = D.get("tournaments", [])
    b = _board(tours)
    # Top attackers (5), news (25) and every award winner, so the Home page maths gives the same answer as with all the details
    win = [_pick(b, f, mn) for f, mn in ((lambda r: r["stars"], 0), (lambda r: r["three"], 0), (lambda r: r["avg"], 4), (lambda r: r["best"], 0), (lambda r: r["perfect"], 0))]
    rows = _slim(b[:25] + win)
    # Member of the week: the last 7 days (same rule as X.mvp in extra.js)
    mvp = None
    def ts_(m):
        try:
            return datetime.datetime.fromisoformat(str(m.get("startTime") or "").replace("Z", "+00:00")).timestamp() * 1000
        except Exception:
            return None
    dated = [ts_(m) for t in tours for m in (t.get("matches") or []) if m.get("pl") and ts_(m) is not None]
    if dated:
        now = datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000
        now = now - now % 3600000      # rounded down to the hour, so home.json does not change (and commit) on every 5 minute sync
        latest = max(dated)
        ref = now if now - latest < 7 * 864e5 else latest
        frm = ref - 7 * 864e5
        wk = [dict(t, matches=[m for m in (t.get("matches") or []) if ts_(m) is not None and frm <= ts_(m) <= ref]) for t in tours]
        wb = _board(wk)
        if wb:
            sm = [_pick(wb, lambda r: r["three"], 1), _pick(wb, lambda r: r["avg"], 2), _pick(wb, lambda r: r["perfect"], 1)]
            mvp = {"from": int(frm), "ref": int(ref), "rows": _slim([wb[0]] + sm)}
    _put("home.json", {"updated": D.get("updated"), "rows": rows, "mvp": mvp})

def read_clans(D=None):
    """clans.txt: one line per clan, '<war size> <clan tag>', for example  10 #ULC9JGVL . Lines starting with // are notes."""
    out = {}
    try:
        lines = open(CLANS, encoding="utf-8").read().splitlines()
    except FileNotFoundError:
        return web_entries(out, D)
    for ln in lines:
        ln = ln.strip()
        if not ln or ln.startswith("//"):
            continue
        parts = ln.split()
        if parts:
            parts[0] = parts[0].lower().split("v")[0]
        if len(parts) < 2 or not parts[0].isdigit():
            print(f"  clans.txt: skipped '{ln}'")
            continue
        hint, R = None, _regions()
        if R and len(parts) >= 3 and parts[-1].lower() in R.REGIONS:       # optional last word: the region code, for example  30 #TAG sacpl
            hint = parts.pop().lower()
        tag = parts[-1].upper()
        if not tag.startswith("#"):
            tag = "#" + tag
        k = _key(parts[0], tag, hint, D)
        if k is None:
            print(f"  clans.txt: {tag} has no region yet (add the region code at the end of its line)")
            continue
        out.setdefault(k, [])
        if tag not in out[k]:
            out[k].append(tag)
    return web_entries(out, D)

def web_entries(out, D=None):
    """Clans approved on the website (Firebase 'entries'). Needs firebase.projectId in config.js. A clan can be in only one tournament,
    and a tournament holds at most 8 clans. Any problem is printed and ignored, clans.txt still works."""
    try:
        pid = re.search(r'projectId:\s*"([^"]+)"', open("config.js", encoding="utf-8").read())
    except OSError:
        pid = None
    if not pid:
        return out
    url = f"https://firestore.googleapis.com/v1/projects/{pid.group(1)}/databases/(default)/documents/entries?pageSize=300"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "msk-sync"})
        docs = json.load(urllib.request.urlopen(req, timeout=25)).get("documents", [])
    except Exception as e:
        print("  website entries: could not read (", str(e)[:80], ")")
        docs = []
    have = {t for v in out.values() for t in v}
    unverified = {c["tag"].upper() for c in hubsync.fetch() if not hubsync.verified(c)}   # the code is not in the clan description yet
    for d in sorted(docs, key=lambda x: x.get("createTime", "")):
        f = d.get("fields", {})
        tag = (f.get("tag", {}).get("stringValue") or "").upper()
        size = str(f.get("size", {}).get("integerValue") or f.get("size", {}).get("stringValue") or "")
        if not tag.startswith("#") or not size.isdigit() or int(size) > 9000 or tag in have:   # sizes above 9000 are World Cup / Knockout (events.py)
            continue
        if tag in unverified:
            print(f"  website entries: {tag} is not verified yet, skipped")
            continue
        if size in ACADEMY_SIZES and sum(len(out.get(s, [])) for s in ACADEMY_SIZES) >= ACADEMY_TOTAL:
            print(f"  website entries: the Academy is full ({ACADEMY_TOTAL} clans), {tag} skipped")
            continue
        key = _key(size, tag, (f.get("region") or {}).get("stringValue"), D)
        if key is None:
            print(f"  website entries: {tag} has no region, skipped")
            continue
        if len(out.get(key, [])) >= 8:
            print(f"  website entries: {key} is full, {tag} skipped")
            continue
        out.setdefault(key, []).append(tag)
        have.add(tag)
        print(f"  website entry: {tag} joined the {size} vs {size} tournament")
    try:                                                          # clans registered in the Clan hub: the captain chose a CPL size there
        month = (sched().get("calendar") or {}).get("league") or ""
    except (OSError, ValueError):
        month = ""
    for hc in hubsync.fetch():
        tag, size = hc["tag"].upper(), str(hubsync.choice(hc, month, "cpl", "") or "")
        if not size.isdigit() or int(size) <= ACADEMY_MAX or int(size) > 50 or tag in have or not hubsync.plays(hc, month) or not hubsync.verified(hc):
            continue
        key = _key(size, tag, None, D)
        if key is None or len(out.get(key, [])) >= 8:
            print(f"  clan hub: {key or 'no region'} is full or unknown, {tag} skipped")
            continue
        out.setdefault(key, []).append(tag)
        have.add(tag)
        print(f"  clan hub: {tag} joined the {size} vs {size} tournament")
    return out

def sync_clans(D):
    """Teams come from clans.txt (only tags). Names are read from the game. Fixtures are rebuilt when the clan list changes."""
    wanted = read_clans(D)
    try:
        S = sched()
    except (FileNotFoundError, ValueError):
        S = {}
    nowz = datetime.datetime.now(datetime.timezone.utc).strftime(UTC_FMT)
    month = (S.get("calendar") or {}).get("league") or nowz[:7]
    R = _regions()
    if regions_on() and R:                                       # one league per region and format (36 when all 6 formats are open)
        D["tournaments"] = [t for t in D["tournaments"] if t.get("region") or t["size"] not in ACTIVE_SIZES]
        have = {tkey(t) for t in D["tournaments"]}
        for r in R.REGIONS:
            for s in ACTIVE_SIZES:
                if f"{r}:{s}" not in have:
                    D["tournaments"].append(dict(id=f"{r}-{s}", size=s, region=r, name=f"{s} vs {s}", win=3, draw=1, teams=[], matches=[], fixtures=[]))
        D["tournaments"].sort(key=lambda t: t["size"])
    for t in D["tournaments"]:                                   # bots fill the empty places on the 11th, 10:00-12:00 UTC
        k = tkey(t)
        busy = qualified_tags(month) if t["size"] > ACADEMY_MAX else set()
        if busy and k in wanted:
            wanted[k] = [x for x in wanted[k] if x not in busy]
        full = bots.fill(k, wanted.get(k, []), 8, month if t["size"] > ACADEMY_MAX else None, nowz, 11, taken=busy, mins=180)   # leagues: bots fill on the 11th (registration closes 12:00 UTC). Academy: no bots, no fixed date
        if full:
            wanted[k] = full
        elif busy:
            wanted.pop(k, None)
    stale = [t for t in D["tournaments"] if t.get("registered") and not wanted.get(tkey(t))]   # the last registered clan cancelled
    for t in stale:
        t.pop("registered", None)
    if not wanted:
        return bool(stale)
    acad = sorted({t for s in ACADEMY_SIZES for t in wanted.get(s, []) if not bots.is_bot(t)})
    changed = bool(stale) or D.get("academy") != acad           # clans of the Academy: they need an admin to join CPL, Trophy or Internal
    D["academy"] = acad
    for t in D["tournaments"]:
        tags = wanted.get(tkey(t))
        if not tags:
            continue
        if len(tags) < 8:
            print(f"  {t['size']}v{t['size']}: {len(tags)} clans so far, 8 are needed. The league starts when the 8th clan joins.")
            oldr = {x.get("tag", "").upper(): x for x in t.get("registered", [])}
            reg = []
            for tag in tags:
                if bots.is_bot(tag):
                    b = bots.info(tag) or {}
                    reg.append(dict(name=b.get("name", tag), tag=tag, badge=b.get("badge", ""), bot=True, lvl=b.get("level", 3)))
                    continue
                try:
                    info = api(f"/clans/{urllib.parse.quote(tag)}")
                    reg.append(dict(name=info.get("name") or tag, tag=tag, badge=(info.get("badgeUrls") or {}).get("medium", "")))
                except Exception as e:
                    print(f"  clan {tag}: {e}")
                    reg.append(oldr.get(tag) or dict(name=tag, tag=tag, badge=""))
            if reg != t.get("registered"):
                t["registered"] = reg
                changed = True
            continue
        t.pop("registered", None)
        old = {x.get("tag", "").upper(): x["name"] for x in t["teams"] if x.get("tag")}
        oldbadge = {x.get("tag", "").upper(): x.get("badge", "") for x in t["teams"] if x.get("tag")}
        teams, used = [], set()
        for tag in tags[:8]:
            badge = oldbadge.get(tag, "")
            if bots.is_bot(tag):
                b = bots.info(tag) or {}
                name = b.get("name", tag)
                if name in used:
                    name = f"{name} {tag}"
                used.add(name)
                teams.append(dict(name=name, tag=tag, badge=b.get("badge", ""), bot=True, lvl=b.get("level", 3)))
                continue
            try:
                info = api(f"/clans/{urllib.parse.quote(tag)}")
                name = info.get("name") or old.get(tag) or tag
                badge = (info.get("badgeUrls") or {}).get("medium") or badge
            except Exception as e:
                print(f"  clan {tag}: {e}")
                name = old.get(tag) or tag
            if name in used:
                name = f"{name} {tag}"
            used.add(name)
            teams.append(dict(name=name, tag=tag, badge=badge))
        if len(tags) > 8:
            print(f"  {t['size']}v{t['size']}: only the first 8 clans are used")
        if teams == t["teams"]:
            continue
        rename = {old[x["tag"]]: x["name"] for x in teams if x["tag"] in old and old[x["tag"]] != x["name"]}
        for m in t["matches"]:
            m["a"], m["b"] = rename.get(m["a"], m["a"]), rename.get(m["b"], m["b"])
        t["teams"] = teams
        names = [x["name"] for x in teams]
        if len(names) % 2 == 0 and len(names) >= 2 and {n for f in t.get("fixtures", []) for n in (f["a"], f["b"])} != set(names):
            t["fixtures"] = [dict(round=r, a=a, b=b, date="") for r, ps in enumerate(schedule(names), 1) for a, b in ps]
        changed = True
        print(f"  {t['size']}v{t['size']}: {', '.join(names)}")
    return changed

def iso(t):
    """20261129T100000.000Z -> 2026-11-29T10:00:00.000Z (other formats are left as they are)."""
    t = t or ""
    if len(t) >= 15 and t[8] == "T" and t[:8].isdigit():
        return f"{t[:4]}-{t[4:6]}-{t[6:8]}T{t[9:11]}:{t[11:13]}:{t[13:]}"
    return t

def side_record(war, n):
    """Score of OUR clan in its own war, counting only the top n bases (map position 1..n) when the war is bigger than n."""
    clan, opp = war["clan"], war["opponent"]
    if war.get("teamSize") == n:
        return clan.get("stars", 0), round(clan.get("destructionPercentage", 0), 2), players(clan, opp)
    mine = [m for m in clan.get("members") or [] if (m.get("mapPosition") or 999) <= n]
    top_def = {m["tag"] for m in opp.get("members") or [] if (m.get("mapPosition") or 999) <= n}
    mine_tags = {m["tag"] for m in mine}
    best = {}
    for m in clan.get("members") or []:
        if m["tag"] not in mine_tags:
            continue
        for x in m.get("attacks") or []:
            d = x.get("defenderTag")
            if d in top_def:
                v = (x.get("stars", 0), x.get("destructionPercentage", 0))
                if d not in best or v > best[d]:
                    best[d] = v
    stars = sum(v[0] for v in best.values())
    pct = round(sum(v[1] for v in best.values()) / n, 2)
    return stars, pct, players(dict(members=mine), opp)

IST = datetime.timedelta(0)          # every fixture date and time is UTC (the name stays so nothing else has to change)
UTC_FMT = "%Y-%m-%dT%H:%M:%S.000Z"

def window(date, start, end):
    """Fixture time window (UTC, as typed by the admin) as two UTC ISO strings. If end is not after start it is the next day."""
    try:
        s = datetime.datetime.strptime(f"{date} {start}", "%Y-%m-%d %H:%M")
        e = datetime.datetime.strptime(f"{date} {end}", "%Y-%m-%d %H:%M")
    except (ValueError, TypeError):
        return None
    if e <= s:
        e += datetime.timedelta(days=1)
    return (s - IST).strftime(UTC_FMT), (e - IST).strftime(UTC_FMT)

def slot_window(date, slot):
    """A UTC slot (a UTC date and the start hour 0, 6, 12 or 18; six hours long) as the UTC date/start/end the site stores."""
    try:
        s = datetime.datetime.strptime(date, "%Y-%m-%d") + datetime.timedelta(hours=int(slot))
    except (ValueError, TypeError):
        return None
    s, e = s + IST, s + IST + datetime.timedelta(hours=6)
    return dict(date=s.strftime("%Y-%m-%d"), start=s.strftime("%H:%M"), end=e.strftime("%H:%M"))

def auto_window(S, index):
    """The regular schedule: round 1 on auto.start, then a new round every auto.every days, always in the same UTC slot."""
    a = S.get("auto") or {}
    try:
        d = datetime.datetime.strptime(a["start"], "%Y-%m-%d") + datetime.timedelta(days=int(a.get("every", 2)) * index)
        return slot_window(d.strftime("%Y-%m-%d"), int(a.get("slot", 12)))
    except (KeyError, ValueError, TypeError):
        return None

LEAGUE_DAYS = [11, 13, 15, 17, 19, 21, 23]      # rounds 1-7 of every league month
LEAGUE_SF, LEAGUE_F = 25, 27

# ---------- Academy (5v5 and 10v10): friendly wars only. NO fixed dates: an admin / co-admin approves the clans and sets the date and time of every round ----------
ACADEMY_MAX = 10                                  # war sizes up to this are Academy
ACADEMY_SIZES = ("5", "10")
ACADEMY_PER = 8                                   # clans in each Academy format
ACADEMY_TOTAL = 32                                # most clans in the Academy together
ACADEMY_START = {5: 11, 10: 21}                   # no longer used for dates (the admin sets them); kept so old calls still work
def qualified_tags(month):
    """Clans locked into CPL 30v30, CPL 15v15 or the qualification of this month. They play no regional league (same days, same clan war)."""
    try:
        lk = json.load(open("rank_lock.json", encoding="utf-8")).get(month) or {}
    except (OSError, ValueError, AttributeError):
        return set()
    return {t for k in ("cpl30", "cpl15", "wc") for t in (lk.get(k) or [])}

def academy_days(S, size):
    """(days of rounds 1-7, semi-final day, final day). 5v5: 11-17, 19, 20. 10v10: 21-27, 29, 30 (in February: 19-25, 27, 28)."""
    import calendar
    s0 = ACADEMY_START.get(int(size), 21)
    try:
        y, mo = map(int, ((S.get("calendar") or {}).get("league") or "").split("-"))
        last = calendar.monthrange(y, mo)[1]
    except (AttributeError, ValueError):
        last = 31
    if int(size) == 10 and last < 30:                     # February has no 29th/30th: the whole 10v10 starts earlier so that it still has 7 rounds + SF + F
        s0 -= 30 - last
    return [s0 + i for i in range(7)], s0 + 8, s0 + 9 if s0 + 9 <= last else last

def academy_window(date):
    """Academy fixture window: the friendly war must start 00:00-03:00 UTC (see academy_ok)."""
    return dict(date=date, start="00:00", end="03:00") if date else None

def _utc(s):
    return datetime.datetime.strptime(s[:15], "%Y%m%dT%H%M%S")

def friendly(war):
    """A regular war always has 23 h preparation and 24 h battle. A friendly war has the times its leaders chose."""
    try:
        s, e = _utc(war["startTime"]), _utc(war["endTime"])
    except (KeyError, ValueError, TypeError):
        return False
    long_battle = abs((e - s).total_seconds() - 24 * 3600) <= 900
    try:
        p = _utc(war["preparationStartTime"])
    except (KeyError, ValueError, TypeError):
        return not long_battle
    return not (abs((s - p).total_seconds() - 23 * 3600) <= 900 and long_battle)

def academy_ok(war):
    """Academy rules: a FRIENDLY war (not a regular war, not CWL) whose battle lasts one day at most. The time it must be started in is the fixture window
    that the admin / co-admin chose for that round (rebuild_matches counts only the war a clan starts inside the window)."""
    if not friendly(war):
        return False
    try:
        st, en = _utc(war["startTime"]), _utc(war["endTime"])
    except (KeyError, ValueError, TypeError):
        return False
    return (en - st).total_seconds() <= 24 * 3600 + 900


def month_date(S, day):
    m = (S.get("calendar") or {}).get("league")
    try:
        y, mo = map(int, m.split("-"))
        return "%04d-%02d-%02d" % (y, mo, day)
    except (AttributeError, ValueError):
        return None

def apply_schedule(D):
    """schedule.json (written by the admin page) gives each fixture its date and time window, and the knockout windows."""
    try:
        S = sched()
    except (FileNotFoundError, ValueError):
        return False
    changed = False
    for t in D["tournaments"]:
        tags = {x["name"]: (x.get("tag") or "").upper() for x in t["teams"]}
        sch = (S.get("fixtures") or {}).get(str(t["size"]), {})
        rounds = (S.get("rounds") or {}).get(str(t["size"]), {})
        for f in t.get("fixtures", []):
            k = "|".join([str(f["round"])] + sorted([tags.get(f["a"], ""), tags.get(f["b"], "")]))
            x = sch.get(k)
            r = rounds.get(str(f["round"])) or {}
            if r.get("date") and r.get("slot") is not None:        # one date and UTC slot for the whole round (the admin sets it)
                x = slot_window(r["date"], r["slot"]) or x
            # Academy: no automatic dates. Only the date and time that an admin / co-admin sets (round schedule) count.
            if not x and t["size"] > ACADEMY_MAX and month_date(S, 11):                 # monthly calendar: round 1 on the 11th, then every 2 days
                rd = int(f["round"])
                if 1 <= rd <= 7:
                    x = slot_window(month_date(S, LEAGUE_DAYS[rd - 1]), (S.get("calendar") or {}).get("slot", 12))
            if not x and S.get("auto") and t["size"] > ACADEMY_MAX:                            # regular schedule (every round, same slot)
                x = auto_window(S, int(f["round"]) - 1)
            if not x and t["size"] <= ACADEMY_MAX:                 # Academy without an admin date: no date at all (an old automatic date is removed)
                x = dict(date="", start="", end="")
            if not x:
                continue
            for kk in ("date", "start", "end"):
                if f.get(kk, "") != x.get(kk, ""):
                    f[kk] = x.get(kk, "")
                    changed = True
        ko = (S.get("knockout") or {}).get(str(t["size"]))
        if ko is not None and t["size"] <= ACADEMY_MAX:       # Academy: a missing semi-final or final time stays empty
            ko = {**dict(SF=dict(date="", start="", end=""), F=dict(date="", start="", end="")), **ko}
        if ko is None and t["size"] <= ACADEMY_MAX:
            ko = dict(SF=dict(date="", start="", end=""), F=dict(date="", start="", end=""))   # Academy: the admin / co-admin sets the semi-final and final times
        elif ko is None and month_date(S, 25):
            sl = (S.get("calendar") or {}).get("slot", 12)
            ko = dict(SF=slot_window(month_date(S, LEAGUE_SF), sl), F=slot_window(month_date(S, LEAGUE_F), sl))
        if ko is not None and t.get("knockout") != ko:
            t["knockout"] = ko
            changed = True
    return changed

def record(D, tournament, team, war):
    """Save our clan's own war (against any opponent). Preparation counts as 'started'. Returns True when data.json changed."""
    if war.get("state") not in ("preparation", "inWar", "warEnded"):
        return False
    n = tournament["size"]
    if (war.get("teamSize") or 0) < n:
        print(f"  skip: {team['name']} war is {war.get('teamSize')}v{war.get('teamSize')}, tournament is {n}v{n}")
        return False
    if n <= ACADEMY_MAX and not academy_ok(war):
        print(f"  skip: {team['name']} war is not an Academy friendly war (friendly war, battle one day at most)")
        return False
    if n > ACADEMY_MAX and friendly(war):                   # leagues and CPL: normal clan wars only (23 h preparation + 24 h battle)
        print(f"  skip: {team['name']} war is a friendly war, leagues and CPL count normal clan wars only")
        return False
    stars, pct, pl = side_record(war, n)
    rec = dict(id=iso(war.get("preparationStartTime") or war.get("startTime")), battle=iso(war.get("startTime")), state=war["state"],
               opp=(war.get("opponent") or {}).get("name"), size=war.get("teamSize"), stars=stars, pct=pct, apm=war.get("attacksPerMember", 2), pl=pl)
    if war.get("endTime"):
        rec["end"] = iso(war["endTime"])     # used by the site's "war ends in" countdown
    lst = D.setdefault("clanwars", {}).setdefault(team["tag"].upper(), [])
    old = next((x for x in lst if x["id"] == rec["id"]), None)
    if old == rec:
        return False
    if old:
        old.update(rec)
    else:
        lst.append(rec)
        print(f"  new war: {team['name']} vs {rec['opp']} ({rec['state']}): {stars} stars")
    lst.sort(key=lambda x: x["id"])
    return True

def rebuild_matches(D):
    """A fixture with a time window counts the war each clan STARTS inside that window. A clan that has not started shows 0 stars
    until the other clan's war has ended. Fixtures without a window fall back to: round r = the r-th war of each clan (8 = semi-final, 9 = final)."""
    now = datetime.datetime.now(datetime.timezone.utc).strftime(UTC_FMT)
    changed = False
    try:
        OV = sched().get("overrides") or {}
    except (FileNotFoundError, ValueError):
        OV = {}
    for t in D["tournaments"]:
        tag = {x["name"]: (x.get("tag") or "").upper() for x in t["teams"]}
        cw = D.get("clanwars", {})
        def seq(team, k):
            lst = cw.get(tag.get(team), [])
            return lst[k - 1] if len(lst) >= k else None
        def inwin(team, w):
            x = next((x for x in cw.get(tag.get(team), []) if w[0] <= x["id"] <= w[1]), None)
            if x is None and bots.is_bot(tag.get(team)):
                x = bots.war(tag.get(team), w, now, t["size"])      # a bot's war is simulated
            return x
        def override(m):
            o = OV.get(m["id"])
            if o:
                m.update(aStars=int(o.get("aStars", m["aStars"])), bStars=int(o.get("bStars", m["bStars"])),
                         aPct=float(o.get("aPct", m["aPct"] or 0)), bPct=float(o.get("bPct", m["bPct"] or 0)), state="warEnded", ov=True)
                m.pop("ff", None)
            return m
        def make(stage, a, b, key_, w=None, k=None):
            if w:
                wa, wb = inwin(a, w), inwin(b, w)
                if not wa and not wb:
                    if now <= w[1]:
                        return None                 # window still open
            else:
                wa, wb = seq(a, k), seq(b, k)
                if not wa or not wb:
                    return None
            ended = lambda x: x is None or x["state"] == "warEnded"
            done = ended(wa) and ended(wb) and bool((wa and wb) or (w and now > w[1]))
            side = lambda x: (x["stars"], x["pct"], x["pl"]) if x else (0, 0, [])
            (sa, pa, la), (sb, pb, lb) = side(wa), side(wb)
            m = dict(id=f"{t['id']}-{stage}-{key_}", a=a, b=b, aStars=sa, bStars=sb, aPct=pa, bPct=pb, stage=stage,
                     state="warEnded" if done else "inWar", startTime=min([x["id"] for x in (wa, wb) if x] or [w[0]]), source="api",
                     apm=(wa or wb or {}).get("apm", 2), pl=dict(a=la, b=lb))
            ends = [x["end"] for x in (wa, wb) if x and x.get("end")]
            if ends:
                m["endTime"] = max(ends)
            ws = [x for x in (wa, wb) if x]
            m["phase"] = "battle" if any(x["state"] == "inWar" for x in ws) else "prep" if any(x["state"] == "preparation" for x in ws) else "ended"
            bs = [x["battle"] for x in ws if x["state"] == "preparation" and x.get("battle")]
            if bs:
                m["warStart"] = min(bs)                 # battle day starts (preparation ends)
            if w and bool(wa) != bool(wb) and now <= w[1]:
                m["wait"] = "b" if wa else "a"          # this clan has not started yet, the window is still open
            if w and now > w[1] and bool(wa) != bool(wb):
                m["ff"] = "b" if wa else "a"      # window closed and one clan never started: forfeit
                m["state"] = "warEnded" if ended(wa) and ended(wb) else m["state"]
            return override(m)
        built = []
        for f in t.get("fixtures", []):
            w = window(f.get("date"), f.get("start"), f.get("end"))
            m = make("league", f["a"], f["b"], f"{f['round']}-{f['a']}-{f['b']}", w, f["round"])
            if not m and f"{t['id']}-league-{f['round']}-{f['a']}-{f['b']}" in OV:
                m = override(dict(id=f"{t['id']}-league-{f['round']}-{f['a']}-{f['b']}", a=f["a"], b=f["b"], aStars=0, bStars=0, aPct=0, bPct=0,
                                  stage="league", state="warEnded", startTime=(w[0] if w else now), source="api", apm=2, pl=dict(a=[], b=[])))
            if m:
                built.append(m)
        total = len(t.get("fixtures", []))
        lg = [m for m in built if finished(m)]
        if total and len(lg) == total:
            ko = t.get("knockout") or {}
            kw = lambda name: window((ko.get(name) or {}).get("date"), (ko.get(name) or {}).get("start"), (ko.get(name) or {}).get("end"))
            top = [r["team"] for r in standings(dict(t, matches=lg))[:4]]
            sf = [m for m in (make("SF", top[0], top[3], "1v4", kw("SF"), 8), make("SF", top[1], top[2], "2v3", kw("SF"), 8)) if m]
            built += sf
            if len(sf) == 2 and all(finished(m) for m in sf):
                wn = [m["b"] if winner(m) == "b" else m["a"] for m in sf]       # a draw: the higher seed goes through
                wn.sort(key=top.index)
                fm = make("F", wn[0], wn[1], "final", kw("F"), 9)
                if fm:
                    built.append(fm)
        new = [m for m in t["matches"] if m.get("source") == "manual"] + built
        if json.dumps(new, sort_keys=True) != json.dumps(t["matches"], sort_keys=True):
            t["matches"] = new
            changed = True
    return changed

def update_roster(D, force=False):
    """Once a day: read every clan's member list and keep up to 100 players per clan (roster.json)."""
    now = datetime.datetime.now(datetime.timezone.utc)
    try:
        R = json.load(open(ROSTER, encoding="utf-8"))
    except FileNotFoundError:
        R = dict(updated=None, clans={})
    if not force and R["updated"] and (now - datetime.datetime.fromisoformat(R["updated"])).total_seconds() < 86400:
        return False
    today, done = now.date().isoformat(), set()
    for t in D["tournaments"]:
        for tm in t["teams"]:
            tag = (tm.get("tag") or "").upper()
            if not tag or tag in done:
                continue
            done.add(tag)
            if bots.is_bot(tag):                      # a bot clan: its members come from bots.json (kept forever), no API call
                bi = bots.info(tag) or {}
                c = R["clans"].setdefault(tag, dict(name=tm["name"], players={}))
                c["name"], c["bot"] = tm["name"], True
                for m in bi.get("members", []):
                    p = c["players"].setdefault(m["t"], dict(first=today))
                    p.update(n=m["n"], h=m["th"], role=m["r"], last=today, active=True, bot=True)
                continue
            try:
                items = api(f"/clans/{urllib.parse.quote(tag)}/members").get("items", [])
            except Exception as e:
                print(f"  roster {tm['name']} ({tag}): {e}")
                continue
            c = R["clans"].setdefault(tag, dict(name=tm["name"], players={}))
            c["name"] = tm["name"]
            for p in c["players"].values():
                p["active"] = False
            for m in items:
                p = c["players"].setdefault(m["tag"], dict(first=today))
                p.update(n=m.get("name"), h=m.get("townHallLevel"), role=m.get("role"), last=today, active=True)
            keep = sorted(c["players"].items(), key=lambda kv: (not kv[1]["active"], [-ord(ch) for ch in kv[1]["last"]]))[:MAX_PLAYERS]
            c["players"] = dict(keep)
    R["updated"] = now.isoformat(timespec="minutes")
    json.dump(R, open(ROSTER, "w", encoding="utf-8"), ensure_ascii=False)
    print("roster.json updated")
    return True

def main():
    D = json.load(open(DATA, encoding="utf-8"))
    args = sys.argv[1:]
    changed = False
    if "--file" in args:
        war = json.load(open(args[args.index("--file") + 1], encoding="utf-8"))
        tag = args[args.index("--tag") + 1]
        for t in D["tournaments"]:
            tm = next((x for x in t["teams"] if x.get("tag", "").upper() == tag.upper()), None)
            if tm:
                changed |= record(D, t, tm, war)
        changed |= apply_schedule(D)
        changed |= rebuild_matches(D)
    else:
        cache = {}
        changed |= sync_clans(D)
        changed |= apply_schedule(D)
        for t in D["tournaments"]:
            for tm in t["teams"]:
                if not tm.get("tag") or bots.is_bot(tm["tag"]):
                    continue
                try:
                    if tm["tag"] not in cache:
                        cache[tm["tag"]] = api(f"/clans/{urllib.parse.quote(tm['tag'])}/currentwar")
                    changed |= record(D, t, tm, cache[tm["tag"]])
                except Exception as e:
                    print(f"  {tm['name']} ({tm['tag']}): {e}  (403 = the war log is private, or the API key is not allowed for this IP)")
        changed |= rebuild_matches(D)
        update_roster(D)
    if changed:
        D["updated"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes")
        json.dump(D, open(DATA, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print("data.json updated")
    else:
        print("No changes")
    write_region_files(D)
    write_split_files(D)
    write_home_file(D)

if __name__ == "__main__":
    main()
