#!/usr/bin/env python3
"""Smart War Attack Reminder Bot -> war_alerts.json (page #warroom) + Discord. Needs COC_API_TOKEN, DISCORD_WEBHOOK_URL (optional).
Every run reads the current war (regular war, else the CWL war) of each clan on the site. Time left <= 6h = gentle reminder,
<= 3h = urgent (players @mentioned when listed in warbot_settings.json), <= 1h = critical (leaders + emergency substitute call).
Each stage is sent once per war (warbot_state.json). When a war ends, the players who did not use all attacks go into the missed log.
  python warbot_sync.py            normal run
  NUDGE=1 python warbot_sync.py    send the current stage again now, ignoring quiet hours (workflow_dispatch input)"""
import os, time
import hooks
import tracker_sync as T
import warhub_sync as W

NUDGE = os.environ.get("NUDGE") == "1"
STAGES = {1: ("Gentle reminder", 0x3BA55D, 6), 2: ("Urgent warning", 0xE67E22, 3), 3: ("Critical final call", 0xE74C3C, 1)}
DEFAULT = {"quiet": {"from": 23, "to": 6, "utc_offset": 5.5}, "stages": {"1": True, "2": True, "3": True},
           "discord_ids": {}, "clans": {}}   # clans: {"#TAG": {"webhook": "...", "leader_ids": ["123"], "stages": {"1": false}}}


def stage_for(left_h):
    return 3 if left_h <= 1 else 2 if left_h <= 3 else 1 if left_h <= 6 else 0


def quiet(S):
    q = S.get("quiet") or {}
    h = int((time.time() / 3600 + q.get("utc_offset", 0)) % 24)
    a, b = q.get("from"), q.get("to")
    return a is not None and b is not None and a != b and ((h >= a or h < b) if a > b else (a <= h < b))


def main():
    S = T.jload("warbot_settings.json", DEFAULT)
    ST = T.jload("warbot_state.json", {"sent": {}, "snap": {}})
    A = T.jload("war_alerts.json", {"wars": [], "log": [], "missed": []})
    now, live = time.time(), []
    for ctag, cname in T.tracked().items():
        wr = W.war(T.api("/clans/" + T.enc(ctag) + "/currentwar"), False)
        if not wr or wr["state"] != "inWar":
            wr = W.cwl_war(ctag)
        if not wr or wr["state"] != "inWar":
            continue
        end = T.pts(wr["end"]); left = (end - now) / 3600
        if left <= 0:
            continue
        apm = wr.get("apm") or 2
        miss = [{"tag": m["tag"], "n": m["name"], "used": len(m["atk"]), "pos": m.get("pos")} for m in wr["a"]["members"] if len(m["atk"]) < apm]
        key = ctag + "@" + wr["end"]
        ST["snap"][key] = {"clan": wr["a"]["name"], "tag": ctag, "end": end, "apm": apm, "cwl": wr["cwl"], "miss": miss}
        st = stage_for(left)
        item = {"clan": wr["a"]["name"], "tag": ctag, "cwl": wr["cwl"], "end": end, "apm": apm, "miss": miss, "stage": st}
        live.append(item)
        cs = S.get("clans", {}).get(ctag, {})
        on = {**S.get("stages", {}), **cs.get("stages", {})}
        if not miss or not st or str(st) not in [k for k, v in on.items() if v]:
            continue
        sent = ST["sent"].setdefault(key, 0)
        if (st <= sent and not NUDGE) or (quiet(S) and st < 3 and not NUDGE):
            continue
        ids = S.get("discord_ids", {})
        names = ", ".join(f"<@{ids[m['tag']]}>" if st >= 2 and m["tag"] in ids else m["n"] for m in miss)
        title, color, _ = STAGES[st]
        h, mi = int(left), int(left % 1 * 60)
        mention = " ".join(f"<@{i}>" for i in cs.get("leader_ids", [])) if st == 3 else ""
        desc = f"**{wr['a']['name']}**: {h}h {mi}m left. {len(miss)} still have attacks to use:\n{names}"
        if st == 3:
            desc += "\n\nEmergency substitute alert: leaders, check who can still attack."
        if hooks.discord(cs.get("webhook"), mention, f"{title} ({'CWL' if wr['cwl'] else 'war'})", desc, color) or not os.environ.get("DISCORD_WEBHOOK_URL") and not cs.get("webhook"):
            ST["sent"][key] = max(sent, st)
            A["log"] = ([{"t": int(now), "clan": wr["a"]["name"], "ct": ctag, "stage": st, "n": len(miss)}] + A["log"])[:50]
        print(wr["a"]["name"], "stage", st, "missing", len(miss))
    for k, s in list(ST["snap"].items()):   # a war that ended: log who missed attacks
        if s["end"] < now:
            for m in s["miss"]:
                A["missed"].insert(0, {"t": int(s["end"]), "clan": s["clan"], "ct": s["tag"], "n": m["n"], "tag": m["tag"], "missed": s["apm"] - m["used"], "cwl": s["cwl"]})
            del ST["snap"][k]; ST["sent"].pop(k, None)
    A["missed"], A["wars"] = A["missed"][:150], live
    T.jsave("war_alerts.json", A)
    T.jsave("warbot_state.json", ST)
    if not os.path.exists("warbot_settings.json"):
        T.jsave("warbot_settings.json", S)


if __name__ == "__main__":
    main()
