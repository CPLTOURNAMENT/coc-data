"""directory.json: every clan on the site for the Teams page. Registered clans (max 1000) + clans in tournaments + the 250 permanent bot clans.
Light file: tag, name, country, level, members, bot flag, tournament. Run in the sync job after clanmeta.py."""
import datetime, json
import bots, hubsync

OUT = "directory.json"


def rd(f, d):
    try:
        return json.load(open(f, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def main():
    B = bots.ensure_pool()
    if hasattr(bots, "weekly"):
        bots.weekly(B, save_it=False)          # weekly churn of the bot clans (1-3 members change per week, seeded: the same week always gives the same roster)
    bots.save(B)
    meta = (rd("clans.json", {}).get("clans")) or {}
    rows, seen = {}, set()

    def add(tag, name, **kw):
        k = tag.upper()
        if k in seen:
            rows[k].update({a: b for a, b in kw.items() if b not in (None, "", 0)})
            return
        seen.add(k)
        m = meta.get(k.lstrip("#"), {})
        rows[k] = dict(t=k, n=m.get("name") or (name if name and name.upper() != k else "") or k, b=m.get("badge", ""), cc=(m.get("cc") or "").upper(), lv=m.get("level") or 0, m=len(m.get("members", [])), **kw)

    for c in hubsync.fetch():
        add(c["tag"], c.get("name"), reg=1)
    d = rd("data.json", {"tournaments": []})
    for t in d.get("tournaments", []):
        for x in t.get("teams", []):
            if (x.get("tag") or "").startswith("#") and not bots.is_bot(x["tag"]):
                add(x["tag"], x.get("name"), tn=t.get("size"))
    for t in B["pool"]:
        b = B["bots"][t]
        rows[t] = dict(t=t, n=b["name"], b=b.get("badge", ""), cc=b.get("cc", ""), lv=b.get("clanLevel", 0), m=len(b["members"]), bot=1, lvl=b["level"])
    out = sorted(rows.values(), key=lambda r: (r.get("bot", 0), r["n"].lower()))
    for r in out:
        if not r.get("cc"):
            r["cc"] = (meta.get(r["t"].lstrip("#"), {}).get("cc") or "")
    new = dict(cap=hubsync.LIMIT, real=sum(1 for r in out if not r.get("bot")), bots=len(B["pool"]), clans=out)
    old = rd(OUT, {})
    if {k: v for k, v in old.items() if k != "updated"} != new:
        new["updated"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes")
        json.dump(new, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print("directory.json updated:", len(out), "clans")
    else:
        print("directory.json: no changes")


if __name__ == "__main__":
    main()
