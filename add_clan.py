"""Used by .github/workflows/register.yml: reads an approved registration issue and adds the clan to clans.txt.
Writes reply.txt (the comment for the issue) and sets the step output ok=true when the clan was added."""
import json, os, re

ev = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8"))
body = ev["issue"].get("body") or ""
SIZES = {"5", "10", "15", "20", "25", "30", "40", "50"}

def field(name):
    m = re.search(r"###\s*" + re.escape(name) + r"\s*\n+(.*?)(?:\n+###|\Z)", body, re.S)
    return m.group(1).strip() if m else ""

def finish(ok, text):
    open("reply.txt", "w", encoding="utf-8").write(text)
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        f.write(f"ok={'true' if ok else 'false'}\n")
    print(text)
    raise SystemExit(0)

tag = field("Clan tag").upper().replace("O", "0").replace(" ", "")
if not tag.startswith("#"):
    tag = "#" + tag
size = (re.search(r"\d+", field("War size")) or [""])[0]
if not re.fullmatch(r"#[0289PYLQGRJCUV]{3,12}", tag):
    finish(False, f"The clan tag `{tag}` does not look right. A tag has only the characters 0 2 8 9 P Y L Q G R J C U V. Please correct the tag and add the label again.")
if size not in SIZES:
    finish(False, f"War size must be one of {', '.join(sorted(SIZES, key=int))}. Please correct it and add the label again.")

lines = open("clans.txt", encoding="utf-8").read().splitlines() if os.path.exists("clans.txt") else []
entries = [ln.split() for ln in lines if ln.strip() and not ln.strip().startswith("//")]
entries = [(p[0].lower().split("v")[0], p[-1].upper()) for p in entries if len(p) >= 2]
if any(t == tag for _, t in entries):
    finish(False, f"`{tag}` is already in the clan list.")
count = sum(1 for s, _ in entries if s == size)
if count >= 8:
    finish(False, f"The {size} vs {size} tournament already has 8 clans, so `{tag}` was not added. It can be added when a place is free.")

text = "\n".join(lines).rstrip("\n") + f"\n{size} {tag}\n"
open("clans.txt", "w", encoding="utf-8").write(text)
finish(True, f"Added `{tag}` to the {size} vs {size} tournament ({count + 1} of 8 clans). The clan name and badge are read from the game on the next sync, a few minutes from now. Make sure the clan's war log is public.")
