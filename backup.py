"""Backup of all records in one Excel workbook (TCPL_backup.xlsx).

Commands
  python backup.py archive [--season 2026-11]   close a season: save its team and player records into history.json,
                                               then clear the finished wars so the next season starts empty.
                                               Without --season, the previous calendar month is used.
  python backup.py build                        write TCPL_backup.xlsx from history.json, roster.json and data.json

Workbook sheets
  Clan Rosters   up to 100 players per clan (current members first, then former members)
  Team Registry  up to 100 teams per tournament (every team that ever played)
  <season>       one sheet per season, e.g. 2026-11: team records, then player records
  Current        the season in progress (wars not archived yet)
  ALL RECORDS    every season merged: team totals, then player totals
Needs: pip install openpyxl
"""
import os, json, sys, datetime
from coc_sync import standings, winner, finished, schedule

DATA, HIST, ROSTER, OUT = "data.json", "history.json", "roster.json", "TCPL_backup.xlsx"
MAX_PLAYERS, MAX_TEAMS = 100, 100

def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default

def save(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)

def prev_month(today=None):
    d = (today or datetime.date.today()).replace(day=1) - datetime.timedelta(days=1)
    return d.strftime("%Y-%m")

def next_month(season):
    y, m = map(int, season.split("-"))
    return f"{y + (m == 12)}-{m % 12 + 1:02d}"

# ---------------------------------------------------------------- records of one season
def season_rows(D, season):
    teams, players = [], []
    for t in D["tournaments"]:
        ms = [m for m in t["matches"] if finished(m)]
        if not ms:
            continue
        label = f"{t['size']} vs {t['size']}"
        st = standings(dict(t, matches=ms))
        pos = {r["team"]: i + 1 for i, r in enumerate(st)}
        pts = {r["team"]: r["pts"] for r in st}
        fin = [m for m in ms if m["stage"] == "F"]
        champ = runner = None
        if fin:
            f = fin[-1]
            champ = f["a"] if winner(f) != "b" else f["b"]
            runner = f["b"] if champ == f["a"] else f["a"]
        semis = {n for m in ms if m["stage"] == "SF" for n in (m["a"], m["b"])}
        for x in t["teams"]:
            n = x["name"]
            mine = sorted((m for m in ms if n in (m["a"], m["b"])), key=lambda m: m.get("startTime") or "")
            if not mine:
                continue
            r = dict(season=season, tournament=label, team=n, tag=x.get("tag", ""), bot=bool(x.get("bot")), wars=0, w=0, d=0, l=0, sf=0, sa=0,
                     best=0, bigwin=0, bestpct=0.0, pts=pts.get(n, 0), pos=pos.get(n), titles=int(n == champ),
                     result="Champion" if n == champ else "Runner-up" if n == runner else "Semi-final" if n in semis else "League")
            for m in mine:
                me = "a" if m["a"] == n else "b"
                op = "b" if me == "a" else "a"
                w = winner(m)
                a, b = m[me + "Stars"], m[op + "Stars"]
                r["wars"] += 1; r["sf"] += a; r["sa"] += b
                r["d" if w == "d" else "w" if w == me else "l"] += 1
                r["best"] = max(r["best"], a)
                if a - b > r["bigwin"] and w == me:
                    r["bigwin"] = a - b
                r["bestpct"] = max(r["bestpct"], m.get(me + "Pct") or 0)
            teams.append(r)
        P = {}
        for m in ms:
            for side in "ab":
                for p in (m.get("pl") or {}).get(side, []):
                    k = (p.get("t") or p["n"], m[side])
                    r = P.setdefault(k, dict(season=season, tournament=label, clan=m[side], player=p["n"], tag=p.get("t", ""), th=0,
                                             wars=0, att=0, stars=0, three=0, perfect=0, pct=0.0, missed=0, best=0))
                    r["th"] = max(r["th"], p.get("h") or 0)
                    r["wars"] += 1
                    ws = 0
                    for s, pc in p["a"]:
                        r["att"] += 1; r["stars"] += s; ws += s; r["pct"] += pc
                        r["three"] += s == 3; r["perfect"] += pc >= 100
                    r["missed"] += max(0, (m.get("apm") or 2) - len(p["a"]))
                    r["best"] = max(r["best"], ws)
        players += sorted(P.values(), key=lambda r: (-r["stars"], -r["three"], -(r["pct"] / r["att"] if r["att"] else 0)))
    return teams, players

