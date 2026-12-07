"""Read TCPL_teams.xlsx and update data.json.
- teams    -> the 8 clans (name + clan tag) of every tournament
- fixtures -> the league schedule (rebuilt automatically if clan names changed and the sheet was not updated)
- matches  -> optional hand-entered wars (source "manual")
Wars and player stats saved by the API are kept. Usage: python xlsx_to_json.py   (pip install openpyxl)
"""
import json, re, openpyxl
from coc_sync import schedule
D = json.load(open("data.json", encoding="utf-8"))
wb = openpyxl.load_workbook("TCPL_teams.xlsx", data_only=True)
sid = lambda v: re.sub(r"\D", "", str(v or ""))
rows = lambda n: list(wb[n].iter_rows(values_only=True))[1:] if n in wb.sheetnames else []
by = {t["id"]: t for t in D["tournaments"]}
teams, fx = {}, {}
for r in rows("teams"):
    if r[0] and r[1]:
        teams.setdefault(sid(r[0]), []).append(dict(name=str(r[1]).strip(), tag=str(r[2] or "").strip().upper()))
for r in rows("fixtures"):
    if r[0] and r[2] and r[3]:
        fx.setdefault(sid(r[0]), []).append(dict(round=int(r[1] or 1), a=str(r[2]).strip(), b=str(r[3]).strip(), date=str(r[4] or "")))
for k, t in by.items():
    if k in teams:
        if len(teams[k]) != 8: print(f"Warning: tournament {k} has {len(teams[k])} clans, expected 8")
        t["teams"] = teams[k]
    names = {x["name"] for x in t["teams"]}
    if k in fx and all(f["a"] in names and f["b"] in names for f in fx[k]):
        t["fixtures"] = fx[k]
    else:
        t["fixtures"] = [dict(round=r, a=a, b=b, date="") for r, ps in enumerate(schedule([x["name"] for x in t["teams"]]), 1) for a, b in ps]
    t["matches"] = [m for m in t["matches"] if m.get("source") != "manual"]
for r in rows("matches"):
    t = by.get(sid(r[0]))
    if t and r[1] and r[2] and r[3] is not None and r[4] is not None:
        t["matches"].append(dict(id=f"manual-{r[1]}-{r[2]}-{r[7] or 'league'}", a=str(r[1]), b=str(r[2]), aStars=int(r[3]), bStars=int(r[4]),
                                 aPct=r[5], bPct=r[6], stage=r[7] or "league", state="warEnded", source="manual"))
json.dump(D, open("data.json", "w", encoding="utf-8"), ensure_ascii=False)
print("data.json updated")
