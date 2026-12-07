"""Puts the new Rules (rules.json) into data.json. Run once: python update_rules.py   (or let the sync workflow run it). Scores and teams are not touched."""
import json
d = json.load(open("data.json", encoding="utf-8"))
d["rules"] = json.load(open("rules.json", encoding="utf-8"))
json.dump(d, open("data.json", "w", encoding="utf-8"), ensure_ascii=False)
print("rules updated:", len(d["rules"]), "sections")
