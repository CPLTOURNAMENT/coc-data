# Daily Google Drive backup

Every day at 00:00 IST (18:30 UTC) the workflow "Daily Google Drive backup" zips every data file of this repo
(json, csv, xlsx, scripts, botclans/, internal/ ...) and uploads `coc-data-YYYY-MM-DD.zip` to a Drive folder.
The last 30 days are kept, and the zip of the 1st of every month is kept forever. Files in the folder that are not `coc-data-*.zip` are never touched.
Not included: `.git`, `.github`, `backup_reset_*` folders.

Files: `drive_backup.py` and `drive_auth.py` go in the repo root. `workflows/drive-backup.yml` goes inside the repo's `.github/workflows/` folder (next to the other workflow files).

## One-time setup (about 10 minutes)
1. Google Drive: make a folder, for example "MSK backups". Open it: the folder id is the last part of the URL (`drive.google.com/drive/folders/<ID>`).
2. console.cloud.google.com: new project > APIs & Services > Library > enable **Google Drive API**.
3. OAuth consent screen: User type External, add your Google account as a test user, then **Publish app** (otherwise the token dies after 7 days).
4. Credentials > Create credentials > OAuth client ID > **Desktop app**. Copy the client id and the client secret.
5. On your computer: `pip install requests`, then `python drive_auth.py CLIENT_ID CLIENT_SECRET`, open the link, allow, copy the printed refresh token.
6. GitHub repo > Settings > Secrets and variables > Actions > New repository secret, four of them:
   `GDRIVE_CLIENT_ID`, `GDRIVE_CLIENT_SECRET`, `GDRIVE_REFRESH_TOKEN`, `GDRIVE_FOLDER_ID`.
7. Actions tab > "Daily Google Drive backup" > Run workflow. A zip should appear in the Drive folder.

Test without Google: `python drive_backup.py --dry-run` builds the zip and shows what would be deleted.
Change how long daily zips are kept: set `KEEP_DAYS` in the workflow `env`.
