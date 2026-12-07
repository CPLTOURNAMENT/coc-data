# coc-data (PUBLIC repo)
Score sync (every 5 min), war/tracker jobs, registration, backup, weekly digest and all data files for the MSK site.
The website code and the 4 core scripts (bots, coc_sync, events, evtours) are in the PRIVATE repo.

Settings > Secrets and variables > Actions
  Secrets:   COC_API_TOKEN, PRIVATE_CODE_TOKEN (fine-grained token, Contents: read-only on the private repo),
             FIREBASE_SERVICE_ACCOUNT, DISCORD_WEBHOOK_URL, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, WEBHOOK_URL (the ones you use)
  Variables: SITE_URL = https://coc-league-tqb0.onrender.com , PRIVATE_REPO = CPLTOURNAMENT/coc-league
Settings > Actions > General > Workflow permissions = Read and write.
Folder `hub` in the zip = rename to `.github` after upload.