# ---------------------------------------------------------------- merge of all seasons
def merge_teams(rows):
    M = {}
    for r in rows:
        m = M.setdefault((r["tournament"], r["team"]), dict(r, season="", seasons=0, wars=0, w=0, d=0, l=0, sf=0, sa=0, best=0, bigwin=0, bestpct=0.0, pts=0, titles=0, pos=None, result=""))
        m["seasons"] += 1; m["tag"] = r["tag"] or m["tag"]
        for k in ("wars", "w", "d", "l", "sf", "sa", "pts", "titles"):
            m[k] += r[k]
        for k in ("best", "bigwin", "bestpct"):
            m[k] = max(m[k], r[k])
    return sorted(M.values(), key=lambda r: (r["tournament"], -r["titles"], -r["w"], -(r["sf"] - r["sa"])))

def merge_players(rows):
    M = {}
    for r in rows:
        m = M.setdefault(r["tag"] or r["player"], dict(r, season="", tournament="", seasons=0, wars=0, att=0, stars=0, three=0, perfect=0, pct=0.0, missed=0, best=0, th=0))
        m["seasons"] += 1; m["player"] = r["player"]; m["clan"] = r["clan"]; m["tournament"] = r["tournament"]
        for k in ("wars", "att", "stars", "three", "perfect", "pct", "missed"):
            m[k] += r[k]
        m["best"] = max(m["best"], r["best"]); m["th"] = max(m["th"], r["th"])
    return sorted(M.values(), key=lambda r: (-r["stars"], -r["three"], -(r["pct"] / r["att"] if r["att"] else 0)))

# ---------------------------------------------------------------- registry (up to 100 teams per tournament)
def update_registry(H, D, season):
    for t in D["tournaments"]:
        lst = H["registry"].setdefault(t["id"], [])
        for x in t["teams"]:
            if x["name"].startswith("Team ") and not x.get("tag"):
                continue                      # placeholder name, not a real team yet
            e = next((e for e in lst if e["name"] == x["name"] or (x.get("tag") and e.get("tag") == x["tag"])), None)
            if e:
                e.update(name=x["name"], tag=x.get("tag") or e.get("tag", ""), last=season)
                if x.get("bot"):
                    e["bot"] = True
            else:
                lst.append(dict(name=x["name"], tag=x.get("tag", ""), first=season, last=season, **({"bot": True} if x.get("bot") else {})))
        if len(lst) > MAX_TEAMS:
            lst.sort(key=lambda e: e["last"], reverse=True)
            print(f"Registry of {t['size']} vs {t['size']} is over {MAX_TEAMS} teams: oldest teams dropped from the backup list")
            del lst[MAX_TEAMS:]

# ---------------------------------------------------------------- commands
def archive(season):
    D = load(DATA, None)
    H = load(HIST, dict(seasons=[], registry={}))
    teams, players = season_rows(D, season)
    if not teams:
        print(f"No finished wars for {season}. Nothing archived.")
        if D and D.get("season") == season:
            D["season"] = next_month(season)
            save(DATA, D)
            print(f"Season label moved to {D['season']}.")
        return
    H["seasons"] = [s for s in H["seasons"] if s["season"] != season] + [dict(season=season, teams=teams, players=players)]
    H["seasons"].sort(key=lambda s: s["season"])
    update_registry(H, D, season)
    save(HIST, H)
    build(f"seasons/TCPL_{season}.xlsx", D, dict(seasons=[], registry={}))   # this season's own Excel file, kept forever
    for t in D["tournaments"]:               # start the next season: keep wars that are still running
        t["matches"] = [m for m in t["matches"] if not finished(m)]
    D["clanwars"] = {k: [w for w in v if w["state"] != "warEnded"] for k, v in D.get("clanwars", {}).items()}
    D["season"] = next_month(season)
    for t in D["tournaments"]:               # the new season needs new dates: clear the old windows
        for f in t.get("fixtures", []):
            for k in ("date", "start", "end"):
                f.pop(k, None)
        t.pop("knockout", None)
    try:                                      # schedule.json: keep clan profiles and stream links, drop dates and manual scores
        S = load("schedule.json", {})
        S["fixtures"], S["knockout"], S["overrides"] = {}, {}, {}
        save("schedule.json", S)
    except Exception as e:
        print("  schedule.json not cleared:", e)
    save(DATA, D)
    print(f"Archived {season}: {len(teams)} team rows, {len(players)} player rows. data.json cleared for {D['season']}.")

