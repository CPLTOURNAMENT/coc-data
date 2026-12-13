#!/usr/bin/env python3
"""One folder per tournament. The scores and records of each tournament live ONLY in its own folder in this repo:
    cpl/       CPL (5v5 ... 50v50 leagues):   data.json  history.json  scoreboard.csv  players.csv  wars.csv  TCPL_backup.xlsx  TCPL_google_template.xlsx  seasons/
    msk/       MSK Trophy (World Cup, Knockouts): events.json  eventwars.json
    internal/  Internal 5v5:                  internal.json  internal_records.json
The sync scripts read and write these files by their plain names in the working folder. So every job does:
    python tfolders.py restore    (folder -> working folder, before the scripts run)
    python tfolders.py store      (working folder -> folder, after they ran; the loose copies are removed, only the folders are committed)
All data comes from real Clash of Clans API wars. All dates and times are UTC."""
import os, shutil, sys

MAP = {"data.json": "cpl", "history.json": "cpl", "scoreboard.csv": "cpl", "players.csv": "cpl", "wars.csv": "cpl",
       "TCPL_backup.xlsx": "cpl", "TCPL_google_template.xlsx": "cpl", "seasons": "cpl",
       "events.json": "msk", "eventwars.json": "msk", "internal.json": "internal", "internal_records.json": "internal"}


def _rm(p):
    shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)


def _cp(src, dst):
    if os.path.isdir(src):
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
    else:
        shutil.copy2(src, dst)


def restore():
    for name, folder in MAP.items():
        src = os.path.join(folder, name)
        if os.path.exists(src):
            _cp(src, name)


def store():
    for name, folder in MAP.items():
        if os.path.exists(name):
            os.makedirs(folder, exist_ok=True)
            dst = os.path.join(folder, name)
            if os.path.exists(dst):
                _rm(dst)
            shutil.move(name, dst)


if __name__ == "__main__":
    {"restore": restore, "store": store}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit("usage: tfolders.py restore|store"))()
