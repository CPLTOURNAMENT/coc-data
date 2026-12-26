"""Idea 110: Telegram the admin when sync.yml has had no successful run for 30 minutes."""
import datetime, json, os, urllib.request

def call(url, body=None, headers={}):
    req = urllib.request.Request(url, data=body and json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)

repo = os.environ["GITHUB_REPOSITORY"]
runs = call(f"https://api.github.com/repos/{repo}/actions/workflows/sync.yml/runs?status=success&per_page=1",
            headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]})["workflow_runs"]
now = datetime.datetime.now(datetime.timezone.utc)
age = (now - datetime.datetime.fromisoformat(runs[0]["updated_at"].replace("Z", "+00:00"))).total_seconds() / 60 if runs else 9999
if age > 30:
    call(f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/sendMessage",
         {"chat_id": os.environ["ADMIN_CHAT_ID"], "text": f"⚠️ MSK sync {int(age)} nimishama odala. https://github.com/{repo}/actions"})
print("last good sync", int(age), "min ago")
