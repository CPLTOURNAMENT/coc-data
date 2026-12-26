"""Formula-driven sheets of the TCPL workbook.

The script writes only RAW data from the Clash of Clans API:
  Wars        one row per war (clans, stars, destruction %, stage, state)
  Scoreboard  one row per player per war (attacks: stars and destruction %)
  Fixtures    the schedule, Teams in Calc, Settings
Everything else is an Excel formula that reads those sheets: results, points, league tables, knockout,
team records, player ranking, records, fixtures status and the war scoreboard viewer.
Needs Excel 2019 / Microsoft 365 (MAXIFS) or LibreOffice.
"""
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation

HEAD = PatternFill("solid", fgColor="1F2A44")
RAW = PatternFill("solid", fgColor="EAF2FF")
TOP = PatternFill("solid", fgColor="FFF3CD")
WN_MIN, SN_MIN = 2000, 20000  # formula ranges cover at least these rows; add_live() widens them when there is more data
WN, SN = WN_MIN, SN_MIN
PADW, PADS, PADP = 400, 12000, 2000   # blank formula rows kept ready for a script that appends data (Google Sheets)
KO_ROWS = 6                   # rows of the knockout section under each league table

def w(col):  return f"Wars!${col}$2:${col}${WN}"
def sb(col): return f"Scoreboard!${col}$2:${col}${SN}"

def header(ws, row, names, start=1):
    for j, n in enumerate(names, start):
        c = ws.cell(row, j, n); c.font = Font(bold=True, color="FFFFFF"); c.fill = HEAD; c.alignment = Alignment(horizontal="center", wrap_text=True)

def widths(ws, spec):
    for k, v in spec.items():
        ws.column_dimensions[k].width = v

