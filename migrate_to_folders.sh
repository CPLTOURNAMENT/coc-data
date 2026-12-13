#!/bin/sh
# Run ONCE inside a clone of the public coc-data repo, after the private repo has the new coc_sync.py (UTC) and this folder's files are copied in.
# It moves the tournament files into their folders (history is kept) and sets the schedule time zone to UTC.
set -e
mkdir -p cpl msk internal
for f in data.json history.json scoreboard.csv players.csv wars.csv TCPL_backup.xlsx TCPL_google_template.xlsx seasons; do [ -e "$f" ] && git mv "$f" cpl/ || true; done
for f in events.json eventwars.json; do [ -e "$f" ] && git mv "$f" msk/ || true; done
[ -e internal.json ] && git mv internal.json internal/ || true
python3 - <<'PY'
import json
j = json.load(open("schedule.json", encoding="utf-8")); j["tz"] = "+00:00"
json.dump(j, open("schedule.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("schedule.json tz = +00:00")
PY
git add -A
git commit -m "One folder per tournament (cpl, msk, internal) and UTC times"
echo "Done. git push"