def build(out=None, D=None, H=None, pad=False):
    out = out or OUT
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    D = D or load(DATA, dict(tournaments=[]))
    H = H or load(HIST, dict(seasons=[], registry={}))
    R = load(ROSTER, dict(clans={}))
    cur_label = D.get("season") or datetime.date.today().strftime("%Y-%m")
    cur_t, cur_p = season_rows(D, cur_label)
    update_registry(H, D, cur_label)
    wb = openpyxl.Workbook(); wb.remove(wb.active)
    HEAD = PatternFill("solid", fgColor="1F2A44"); SEC = PatternFill("solid", fgColor="E9ECF2")

    def block(ws, row, title, cols, data):
        ws.cell(row, 1, title).font = Font(bold=True, size=13)
        for j, (h, _) in enumerate(cols, 1):
            c = ws.cell(row + 1, j, h); c.font = Font(bold=True, color="FFFFFF"); c.fill = HEAD; c.alignment = Alignment(horizontal="center")
        for i, r in enumerate(data):
            for j, (_, f) in enumerate(cols, 1):
                ws.cell(row + 2 + i, j, f(r))
        return row + 2 + len(data) + 2

    def widths(ws, n=14, first=22):
        for j in range(1, 20):
            ws.column_dimensions[get_column_letter(j)].width = first if j in (1, 2, 3, 4) else n

    avg = lambda r: round(r["pct"] / r["att"], 1) if r["att"] else 0
    TEAM = [("Season", lambda r: r["season"]), ("Tournament", lambda r: r["tournament"]), ("Team", lambda r: r["team"]), ("Clan tag", lambda r: r["tag"]), ("Bot", lambda r: "BOT" if r.get("bot") else ""),
            ("Wars", lambda r: r["wars"]), ("W", lambda r: r["w"]), ("D", lambda r: r["d"]), ("L", lambda r: r["l"]),
            ("Win %", lambda r: round(r["w"] / r["wars"] * 100) if r["wars"] else 0), ("Stars for", lambda r: r["sf"]), ("Stars against", lambda r: r["sa"]),
            ("Best war stars", lambda r: r["best"]), ("Biggest win", lambda r: r["bigwin"]), ("Best destruction %", lambda r: round(r["bestpct"], 1)),
            ("League pts", lambda r: r["pts"]), ("League pos", lambda r: r["pos"]), ("Result", lambda r: r["result"]), ("Titles", lambda r: r["titles"])]
    PLAYER = [("Season", lambda r: r["season"]), ("Tournament", lambda r: r["tournament"]), ("Clan", lambda r: r["clan"]), ("Player", lambda r: r["player"]),
              ("Player tag", lambda r: r["tag"]), ("Bot", lambda r: "BOT" if str(r["tag"]).upper().startswith("#BOT") else ""), ("TH", lambda r: r["th"]), ("Wars", lambda r: r["wars"]), ("Attacks", lambda r: r["att"]), ("Stars", lambda r: r["stars"]),
              ("3-star attacks", lambda r: r["three"]), ("100% hits", lambda r: r["perfect"]), ("Avg destruction %", avg), ("Missed attacks", lambda r: r["missed"]), ("Best war stars", lambda r: r["best"])]

    # 1. clan rosters, up to 100 players each
    ws = wb.create_sheet("Clan Rosters")
    rows, over = [], []
    for tag, c in R.get("clans", {}).items():
        ps = sorted(c["players"].items(), key=lambda kv: (not kv[1]["active"], [-ord(ch) for ch in kv[1]["last"]]))[:MAX_PLAYERS]
        rows += [dict(clan=c["name"], ctag=tag, ptag=k, **v) for k, v in ps]
    block(ws, 1, f"Clan rosters (up to {MAX_PLAYERS} players per clan)", [
        ("Clan", lambda r: r["clan"]), ("Clan tag", lambda r: r["ctag"]), ("Player", lambda r: r["n"]), ("Player tag", lambda r: r["ptag"]),
        ("TH", lambda r: r["h"]), ("Role", lambda r: r["role"]), ("Status", lambda r: "Active" if r["active"] else "Former"),
        ("First seen", lambda r: r["first"]), ("Last seen", lambda r: r["last"])], rows)
    widths(ws, 14, 24); ws.freeze_panes = "A3"

    # 2. team registry, up to 100 teams per tournament
    ws = wb.create_sheet("Team Registry")
    rr = [dict(t=f"{t['size']} vs {t['size']}", **e) for t in D["tournaments"] for e in sorted(H["registry"].get(t["id"], []), key=lambda e: e["name"])[:MAX_TEAMS]]
    block(ws, 1, f"Team registry (up to {MAX_TEAMS} teams per tournament)", [
        ("Tournament", lambda r: r["t"]), ("Team", lambda r: r["name"]), ("Clan tag", lambda r: r["tag"]), ("First season", lambda r: r["first"]), ("Last season", lambda r: r["last"])], rr)
    widths(ws, 14, 24); ws.freeze_panes = "A3"

    # 3. one sheet per season
    for s in H["seasons"]:
        ws = wb.create_sheet(s["season"])
        nxt = block(ws, 1, f"Season {s['season']}: team records", TEAM, s["teams"])
        block(ws, nxt, f"Season {s['season']}: player records", PLAYER, s["players"])
        widths(ws)
    if cur_t:
        ws = wb.create_sheet("Current")
        nxt = block(ws, 1, f"Season {cur_label} (in progress): team records", TEAM, cur_t)
        block(ws, nxt, f"Season {cur_label} (in progress): player records", PLAYER, cur_p)
        widths(ws)

    # 4. everything merged
    ws = wb.create_sheet("ALL RECORDS", 0)
    all_t = [r for s in H["seasons"] for r in s["teams"]] + cur_t
    all_p = [r for s in H["seasons"] for r in s["players"]] + cur_p
    seasons = [s["season"] for s in H["seasons"]] + ([cur_label] if cur_t else [])
    ws.cell(1, 1, f"All seasons merged: {', '.join(seasons) or 'no data yet'}").font = Font(bold=True, size=14)
    TM = [("Seasons", lambda r: r["seasons"])] + [c for c in TEAM if c[0] not in ("Season", "League pos", "Result")]
    PM = [("Seasons", lambda r: r["seasons"])] + [c for c in PLAYER if c[0] not in ("Season",)]
    nxt = block(ws, 3, "Team records, all seasons", TM, merge_teams(all_t))
    block(ws, nxt, "Player records, all seasons", PM, merge_players(all_p))
    widths(ws)

    # 5. live sheets: raw API data (Wars, Scoreboard) + Excel formulas for everything else
    import live_book
    info = live_book.add_live(wb, D, pad=pad)
    for i, name in enumerate(info["order"], 1):
        wb.move_sheet(name, offset=(i) - wb.sheetnames.index(name))
    wb.calculation.fullCalcOnLoad = True
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    wb.save(out)
    print(f"{out} written: {', '.join(wb.sheetnames)}")

