"""Write JSON files without extra spaces (about 15 percent smaller). Content is identical.   python minify_json.py data.json roster.json clans.json directory.json"""
import json, sys

for p in sys.argv[1:]:
    try:
        with open(p, encoding="utf-8") as f:
            raw = f.read()
        out = json.dumps(json.loads(raw), ensure_ascii=False, separators=(",", ":"))
        if out != raw:
            with open(p, "w", encoding="utf-8") as f:
                f.write(out)
            print(p, len(raw), "->", len(out))
    except Exception as e:  # a missing or half-written file is left alone
        print(p, "skipped:", e)
