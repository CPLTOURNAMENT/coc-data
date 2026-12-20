"""Daily backup of the whole data repo to Google Drive.

Builds one zip of every data file (json, csv, xlsx, txt, scripts, botclans/, internal/ ...) and uploads it to a Drive folder as
coc-data-YYYY-MM-DD.zip. Old zips are deleted: the last KEEP_DAYS days are kept, plus the zip of the 1st of every month, forever.

Secrets (GitHub > Settings > Secrets and variables > Actions):
  GDRIVE_CLIENT_ID, GDRIVE_CLIENT_SECRET, GDRIVE_REFRESH_TOKEN   from drive_auth.py (one time)
  GDRIVE_FOLDER_ID                                               the id of the Drive folder (the last part of its URL)

  python drive_backup.py              build the zip, upload it, remove old zips
  python drive_backup.py --dry-run    build the zip only and show what would be uploaded / deleted (no Google access)
Needs: pip install requests
"""
import os, sys, io, re, json, zipfile, datetime, fnmatch

KEEP_DAYS = int(os.environ.get("KEEP_DAYS", "30"))
PREFIX = "coc-data-"
SKIP_DIRS = {".git", ".github", "__pycache__", "node_modules", "_priv"}
SKIP_GLOB = ["backup_reset_*", "*.pyc", PREFIX + "*.zip"]
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/drive/v3"
UP = "https://www.googleapis.com/upload/drive/v3/files"


def build_zip(root, path):
    n = 0
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for d, dirs, files in os.walk(root):
            dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not any(fnmatch.fnmatch(x, g) for g in SKIP_GLOB))
            for f in sorted(files):
                if any(fnmatch.fnmatch(f, g) for g in SKIP_GLOB):
                    continue
                full = os.path.join(d, f)
                z.write(full, os.path.relpath(full, root)); n += 1
    return n


def to_delete(names, today, keep_days=KEEP_DAYS):
    """names: file names in the Drive folder. Returns the ones to remove (older than keep_days and not the 1st of a month)."""
    out = []
    for nm in names:
        m = re.fullmatch(re.escape(PREFIX) + r"(\d{4})-(\d{2})-(\d{2})\.zip", nm)
        if not m:
            continue                                   # not one of ours: never touched
        d = datetime.date(int(m[1]), int(m[2]), int(m[3]))
        if d.day != 1 and (today - d).days > keep_days:
            out.append(nm)
    return out


def main():
    dry = "--dry-run" in sys.argv
    today = datetime.datetime.now(datetime.timezone.utc).date()
    name = f"{PREFIX}{today.isoformat()}.zip"
    tmp = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), name)
    n = build_zip(".", tmp)
    size = os.path.getsize(tmp)
    print(f"{name}: {n} files, {size/1e6:.1f} MB")
    if dry:
        demo = [f"{PREFIX}{(today - datetime.timedelta(days=i)).isoformat()}.zip" for i in (0, 1, 29, 30, 31, 45, 60)] + [PREFIX + "2026-10-01.zip", "notes.txt"]
        print("dry run. Would delete from", demo, "->", to_delete(demo, today))
        return
    import requests
    need = ["GDRIVE_CLIENT_ID", "GDRIVE_CLIENT_SECRET", "GDRIVE_REFRESH_TOKEN", "GDRIVE_FOLDER_ID"]
    miss = [k for k in need if not os.environ.get(k)]
    if miss:
        sys.exit("Missing secrets: " + ", ".join(miss) + ". See DRIVE_BACKUP.md.")
    r = requests.post(TOKEN_URL, data={"client_id": os.environ["GDRIVE_CLIENT_ID"], "client_secret": os.environ["GDRIVE_CLIENT_SECRET"],
                                       "refresh_token": os.environ["GDRIVE_REFRESH_TOKEN"], "grant_type": "refresh_token"}, timeout=60)
    if r.status_code != 200:
        sys.exit("Google login failed: " + r.text[:300] + "\nThe refresh token may have been revoked: run drive_auth.py again.")
    H = {"Authorization": "Bearer " + r.json()["access_token"]}
    folder = os.environ["GDRIVE_FOLDER_ID"]

    def ls():
        files, tok = [], None
        while True:
            p = {"q": f"'{folder}' in parents and trashed=false and name contains '{PREFIX}'", "fields": "nextPageToken,files(id,name)", "pageSize": 200,
                 "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}
            if tok: p["pageToken"] = tok
            j = requests.get(API + "/files", headers=H, params=p, timeout=60); j.raise_for_status(); j = j.json()
            files += j["files"]; tok = j.get("nextPageToken")
            if not tok: return files

    same = [f for f in ls() if f["name"] == name]      # one zip per day: today's run replaces today's earlier zip
    init = requests.post(UP + "?uploadType=resumable&supportsAllDrives=true", headers={**H, "Content-Type": "application/json; charset=UTF-8"},
                         data=json.dumps({"name": name, "parents": [folder], "mimeType": "application/zip"}), timeout=60)
    init.raise_for_status()
    with open(tmp, "rb") as fh:
        up = requests.put(init.headers["Location"], data=fh, headers={"Content-Type": "application/zip", "Content-Length": str(size)}, timeout=600)
    up.raise_for_status()
    print("uploaded", name, up.json().get("id"))
    for f in same:
        requests.delete(f"{API}/files/{f['id']}", headers=H, params={"supportsAllDrives": "true"}, timeout=60).raise_for_status()
    old = set(to_delete([f["name"] for f in ls()], today))
    for f in ls():
        if f["name"] in old:
            requests.delete(f"{API}/files/{f['id']}", headers=H, params={"supportsAllDrives": "true"}, timeout=60).raise_for_status()
            print("deleted old", f["name"])


if __name__ == "__main__":
    main()