def gsheet(template=False):
    """Writes wars.csv, scoreboard.csv, players.csv (raw API data) and, once, a Google Sheets template whose raw sheets IMPORTDATA them."""
    import csv, openpyxl
    tmp = "_gs_tmp.xlsx"
    build(tmp, pad=True)
    wb = openpyxl.load_workbook(tmp); os.remove(tmp)
    spec = {"Wars": ("wars.csv", 12), "Scoreboard": ("scoreboard.csv", 14), "PlayerCalc": ("players.csv", 3)}
    for name, (fn, ncol) in spec.items():
        ws = wb[name]
        # one pass over the sheet: ws[r] / ws.max_row scan every cell on each call (hours on 60,000 rows)
        rows = [list(v) for v in ws.iter_rows(max_col=ncol, values_only=True) if v[0] not in (None, "")]
        with open(fn, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([["" if v is None else v for v in r] for r in rows])
        print(f"{fn}: {len(rows) - 1} rows")
        if template or not os.path.exists("TCPL_google_template.xlsx"):
            for r in range(1, len(rows) + 1):
                for j in range(1, ncol + 1): ws.cell(r, j).value = None
            ws["A1"] = f'=IMPORTDATA(Settings!$B$5&"/{fn}")'
    if template or not os.path.exists("TCPL_google_template.xlsx"):
        wb.save("TCPL_google_template.xlsx"); print("TCPL_google_template.xlsx written")

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["archive"]:
        archive(a[a.index("--season") + 1] if "--season" in a and a[a.index("--season") + 1] != "auto" else prev_month())
    elif a[:1] == ["gsheet"]:
        gsheet("--template" in a)
    elif a[:1] == ["build"]:
        build()
    else:
        print(__doc__)
