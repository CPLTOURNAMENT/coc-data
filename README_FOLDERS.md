# One folder per tournament

The scores and records of each tournament live ONLY in its own folder:

| Folder | Tournament | Files |
|---|---|---|
| `cpl/` | CPL (5v5 ... 50v50 leagues) | `data.json` `history.json` `scoreboard.csv` `players.csv` `wars.csv` `TCPL_backup.xlsx` `TCPL_google_template.xlsx` `seasons/` |
| `msk/` | MSK Trophy (World Cup, Knockouts) | `events.json` `eventwars.json` |
| `internal/` | Internal 5v5 | `internal.json` |

* Every result is a real Clash of Clans API war. Nobody types a score.
* Every date and time is UTC (`schedule.json` has `"tz": "+00:00"`, war slots are 00/06/12/18 UTC, six hours long).
* The scripts keep reading and writing the plain file names. `tfolders.py restore` copies the folder files to the working folder before a job runs, and `tfolders.py store` moves them back afterwards. The loose copies are in `.gitignore`, so only the three folders are ever committed.
* Shared files that belong to no single tournament stay in the root: `clans.json`, `directory.json`, `bots.json`, `roster.json`, `schedule.json`, `profiles.json`, `raid.json`, `cwl.json`, `activity.json`, ...
* The site reads `data.json` / `history.json` from `cpl/`, `events.json` / `eventwars.json` from `msk/` and `internal.json` from `internal/` (the redirect is in the site's `config.js`).
