# Private site repo + public coc-data repo
Private (this repo): the website (HTML/JS/CSS), Firebase rules, the 4 private scripts (bots.py, coc_sync.py, events.py, evtours.py),
check.yml, set-site-url.yml, previews.yml (link previews m/ og/ and calendar feeds ics/).
Public coc-data: score sync every 5 min (it fetches the 4 private scripts with the PRIVATE_CODE_TOKEN secret and runs them compiled),
war/tracker jobs, register / backup / weekly / reset, and ALL data files (data.json, clans.json, bots.json, schedule.json ...).
The site reads the data files from config.js publicBase. Admin edits (schedule.json, clans.txt) go to config.js repo = coc-data.
