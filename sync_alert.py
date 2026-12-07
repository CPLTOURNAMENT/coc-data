"""Tells the admins when the score sync is really broken, once per breakdown. Run as the last step of sync.yml (if: always()).
  - one failed run is ignored (GitHub or the game API can hiccup)
  - the SECOND failure in a row sends one alert (Discord / Telegram / webhook, through notify.py --alert)
  - when a run works again after that, one "recovered" message is sent
Needs: GITHUB_TOKEN, GITHUB_REPOSITORY, GITHUB_RUN_ID, JOB_STATUS (success or failure), the same channel secrets as notify.py.
Usage:  python sync_alert.py"""
import json, os, subprocess, sys, urllib.request

def previous_runs():
    repo, tok = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not (repo and tok):
        return []
    url = f"https://api.github.com/repos/{repo}/actions/workflows/sync.yml/runs?per_page=10&status=completed"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json", "User-Agent": "sync-alert"})
    try:
        runs = json.load(urllib.request.urlopen(req, timeout=20)).get("workflow_runs", [])
    except Exception as e:
        print("could not read the run history:", str(e)[:100])
        return []
    cur = str(os.environ.get("GITHUB_RUN_ID", ""))
    return [r for r in runs if str(r.get("id")) != cur and r.get("conclusion") in ("success", "failure")]

def hint():
    try:
        r = json.load(open(".sync_report.json", encoding="utf-8"))
        if r.get("tried") and not r.get("ok"):
            return f" The game API refused all {r['tried']} requests ({r.get('error', '')[:80]}). Check the COC_API_TOKEN secret and the IP addresses allowed for the key."
    except (OSError, ValueError):
        pass
    return ""

def alert(text):
    subprocess.run([sys.executable, "notify.py", "--alert", text], check=False)

def main():
    status = os.environ.get("JOB_STATUS", "success")
    runs = previous_runs()
    streak = 0
    for r in runs:
        if r["conclusion"] == "failure":
            streak += 1
        else:
            break
    url = f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', '')}/actions/workflows/sync.yml"
    if status == "failure":
        if streak == 1:                                     # this is the 2nd failure in a row
            alert("The score sync has failed twice in a row, so the site shows old scores." + hint() + f" Open {url} and read the red step.")
            print("alert sent")
        else:
            print(f"failure #{streak + 1} in a row: no alert" if streak else "first failure: no alert yet")
    elif streak >= 2:
        alert(f"The score sync works again after {streak} failed runs. The scores are up to date.")
        print("recovery message sent")
    else:
        print("sync ok")

if __name__ == "__main__":
    main()
