# Discord tournament alerts

What it does (channel: #tournament-updates)
1. A clan registers for CPL (new document in `entries`) or Internal 5v5 (new document in `internalTours`) -> embed with Clan Name, Tag, Format (e.g. 30v30) and the clan badge as thumbnail. The CPL / Internal logo is the banner and the author icon (PNG only, Discord does not draw SVG).
2. 12:00 AM IST on the 2nd, 11th and 12th of every month -> the date messages.
3. Admin panel > Discord alerts > "Test Discord Alert" sends sample messages (also: Actions > Discord tournament alerts > Run workflow > test).

Set up (5 minutes)
1. Discord: #tournament-updates > Edit channel > Integrations > Webhooks > New webhook > Copy webhook URL.
2. GitHub repo > Settings > Secrets and variables > Actions > New repository secret:
   `DISCORD_TOURNAMENT_WEBHOOK_URL` = that URL.
   (`FIREBASE_SERVICE_ACCOUNT`, `COC_API_TOKEN` and the variable `SITE_URL` are the ones your other jobs already use.)
3. Upload these files to the repo (this zip), wait for the site to redeploy.
4. Admin panel > Discord alerts > Test Discord Alert > paste the same webhook URL once. Check the channel.
5. First run: clans that are already registered are remembered and NOT announced. Only new ones are posted.

Notes
- It runs on GitHub Actions (the same way as your other jobs) instead of node-cron / APScheduler, because the site is a static site with no always-on server. GitHub may start a run a few minutes late, so the 12:00 AM IST message can arrive a little after midnight. The 15-minute run catches up if the midnight run is skipped. Each date message is sent only once per day (discord_state.json).
- Registrations are checked every 15 minutes, so the message arrives within about 15 minutes.
- Pictures must be on the live site: img/logo/cpl.png, cpl5..cpl50.png, trophy.png and img/ui/internal.png.
- Variable `DISCORD_INCLUDE_EVENTS` = 1 also announces World Cup / Knockout / Triseries / Four Squares registrations.
