# coc-data (PUBLIC repo)
War / tracker jobs for the MSK site. Holds only the jobs that need the COC API token. The website itself is in the private repo.

Settings -> Secrets and variables -> Actions:
- Secrets: COC_API_TOKEN, DISCORD_WEBHOOK_URL
- Variables: CLANS_URL = https://coc-league-tqb0.onrender.com/clans.json
- Settings -> Actions -> General -> Workflow permissions = Read and write

Edit here: wars_clans.txt, tracker_clans.txt, warbot_settings.json.
Folder `hub` in the zip = rename to `.github` after upload (GitHub web upload hides dot-folders).
