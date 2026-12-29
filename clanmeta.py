"""Clan details from the Clash of Clans API for every clan in a tournament: level, XP-level of each member, town hall, role.
Writes clans.json (read by the site). It is used to check that a captain / vice captain is the clan leader or a co-leader,
and to show the town hall mix on a clan page. Runs in the sync job, at most once an hour."""
import re
import datetime, json, os, urllib.parse
import coc_sync as C
import bots, hubsync

OUT = "clans.json"

def tags():
    out = []
    reg = []
    try:
        d = json.load(open("data.json", encoding="utf-8"))
        for t in d.get("tournaments", []):
            out += [(x.get("tag") or "").upper() for x in t.get("teams", [])]
    except (OSError, ValueError):
        pass
    try:
        for e in json.load(open("events.json", encoding="utf-8")).get("events", []):
            out += [x["tag"].upper() for x in e.get("teams", [])]
    except (OSError, ValueError):
        pass
    reg = [c["tag"].upper() for c in hubsync.fetch()]             # clans registered on the site
    base = sorted({t for t in out if t.startswith("#")})
    return base, [t for t in reg if t not in base]

def vstate(old, tag, code, desc):
    """Verified stays verified: the site lets a clan remove the code afterwards. Only the site's own code format counts."""
    prev = (old.get("clans") or {}).get(tag.lstrip("#")) or {}
    if not code:                                   # registrations not read in this run: keep what we knew
        return {k: prev[k] for k in ("vok", "vc") if k in prev}
    code = str(code).upper()
    ok = bool(prev.get("vok")) and prev.get("vc", code) == code
    ok = ok or (bool(re.fullmatch(r"MSK-[A-Z2-9]{6}", code)) and code in str(desc or "").upper())
    return {"vok": ok, "vc": code}

def main():
    old = {}
    try:
        old = json.load(open(OUT, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    now = datetime.datetime.now(datetime.timezone.utc)
    base, extra = tags()
    codes = {c["tag"].upper(): c.get("vcode") for c in hubsync.fetch() if c.get("vcode")}      # verification codes of the registered clans
    new_reg = [t for t in extra if t.lstrip("#") not in (old.get("clans") or {}) or (t.upper() in codes and not ((old.get("clans") or {}).get(t.lstrip("#")) or {}).get("vok"))]   # new, or still waiting for the code      # a clan that registered since the last run: read it now, not in an hour
    try:
        if (now - datetime.datetime.fromisoformat(old.get("updated", "2000-01-01T00:00:00+00:00"))).total_seconds() < 55 * 60 and not new_reg:
            print("clans.json is fresh")
            return
    except ValueError:
        pass
    clans = {}
    B = bots.load()
    fresh = lambda e: e and e.get("at") and (now - datetime.datetime.fromisoformat(e["at"])).total_seconds() < 24 * 3600
    todo = 0
    hourly = (now - datetime.datetime.fromisoformat(old.get("updated", "2000-01-01T00:00:00+00:00"))).total_seconds() >= 55 * 60
    for tag in base + extra:
        k = tag.lstrip("#")
        if not hourly and tag in base:           # only a new registration made this run necessary: keep the rest as it was
            if k in (old.get("clans") or {}):
                clans[k] = old["clans"][k]
                continue
        if tag in extra:                         # a registered clan that is not in a tournament: read again once a day, 40 clans per run at most
            o = (old.get("clans") or {}).get(k)
            if (fresh(o) and tag not in new_reg) or todo >= 40:
                if o:
                    clans[k] = o
                continue
            todo += 1
        if bots.is_bot(tag):
            b = B["bots"].get(tag)
            if b:
                mem = [dict(t=m["t"], n=m["n"], r=m["r"], th=m["th"], xp=m["xp"]) for m in b["members"]]
                clans[tag.lstrip("#")] = dict(name=b["name"], level=b["clanLevel"], points=0, war=0, cc=b.get("cc", ""), badge=b.get("badge", ""), members=mem, leaders=[m["t"] for m in mem if m["r"] in ("leader", "coLeader")], bot=True)
            continue
        try:
            c = C.api("/clans/" + urllib.parse.quote(tag))
        except Exception as e:
            print(f"  {tag}: {str(e)[:60]}")
            if tag.lstrip("#") in (old.get("clans") or {}):
                clans[tag.lstrip("#")] = old["clans"][tag.lstrip("#")]
            continue
        mem = [dict(t=m["tag"], n=m["name"], r=m.get("role", "member"), th=m.get("townHallLevel", 0), xp=m.get("expLevel", 0)) for m in c.get("memberList", [])]
        clans[tag.lstrip("#")] = dict(name=c.get("name"), level=c.get("clanLevel"), points=c.get("clanPoints"), war=c.get("warWins"),
                                      cc=(((c.get("location") or {}).get("countryCode") or "").upper() if (c.get("location") or {}).get("isCountry") else ("INT" if c.get("location") else "")), country=(c.get("location") or {}).get("name", ""),
                                      badge=(c.get("badgeUrls") or {}).get("small", ""),
                                      **vstate(old, tag, codes.get(tag.upper()), c.get("description")),
                                      members=mem, leaders=[m["t"] for m in mem if m["r"] in ("leader", "coLeader")], at=now.isoformat(timespec="minutes"))
    new = dict(updated=now.isoformat(timespec="minutes"), clans=clans)
    strip = lambda d: {k: {a: b for a, b in v.items() if a != "at"} for k, v in (d or {}).items()}
    if json.dumps(strip(new["clans"]), sort_keys=True) != json.dumps(strip(old.get("clans")), sort_keys=True):
        json.dump(new, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
        print("clans.json updated:", len(clans), "clans")
    else:
        print("clans.json: no changes")

if __name__ == "__main__":
    main()
