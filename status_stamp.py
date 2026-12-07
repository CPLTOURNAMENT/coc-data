"""Writes status.json: a tiny file (about 80 bytes) that tells the site whether data.json changed.
The site checks this file every minute and downloads the big data.json only when "v" is new.
status.json is rewritten only when data.json really changed, so it adds no extra commits.
Usage:  python status_stamp.py"""
import hashlib, json

def main():
    raw = open("data.json", "rb").read()
    D = json.loads(raw)
    new = dict(v=hashlib.sha1(raw).hexdigest()[:10], updated=D.get("updated"), season=D.get("season"))
    try:
        old = json.load(open("status.json", encoding="utf-8"))
    except (OSError, ValueError):
        old = None
    if old != new:
        json.dump(new, open("status.json", "w", encoding="utf-8"))
        print("status.json:", new["v"])
    else:
        print("status.json unchanged")

if __name__ == "__main__":
    main()
