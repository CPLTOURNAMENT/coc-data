"""Phone alert for the Fantasy page: about 30 minutes before a war's fantasy team locks (battle day starts).
Runs in the sync workflow (every 15 minutes). Sent wars are remembered in fantasy_sent.json so nobody gets it twice.
Needs the same FIREBASE_SERVICE_ACCOUNT secret as notify.py. Without it nothing happens."""
import datetime, json, os
import push

SENT, DATA = "fantasy_sent.json", "data.json"

def load(p, d):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return d

def main():
    if not push.enabled():
        print("Fantasy alert: phone alerts are not set up, skipped")
        return
    D, sent = load(DATA, {}), load(SENT, [])
    now = datetime.datetime.now(datetime.timezone.utc)
    url = (os.environ.get("SITE_URL") or "").rstrip("/")
    if url:
        url += "/#fantasy"
    new = []
    for t in D.get("tournaments", []):
        names = {x["name"]: (x.get("tag") or "") for x in t.get("teams", [])}
        for tag in [x for x in names.values() if x]:
            for w in (D.get("clanwars") or {}).get(tag, []):
                if w.get("state") != "preparation" or w.get("size") != t.get("size") or w.get("opp") not in names:
                    continue
                try:
                    battle = datetime.datetime.fromisoformat(w["battle"].replace("Z", "+00:00"))
                except (KeyError, ValueError):
                    continue
                left = (battle - now).total_seconds() / 60
                mine = next((n for n, g in names.items() if g == tag), "")
                key = "|".join([t["id"]] + sorted([mine, w["opp"]]) + [w["battle"]])
                if key in sent or key in new or not (0 < left <= 35):
                    continue
                if push.send_all(f"🏏 Fantasy team locks in ~{int(left)} min",
                                 f"{mine} vs {w['opp']} ({t['size']}v{t['size']}). Pick your 5 players and Captain now.", url, "reminders"):
                    new.append(key)
    if new:
        with open(SENT, "w", encoding="utf-8") as f:
            json.dump((sent + new)[-300:], f)
        print(f"Fantasy alert sent for {len(new)} war(s)")

if __name__ == "__main__":
    main()
