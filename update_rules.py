"""Puts the new Rules (rules.json) into data.json. Run once: python update_rules.py   (or let the sync workflow run it). Scores and teams are not touched."""
import json
d = json.load(open("data.json", encoding="utf-8"))
rules = json.load(open("rules.json", encoding="utf-8"))
if d.get("rules") != rules:                              # unchanged rules: do not rewrite the file
    d["rules"] = rules
    json.dump(d, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("rules updated:", len(rules), "sections")
