"""Deletes every real (not bot) clan from the site files. Bot clans (#BOT...) are kept.
   python reset_clans.py          shows what would be deleted (nothing is changed)
   python reset_clans.py --yes    does it. A copy of every file is saved first in backup_reset_<time>/
Run it AFTER the admin button 'Delete all registered clans' in the Clan hub (that one empties Firebase), then commit the files.
The sync keeps working: the bots stay, and clans that register later are added again."""
import datetime, json, os, shutil, sys

YES = "--yes" in sys.argv
isbot = lambda t: str(t or "").upper().startswith("#BOT")
LOG = []


def load(f):
    try:
        return json.load(open(f, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save(f, d):
    if YES:
        json.dump(d, open(f, "w", encoding="utf-8"), ensure_ascii=False)


def note(f, msg):
    LOG.append(f"  {f}: {msg}")


stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
if YES:
    bk = "backup_reset_" + stamp
    os.makedirs(bk, exist_ok=True)
    for f in ("data.json", "clans.json", "directory.json", "roster.json", "clans.txt", "events.txt", "events.json", "eventwars.json", "bots.json"):
        if os.path.exists(f):
            shutil.copy(f, os.path.join(bk, f))

# 1) the lists of tags: clans.txt (war size + tag) and events.txt
for f in ("clans.txt", "events.txt"):
    if not os.path.exists(f):
        continue
    keep, gone = [], 0
    for ln in open(f, encoding="utf-8").read().splitlines():
        parts = ln.split()
        is_tag = bool(parts) and (parts[-1].startswith("#") or (f == "clans.txt" and len(parts) >= 2 and parts[0].lower().split("v")[0].isdigit()))     # settings such as 'ko-size 15' are kept
        if ln.strip() and not ln.strip().startswith("//") and is_tag and not isbot(parts[-1]):
            gone += 1
            continue
        keep.append(ln)
    note(f, f"{gone} clan lines removed")
    if YES:
        open(f, "w", encoding="utf-8").write("\n".join(keep) + "\n")

# 2) data.json: the teams of every league go back to the empty 'Team n' places (bots stay), the war cache is emptied
D = load("data.json")
if D:
    n = 0
    for t in D.get("tournaments", []):
        names = {}
        teams = t.get("teams", [])
        for i, tm in enumerate(teams):
            if tm.get("tag") and not isbot(tm["tag"]):
                names[tm.get("name")] = f"Team {i + 1}"
                teams[i] = {"name": f"Team {i + 1}", "tag": ""}
                n += 1
        for fx in t.get("fixtures", []):
            fx["a"] = names.get(fx.get("a"), fx.get("a"))
            fx["b"] = names.get(fx.get("b"), fx.get("b"))
        before = len(t.get("registered", []))
        t["registered"] = [r for r in t.get("registered", []) if isbot(r.get("tag"))]
        n += before - len(t["registered"])
        if names or before != len(t["registered"]):
            t["matches"] = []
    cw = D.get("clanwars", {})
    gone = [k for k in cw if not isbot(k)]
    for k in gone:
        del cw[k]
    note("data.json", f"{n} teams / registrations reset, {len(gone)} clans removed from the war cache")
    save("data.json", D)

# 3) clans.json, roster.json (members) and directory.json (the Teams list)
for f in ("clans.json", "roster.json"):
    d = load(f)
    if d and isinstance(d.get("clans"), dict):
        gone = [k for k in d["clans"] if not isbot("#" + k) and not isbot(k)]
        for k in gone:
            del d["clans"][k]
        note(f, f"{len(gone)} clans removed")
        save(f, d)
d = load("directory.json")
if d and isinstance(d.get("clans"), list):
    before = len(d["clans"])
    d["clans"] = [c for c in d["clans"] if c.get("bot") or isbot(c.get("t") or c.get("tag"))]
    d["real"] = 0
    note("directory.json", f"{before - len(d['clans'])} clans removed, {len(d['clans'])} bots kept")
    save("directory.json", d)
for f in ("events.json", "eventwars.json"):
    d = load(f)
    if isinstance(d, dict):
        gone = [k for k in list(d) if k.startswith("#") and not isbot(k)]
        for k in gone:
            del d[k]
        if gone:
            note(f, f"{len(gone)} entries removed")
            save(f, d)

print(("DONE" if YES else "DRY RUN (nothing changed). Add --yes to do it") + "\n" + "\n".join(LOG))
if YES:
    print(f"\nA copy of the old files is in backup_reset_{stamp}/.\nNext: python make_ics.py   (calendar feeds), then commit and push. The sync rebuilds the rest.")
