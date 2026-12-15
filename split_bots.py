"""Split bots.json (4 MB, every bot clan) into one small file per clan: botclans/BOTxxxx.json (about 10 KB).
The site opens only the clan the visitor looks at. bots.json stays the master file (bots.py and the sync still read and write it).
A file is rewritten only when its content changed, so git commits stay small. Safe to run any time:  python split_bots.py"""
import json, os, sys

SRC, DST = "bots.json", "botclans"


def main():
    if not os.path.exists(SRC):
        print("no bots.json, nothing to split"); return 0
    with open(SRC, encoding="utf-8") as f:
        bots = (json.load(f) or {}).get("bots") or {}
    if not bots:
        print("bots.json has no clans, nothing to split"); return 0
    os.makedirs(DST, exist_ok=True)
    keep, wrote = set(), 0
    for tag, clan in bots.items():
        name = tag.lstrip("#").upper() + ".json"
        keep.add(name)
        text = json.dumps({"bots": {tag: clan}}, ensure_ascii=False, separators=(",", ":"))
        path = os.path.join(DST, name)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                if f.read() == text:
                    continue
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        wrote += 1
    for name in os.listdir(DST):  # a bot clan that no longer exists
        if name.endswith(".json") and name not in keep:
            os.remove(os.path.join(DST, name))
    print(f"botclans: {len(keep)} clans, {wrote} files written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