def add_live(wb, D, win=3, draw=1, pad=False):
    global WN, SN
    ts = D["tournaments"]
    WN = max(WN_MIN, 1 + sum(len(t["matches"]) for t in ts))
    SN = max(SN_MIN, 1 + sum(min(len((m.get("pl") or {}).get(s, [])), 50) for t in ts for m in t["matches"] for s in ("a", "b")))
    # ------------------------------------------------------------------ Settings
    st = wb.create_sheet("Settings")
    st["A1"], st["B1"] = "Points for a win", win
    st["A2"], st["B2"] = "Points for a draw", draw
    st["A3"], st["B3"] = "Season", D.get("season", "")
    st["A4"], st["B4"] = "Tournament filter used by the player tables", '=IF(Players!$B$1="All","*",Players!$B$1)'
    if pad:
        st["A5"], st["B5"] = "Site address for Google Sheets import (no slash at the end)", "https://YOUR-SITE.onrender.com"
        st["B5"].fill = RAW
    header(st, 6, ["Tournament", "War size"])
    for i, t in enumerate(ts):
        st.cell(7 + i, 1, t["id"]); st.cell(7 + i, 2, t["size"])
    for r in (1, 2, 3): st.cell(r, 2).fill = RAW
    widths(st, {"A": 44, "B": 14})
    WIN, DRAW, CRIT = "Settings!$B$1", "Settings!$B$2", "Settings!$B$4"

    # ------------------------------------------------------------------ Wars (raw + formulas)
    ws = wb.create_sheet("Wars")
    header(ws, 1, ["WarID", "Tournament", "Stage", "War start (UTC)", "Team A", "Team B", "Stars A", "Stars B", "Destruction A %", "Destruction B %", "State", "Attacks per member",
                   "Done", "Result", "Winner", "Margin A", "Margin B", "Key", "Best stars", "Best team", "Key best", "Win margin", "Margin team", "Key margin", "Best destruction", "Destr. team", "Key destr."])
    def wf(r):
        ws.cell(r, 13, f'=IF(K{r}="Final",1,0)')
        ws.cell(r, 14, f'=IF(M{r}=0,"",IF(G{r}>H{r},"A",IF(H{r}>G{r},"B",IF(I{r}>J{r},"A",IF(J{r}>I{r},"B","D")))))')
        ws.cell(r, 15, f'=IF(N{r}="A",E{r},IF(N{r}="B",F{r},IF(N{r}="D","Draw","")))')
        ws.cell(r, 16, f'=IF(N{r}="A",G{r}-H{r},0)')
        ws.cell(r, 17, f'=IF(N{r}="B",H{r}-G{r},0)')
        ws.cell(r, 18, f'=B{r}&"|"&C{r}&"|"&E{r}&"|"&F{r}')
        ws.cell(r, 19, f'=IF(M{r}=1,MAX(G{r},H{r}),0)')
        ws.cell(r, 20, f'=IF(G{r}>=H{r},E{r},F{r})')
        ws.cell(r, 21, f'=B{r}&"|"&S{r}')
        ws.cell(r, 22, f'=MAX(P{r},Q{r})')
        ws.cell(r, 23, f'=IF(P{r}>=Q{r},E{r},F{r})')
        ws.cell(r, 24, f'=B{r}&"|"&V{r}')
        ws.cell(r, 25, f'=IF(M{r}=1,MAX(I{r},J{r}),0)')
        ws.cell(r, 26, f'=IF(I{r}>=J{r},E{r},F{r})')
        ws.cell(r, 27, f'=B{r}&"|"&Y{r}')
    wars = []
    for t in ts:
        for n, m in enumerate(sorted(t["matches"], key=lambda m: m.get("startTime") or ""), 1):
            wars.append((f"{t['id']}-{n:02d}", t, m))
    for i, (wid, t, m) in enumerate(wars, 2):
        stage = m["stage"]
        vals = [wid, str(t["id"]), stage, m.get("startTime") or "", m["a"], m["b"], m["aStars"], m["bStars"], m.get("aPct"), m.get("bPct"),
                "Live" if m.get("state") == "inWar" else "Final", m.get("apm") or 2]
        for j, v in enumerate(vals, 1):
            c = ws.cell(i, j, v); c.fill = RAW
        wf(i)
    ws.freeze_panes = "A2"; widths(ws, {"A": 9, "D": 26, "E": 22, "F": 22, "O": 22})
    for j in range(2, 28):
        ws.column_dimensions[L(j)].width = ws.column_dimensions[L(j)].width or 13
    if pad:
        for r in range(2 + len(wars), PADW + 2): wf(r)
    last_war = wars[-1][0] if wars else ""

    # ------------------------------------------------------------------ Scoreboard (raw + formulas)
    sc = wb.create_sheet("Scoreboard")
    header(sc, 1, ["WarID", "Tournament", "Stage", "Clan", "Opponent", "Player", "Player tag", "TH", "Map position", "Attack 1 stars", "Attack 1 %", "Attack 2 stars", "Attack 2 %", "Seq",
                   "Stars", "Attacks used", "Destruction sum", "3-star attacks", "100% hits", "Key", "War done", "Missed attacks"])
    def sf(r):
        sc.cell(r, 15, f"=SUM(J{r},L{r})"); sc.cell(r, 16, f"=COUNT(J{r},L{r})"); sc.cell(r, 17, f"=SUM(K{r},M{r})")
        sc.cell(r, 18, f"=(J{r}=3)+(L{r}=3)"); sc.cell(r, 19, f"=(K{r}>=100)+(M{r}>=100)"); sc.cell(r, 20, f'=A{r}&"|"&N{r}')
        sc.cell(r, 21, f"=IFERROR(INDEX({w('M')},MATCH(A{r},{w('A')},0)),0)")
        sc.cell(r, 22, f"=IF(U{r}=1,MAX(0,IFERROR(INDEX({w('L')},MATCH(A{r},{w('A')},0)),2)-P{r}),0)")
    r = 2
    players = {}
    for wid, t, m in wars:
        pl = m.get("pl")
        if not pl:
            continue
        for side, base in (("a", 0), ("b", 100)):
            lst = sorted(pl.get(side, []), key=lambda p: p.get("p") or 99)[:50]
            for k, p in enumerate(lst, 1):
                at = p.get("a") or []
                row = [wid, str(t["id"]), m["stage"], m[side], m["b" if side == "a" else "a"], p.get("n"), p.get("t"), p.get("h"), p.get("p"),
                       at[0][0] if len(at) > 0 else None, at[0][1] if len(at) > 0 else None, at[1][0] if len(at) > 1 else None, at[1][1] if len(at) > 1 else None, base + k]
                for j, v in enumerate(row, 1):
                    sc.cell(r, j, v)
                sf(r)
                key = p.get("t") or p.get("n")
                players[key] = (p.get("t"), p.get("n"), f"{m[side]} ({t['size']}v{t['size']})")
                r += 1
    if pad:
        for q in range(r, PADS + 2): sf(q)
    sc.freeze_panes = "A2"; widths(sc, {"A": 9, "D": 22, "E": 22, "F": 22, "G": 14})

    # ------------------------------------------------------------------ Calc (team standings maths)
    ca = wb.create_sheet("Calc")
    header(ca, 1, ["Tournament", "Team", "Clan tag", "P", "W", "D", "L", "Stars for", "Stars against", "Diff", "Destruction sum", "Avg %", "Points", "Rank"])
    blocks = {}
    for i, t in enumerate(ts):
        r0 = 2 + i * 8; blocks[t["id"]] = r0
        for k, x in enumerate(t["teams"][:8]):
            r = r0 + k
            ca.cell(r, 1, str(t["id"])); ca.cell(r, 2, x["name"]); ca.cell(r, 3, x.get("tag", ""))
            base = f'{w("B")},$A{r},{w("C")},"league"'
            ca.cell(r, 4, f'=COUNTIFS({base},{w("M")},1,{w("E")},$B{r})+COUNTIFS({base},{w("M")},1,{w("F")},$B{r})')
            ca.cell(r, 5, f'=COUNTIFS({base},{w("N")},"A",{w("E")},$B{r})+COUNTIFS({base},{w("N")},"B",{w("F")},$B{r})')
            ca.cell(r, 6, f'=COUNTIFS({base},{w("N")},"D",{w("E")},$B{r})+COUNTIFS({base},{w("N")},"D",{w("F")},$B{r})')
            ca.cell(r, 7, f"=D{r}-E{r}-F{r}")
            ca.cell(r, 8, f'=SUMIFS({w("G")},{base},{w("M")},1,{w("E")},$B{r})+SUMIFS({w("H")},{base},{w("M")},1,{w("F")},$B{r})')
            ca.cell(r, 9, f'=SUMIFS({w("H")},{base},{w("M")},1,{w("E")},$B{r})+SUMIFS({w("G")},{base},{w("M")},1,{w("F")},$B{r})')
            ca.cell(r, 10, f"=H{r}-I{r}")
            ca.cell(r, 11, f'=SUMIFS({w("I")},{base},{w("M")},1,{w("E")},$B{r})+SUMIFS({w("J")},{base},{w("M")},1,{w("F")},$B{r})')
            ca.cell(r, 12, f"=IF(D{r}=0,0,ROUND(K{r}/D{r},2))")
            ca.cell(r, 13, f"=E{r}*{WIN}+F{r}*{DRAW}")
            a, b = r0, r0 + 7
            rng = lambda col: f"${col}${a}:${col}${b}"
            f = f'=1+COUNTIFS({rng("M")},">"&M{r})+COUNTIFS({rng("M")},M{r},{rng("J")},">"&J{r})+COUNTIFS({rng("M")},M{r},{rng("J")},J{r},{rng("H")},">"&H{r})+COUNTIFS({rng("M")},M{r},{rng("J")},J{r},{rng("H")},H{r},{rng("L")},">"&L{r})'
            if r > a:
                up = lambda col: f"${col}${a}:${col}{r - 1}"
                f += f'+COUNTIFS({up("M")},M{r},{up("J")},J{r},{up("H")},H{r},{up("L")},L{r})'
            ca.cell(r, 14, f)
    ca.freeze_panes = "A2"; widths(ca, {"B": 24})

    # ------------------------------------------------------------------ Tables (sorted by formulas) + knockout
    tb = wb.create_sheet("Tables")
    row = 1
    ko = {}
    for t in ts:
        r0 = blocks[t["id"]]; a, b = r0, r0 + 7
        cs = lambda col: f"Calc!${col}${a}:${col}${b}"
        tb.cell(row, 1, f'=Settings!$B${7 + ts.index(t)}&" vs "&Settings!$B${7 + ts.index(t)}&": "&SUM(C{row + 2}:C{row + 9})/2&" of 28 league wars played"').font = Font(bold=True, size=13)
        header(tb, row + 1, ["Pos", "Team", "P", "W", "D", "L", "Stars for", "Stars against", "Star diff", "Avg destruction %", "Points", "Semi-final spot"])
        first = row + 2
        for k in range(1, 9):
            r = row + 1 + k
            tb.cell(r, 1, k)
            for j, col in zip(range(2, 12), "BDEFGHIJLM"):
                pass
            m = f"MATCH($A{r},{cs('N')},0)"
            for j, col in ((2, "B"), (3, "D"), (4, "E"), (5, "F"), (6, "G"), (7, "H"), (8, "I"), (9, "J"), (10, "L"), (11, "M")):
                tb.cell(r, j, f"=INDEX({cs(col)},{m})")
            tb.cell(r, 12, f'=IF(AND(A{r}<=4,C{r}>0),"Top 4","")')
            if k <= 4:
                for j in range(1, 13): tb.cell(r, j).fill = TOP
        done = f"(SUM(C{first}:C{first + 7})/2>=28)"
        k0 = row + 11
        tb.cell(k0 - 1, 1, "Knockout").font = Font(bold=True)
        header(tb, k0, ["Round", "Team", "Stars", "Stars", "Team", "Winner", "War row"])
        top = lambda p: f"$B${first + p - 1}"
        tid = f'"{t["id"]}"'
        for q, (label, stage, x, y) in enumerate([("Semi-final 1 (1st v 4th)", "SF", top(1), top(4)), ("Semi-final 2 (2nd v 3rd)", "SF", top(2), top(3))]):
            rr = k0 + 1 + q
            tb.cell(rr, 1, label); tb.cell(rr, 2, f"={x}"); tb.cell(rr, 5, f"={y}")
            tb.cell(rr, 7, f'=IF({done},IFERROR(MATCH({tid}&"|{stage}|"&B{rr}&"|"&E{rr},{w("R")},0),IFERROR(MATCH({tid}&"|{stage}|"&E{rr}&"|"&B{rr},{w("R")},0),0)),0)')
        rf = k0 + 3
        tb.cell(rf, 1, "Final"); tb.cell(rf, 2, f'=IF(F{k0 + 1}="","",F{k0 + 1})'); tb.cell(rf, 5, f'=IF(F{k0 + 2}="","",F{k0 + 2})')
        tb.cell(rf, 7, f'=IF(OR(B{rf}="",E{rf}=""),0,IFERROR(MATCH({tid}&"|F|"&B{rf}&"|"&E{rf},{w("R")},0),IFERROR(MATCH({tid}&"|F|"&E{rf}&"|"&B{rf},{w("R")},0),0)))')
        for rr in (k0 + 1, k0 + 2, rf):
            tb.cell(rr, 3, f'=IF($G{rr}=0,"",IF(INDEX({w("E")},$G{rr})=B{rr},INDEX({w("G")},$G{rr}),INDEX({w("H")},$G{rr})))')
            tb.cell(rr, 4, f'=IF($G{rr}=0,"",IF(INDEX({w("E")},$G{rr})=B{rr},INDEX({w("H")},$G{rr}),INDEX({w("G")},$G{rr})))')
            tb.cell(rr, 6, f'=IF($G{rr}=0,"",INDEX({w("O")},$G{rr}))')
        tb.cell(rf + 1, 1, "Champion").font = Font(bold=True); tb.cell(rf + 1, 2, f'=IF(OR(F{rf}="",F{rf}="Draw"),"",F{rf})')
        tb.cell(rf + 2, 1, "Runner-up"); tb.cell(rf + 2, 2, f'=IF(B{rf + 1}="","",IF(B{rf + 1}=B{rf},E{rf},B{rf}))')
        ko[t["id"]] = dict(champ=f"Tables!$B${rf + 1}", runner=f"Tables!$B${rf + 2}", sf=[f"Tables!$B${k0 + 1}", f"Tables!$E${k0 + 1}", f"Tables!$B${k0 + 2}", f"Tables!$E${k0 + 2}"], done=done)
        row = rf + 5
    tb.freeze_panes = "A2"; widths(tb, {"A": 26, "B": 24, "E": 24, "F": 24})

    # ------------------------------------------------------------------ Team Records
    tr = wb.create_sheet("Team Records")
    header(tr, 1, ["Tournament", "Team", "Wars", "W", "D", "L", "Win %", "Stars for", "Stars against", "Best war stars", "Biggest win", "Best destruction %", "League pos", "Result"])
    r = 2
    for t in ts:
        for k, x in enumerate(t["teams"][:8]):
            cr = blocks[t["id"]] + k
            tr.cell(r, 1, f"=Calc!A{cr}"); tr.cell(r, 2, f"=Calc!B{cr}")
            base = f'{w("B")},$A{r},{w("M")},1'
            tr.cell(r, 3, f'=COUNTIFS({base},{w("E")},$B{r})+COUNTIFS({base},{w("F")},$B{r})')
            tr.cell(r, 4, f'=COUNTIFS({base},{w("N")},"A",{w("E")},$B{r})+COUNTIFS({base},{w("N")},"B",{w("F")},$B{r})')
            tr.cell(r, 5, f'=COUNTIFS({base},{w("N")},"D",{w("E")},$B{r})+COUNTIFS({base},{w("N")},"D",{w("F")},$B{r})')
            tr.cell(r, 6, f"=C{r}-D{r}-E{r}")
            tr.cell(r, 7, f"=IF(C{r}=0,0,D{r}/C{r})").number_format = "0%"
            tr.cell(r, 8, f'=SUMIFS({w("G")},{base},{w("E")},$B{r})+SUMIFS({w("H")},{base},{w("F")},$B{r})')
            tr.cell(r, 9, f'=SUMIFS({w("H")},{base},{w("E")},$B{r})+SUMIFS({w("G")},{base},{w("F")},$B{r})')
            tr.cell(r, 10, f'=MAX(_xlfn.MAXIFS({w("G")},{base},{w("E")},$B{r}),_xlfn.MAXIFS({w("H")},{base},{w("F")},$B{r}))')
            tr.cell(r, 11, f'=MAX(_xlfn.MAXIFS({w("P")},{w("B")},$A{r},{w("E")},$B{r}),_xlfn.MAXIFS({w("Q")},{w("B")},$A{r},{w("F")},$B{r}))')
            tr.cell(r, 12, f'=MAX(_xlfn.MAXIFS({w("I")},{base},{w("E")},$B{r}),_xlfn.MAXIFS({w("J")},{base},{w("F")},$B{r}))')
            tr.cell(r, 13, f'=IF(Calc!D{cr}=0,"",Calc!N{cr})')
            k_ = ko[t["id"]]
            tr.cell(r, 14, f'=IF(B{r}={k_["champ"]},"Champion",IF(B{r}={k_["runner"]},"Runner-up",IF(AND({k_["done"]},OR(B{r}={k_["sf"][0]},B{r}={k_["sf"][1]},B{r}={k_["sf"][2]},B{r}={k_["sf"][3]})),"Semi-final",IF(C{r}>0,"League",""))))')
            r += 1
    tr.freeze_panes = "A2"; widths(tr, {"B": 24, "N": 14})

    # ------------------------------------------------------------------ PlayerCalc and Players
    pc = wb.create_sheet("PlayerCalc")
    header(pc, 1, ["Player tag", "Player", "Clan", "Wars", "Attacks", "Stars", "3-star attacks", "100% hits", "Destruction sum", "Avg %", "Missed", "Best war stars", "Rank"])
    plist = sorted(players.items(), key=lambda kv: kv[0])
    n = len(plist); last = 1 + (max(n, PADP) if pad else n)
    for i in range(2, last + 1):
        if i - 2 < n:
            tag, name, clan = plist[i - 2][1]
            pc.cell(i, 1, tag or name); pc.cell(i, 2, name); pc.cell(i, 3, clan)
        base = f"{sb('G')},$A{i},{sb('B')},{CRIT}"
        g = lambda f: f'=IF($A{i}="",0,{f})'
        pc.cell(i, 4, g(f"COUNTIFS({base})"))
        for j, col in ((5, "P"), (6, "O"), (7, "R"), (8, "S"), (9, "Q"), (11, "V")):
            pc.cell(i, j, g(f"SUMIFS({sb(col)},{base})"))
        pc.cell(i, 10, f"=IF(E{i}=0,0,ROUND(I{i}/E{i},1))")
        pc.cell(i, 12, g(f"_xlfn.MAXIFS({sb('O')},{base})"))
        R_ = lambda col: f"${col}$2:${col}${last}"
        f = f'=IF(D{i}=0,"",1+COUNTIFS({R_("F")},">"&F{i},{R_("D")},">0")+COUNTIFS({R_("F")},F{i},{R_("G")},">"&G{i},{R_("D")},">0")+COUNTIFS({R_("F")},F{i},{R_("G")},G{i},{R_("J")},">"&J{i},{R_("D")},">0")'
        if i > 2:
            U_ = lambda col: f"${col}$2:${col}{i - 1}"
            f += f'+COUNTIFS({U_("F")},F{i},{U_("G")},G{i},{U_("J")},J{i},{U_("D")},">0")'
        pc.cell(i, 13, f + ")")
    pc.freeze_panes = "A2"; widths(pc, {"B": 24, "C": 26})

    pl = wb.create_sheet("Players")
    pl["A1"], pl["B1"] = "Tournament (pick one)", "All"
    pl["B1"].fill = RAW; pl["B1"].font = Font(bold=True)
    dv = DataValidation(type="list", formula1='"All,' + ",".join(str(t["id"]) for t in ts) + '"', allow_blank=False); pl.add_data_validation(dv); dv.add("B1")
    pl["D1"] = "Ranked by stars, then 3-star attacks, then average destruction. Shows the top 300."
    header(pl, 3, ["Rank", "Player", "Clan", "Wars", "Attacks", "Stars", "3-star", "100% hits", "Avg %", "Missed", "Best war stars"])
    for k in range(1, 301):
        r = 3 + k
        pl.cell(r, 1, k)
        m = f"MATCH($A{r},PlayerCalc!$M$2:$M${max(last, 2)},0)"
        for j, col in zip(range(2, 12), "BCDEFGHJKL"):
            pl.cell(r, j, f'=IFERROR(INDEX(PlayerCalc!${col}$2:${col}${max(last, 2)},{m}),"")')
    pl.freeze_panes = "A4"; widths(pl, {"A": 22, "B": 24, "C": 26})

    # ------------------------------------------------------------------ Records
    rc = wb.create_sheet("Records")
    header(rc, 1, ["Tournament", "Champion", "Runner-up", "Most stars in a war", "Team", "Biggest win (stars)", "Team", "Highest destruction %", "Team"])
    for i, t in enumerate(ts, 2):
        k_ = ko[t["id"]]; tid = f'"{t["id"]}"'
        rc.cell(i, 1, f'=Settings!$B${7 + i - 2}&" vs "&Settings!$B${7 + i - 2}')
        rc.cell(i, 2, f'={k_["champ"]}&""'); rc.cell(i, 3, f'={k_["runner"]}&""')
        for col, (val, key, team) in zip((4, 6, 8), (("S", "U", "T"), ("V", "X", "W"), ("Y", "AA", "Z"))):
            rc.cell(i, col, f'=_xlfn.MAXIFS({w(val)},{w("B")},{tid})')
            c = L(col)
            rc.cell(i, col + 1, f'=IF({c}{i}=0,"",INDEX({w(team)},MATCH({tid}&"|"&{c}{i},{w(key)},0)))')
    rc.cell(12, 1, "Player records: open the Players sheet and pick a tournament. War by war details: Scoreboard View.")
    widths(rc, {"A": 14, "B": 24, "C": 24, "E": 24, "G": 24, "I": 24, "D": 18, "F": 18, "H": 20})

    # ------------------------------------------------------------------ Fixtures
    fx = wb.create_sheet("Fixtures")
    header(fx, 1, ["Tournament", "Round", "Date", "Team A", "Team B", "Wars found", "Live", "Status", "Stars A", "Stars B", "From (IST)", "To (IST)"])
    r = 2
    for t in ts:
        for f in t.get("fixtures", []):
            fx.cell(r, 1, str(t["id"])); fx.cell(r, 2, f["round"]); fx.cell(r, 3, f.get("date") or None); fx.cell(r, 4, f["a"]); fx.cell(r, 5, f["b"])
            for j in (1, 2, 3, 4, 5): fx.cell(r, j).fill = RAW
            lg = f'{w("B")},$A{r},{w("C")},"league"'
            fx.cell(r, 6, f'=COUNTIFS({lg},{w("E")},D{r},{w("F")},E{r})+COUNTIFS({lg},{w("E")},E{r},{w("F")},D{r})')
            fx.cell(r, 7, f'=COUNTIFS({lg},{w("K")},"Live",{w("E")},D{r},{w("F")},E{r})+COUNTIFS({lg},{w("K")},"Live",{w("E")},E{r},{w("F")},D{r})')
            fx.cell(r, 8, f'=IF(F{r}=0,"To play",IF(G{r}>0,"Live","Played"))')
            fx.cell(r, 9, f'=IF(F{r}=0,"",SUMIFS({w("G")},{lg},{w("E")},D{r},{w("F")},E{r})+SUMIFS({w("H")},{lg},{w("E")},E{r},{w("F")},D{r}))')
            fx.cell(r, 10, f'=IF(F{r}=0,"",SUMIFS({w("H")},{lg},{w("E")},D{r},{w("F")},E{r})+SUMIFS({w("G")},{lg},{w("E")},E{r},{w("F")},D{r}))')
            fx.cell(r, 11, f.get("start") or None); fx.cell(r, 12, f.get("end") or None)
            r += 1
    fx.freeze_panes = "A2"; widths(fx, {"D": 24, "E": 24})

    # ------------------------------------------------------------------ Scoreboard View (pick a war)
    sv = wb.create_sheet("Scoreboard View")
    sv["A1"], sv["B1"] = "War scoreboard. Pick a WarID", last_war
    sv["B1"].fill = RAW; sv["B1"].font = Font(bold=True, size=12)
    dv = DataValidation(type="list", formula1=f"=Wars!$A$2:$A${WN}", allow_blank=True); sv.add_data_validation(dv); dv.add("B1")
    mrow = f"MATCH($B$1,{w('A')},0)"
    info = [("Tournament", "B"), ("Stage", "C"), ("Start (UTC)", "D"), ("Status", "K")]
    for j, (lab, col) in enumerate(info):
        sv.cell(2, 1 + j * 2, lab); sv.cell(2, 2 + j * 2, f'=IFERROR(INDEX({w(col)},{mrow}),"")')
    sv["A3"], sv["B3"], sv["C3"], sv["D3"], sv["E3"], sv["F3"] = "Team A", f'=IFERROR(INDEX({w("E")},{mrow}),"")', "Stars", f'=IFERROR(INDEX({w("G")},{mrow}),"")', "Destruction %", f'=IFERROR(INDEX({w("I")},{mrow}),"")'
    sv["A4"], sv["B4"], sv["C4"], sv["D4"], sv["E4"], sv["F4"] = "Team B", f'=IFERROR(INDEX({w("F")},{mrow}),"")', "Stars", f'=IFERROR(INDEX({w("H")},{mrow}),"")', "Destruction %", f'=IFERROR(INDEX({w("J")},{mrow}),"")'
    sv["G3"], sv["H3"] = "Winner", f'=IFERROR(INDEX({w("O")},{mrow}),"")'
    names = ["#", "Player", "TH", "A1 stars", "A1 %", "A2 stars", "A2 %", "Total stars"]
    sv["A6"] = '=B3'; sv["K6"] = '=B4'
    for c in ("A6", "K6"): sv[c].font = Font(bold=True, size=12)
    header(sv, 7, names, 1); header(sv, 7, names, 11)
    sv["S7"], sv["T7"] = "rowA", "rowB"
    for k in range(1, 51):
        r = 7 + k
        sv.cell(r, 19, f'=IFERROR(MATCH($B$1&"|"&{k},{sb("T")},0),"")'); sv.cell(r, 20, f'=IFERROR(MATCH($B$1&"|"&{100 + k},{sb("T")},0),"")')
        for off, helper in ((1, "S"), (11, "T")):
            sv.cell(r, off, f'=IF(${helper}{r}="","",{k})')
            for j, col in zip(range(off + 1, off + 8), "FHJKLMO"):
                sv.cell(r, j, f'=IF(${helper}{r}="","",INDEX({sb(col)},${helper}{r}))')
    sv.column_dimensions["S"].hidden = True; sv.column_dimensions["T"].hidden = True
    widths(sv, {"A": 22, "B": 24, "K": 6, "L": 24, "C": 12, "D": 12, "E": 14, "F": 12, "G": 12})
    return dict(order=["Scoreboard View", "Tables", "Players", "Team Records", "Records", "Fixtures", "Wars", "Scoreboard", "Settings", "Calc", "PlayerCalc"])
