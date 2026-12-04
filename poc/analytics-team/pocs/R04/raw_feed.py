"""R04: read MLB Stats API raw live feeds (`/api/v1.1/game/<pk>/feed/live`, saved as <game_pk>.json.gz) into the same
per-pitch columns that r04.load_savant() produces, so the 2026 judge runs the development code unchanged.

Why a parser of its own: the 2026 Stats API extract (poc/analytics/lib/fetch_statsapi_season.py) kept launch speed,
angle and distance but no hit coordinates, and R04's cells need spray direction. The raw feeds being fetched to
$LAB/statsapi_raw_1_2026/ carry hitData.coordinates. Rather than join two 2026 sources, every column R04 needs is read
from the raw feed here, in one pass, and each was checked against Savant on the 2024 sample feeds
(test_raw_feed.py). Assumptions, each tested there:
- Savant `at_bat_number` = Stats API `about.atBatIndex` + 1; Savant `pitch_number` = `playEvents[].pitchNumber`.
- A pitch event's `count` is the count AFTER that pitch. The count a pitch was thrown in is the count of the previous
  play event of any kind in the plate appearance (0-0 at its start), so automatic balls and strikes from pitch-clock
  violations, which are non-pitch events, are counted as Savant counts them.
- `pitchData.zone` is Statcast's zone (1-9 in the zone, 11-14 outside); `details.type.code` is Savant `pitch_type`;
  `details.call.code` maps to Savant's description through the lab's API_CLS / SAV_CLS classes (poc/analytics/lib).
- `hitData.coordinates.coordX/coordY` = Savant `hc_x/hc_y`; `hitData.totalDistance` = `hit_distance_sc`;
  `launchSpeed/launchAngle` = `launch_speed/launch_angle`. Only the plate appearance's in-play pitch keeps hit data
  (Savant leaves fouls' hit coordinates empty; R04 reads hit data only from the plate appearance's last pitch).
- `result.eventType` is Savant's `events` code (home_run, field_out, sac_fly ...), kept on the last pitch only.
Incomplete plays (about.isComplete false) are skipped, as the extract does.
"""
import glob, gzip, json, os
import numpy as np, pandas as pd


def rows_from_raw_feed(feed):
    """One dict per pitch of a raw live feed. Columns match r04.load_savant()'s raw columns (before `swing` etc.)."""
    gd = feed.get("gameData", {})
    pk = int(feed.get("gamePk") or gd.get("game", {}).get("pk"))
    date = gd.get("datetime", {}).get("officialDate")
    venue = str(gd.get("venue", {}).get("id"))
    out = []
    for play in feed["liveData"]["plays"]["allPlays"]:
        ab, mu, res = play.get("about", {}), play.get("matchup", {}), play.get("result", {})
        if ab.get("isComplete") is False: continue
        evs = play.get("playEvents", [])
        pitch_idx = [i for i, e in enumerate(evs) if e.get("isPitch")]
        if not pitch_idx: continue
        last_i = pitch_idx[-1]
        base = dict(game_pk=pk, date=date, venue=venue, at_bat_number=int(ab["atBatIndex"]) + 1,
                    inning=ab.get("inning"), top=bool(ab.get("isTopInning")), batter=mu.get("batter", {}).get("id"),
                    pitcher=mu.get("pitcher", {}).get("id"), stand=mu.get("batSide", {}).get("code"),
                    p_throws=mu.get("pitchHand", {}).get("code"))
        b = s = 0
        for i, e in enumerate(evs):
            c = e.get("count") or {}
            if e.get("isPitch"):
                det, pdx = e.get("details", {}), e.get("pitchData", {})
                co = pdx.get("coordinates", {})
                hd = e.get("hitData", {}) if i == last_i else {}
                hc = hd.get("coordinates", {})
                out.append({**base, "pitch_number": e.get("pitchNumber"), "balls": b, "strikes": s,
                            "pitch_type": det.get("type", {}).get("code"), "call": det.get("call", {}).get("code"),
                            "zone": pdx.get("zone"), "plate_x": co.get("pX"), "plate_z": co.get("pZ"),
                            "sz_top": pdx.get("strikeZoneTop"), "sz_bot": pdx.get("strikeZoneBottom"),
                            "launch_speed": hd.get("launchSpeed"), "launch_angle": hd.get("launchAngle"),
                            "hit_distance_sc": hd.get("totalDistance"), "hc_x": hc.get("coordX"), "hc_y": hc.get("coordY"),
                            "events": res.get("eventType") if i == last_i else None})
            # the count after this event (pitch or not) is the count the next pitch is thrown in
            b, s = c.get("balls", b), c.get("strikes", s)
    return out


RAW_FLOAT = ["zone", "plate_x", "plate_z", "sz_top", "sz_bot", "launch_speed", "launch_angle", "hit_distance_sc", "hc_x", "hc_y"]


def frame_from_rows(rows):
    """Typed frame from rows_from_raw_feed() output."""
    d = pd.DataFrame(rows)
    for c in RAW_FLOAT: d[c] = pd.to_numeric(d[c], errors="coerce").astype("float32")
    for c in ("balls", "strikes", "pitch_number", "at_bat_number", "inning"): d[c] = d[c].astype("int16")
    return d


def load_raw_folder(folder, require_done=True, game_type="R"):
    """Every <game_pk>.json.gz in `folder` -> one per-pitch frame (regular-season games only, by gameData.game.type).
    Refuses to read a folder without its DONE file unless require_done is False (the fetch is still running)."""
    if require_done and not os.path.exists(os.path.join(folder, "DONE")):
        raise FileNotFoundError(f"no DONE file in {folder}: the raw fetch has not finished")
    frames, skipped = [], 0
    for f in sorted(glob.glob(os.path.join(folder, "*.json.gz"))):
        with gzip.open(f, "rt") as fh: feed = json.load(fh)
        if game_type and feed.get("gameData", {}).get("game", {}).get("type", game_type) != game_type:
            skipped += 1; continue
        rows = rows_from_raw_feed(feed)
        if rows: frames.append(frame_from_rows(rows))  # one small frame per game: a season of dicts would cost >1 GB
    d = pd.concat(frames, ignore_index=True)
    d.attrs["skipped_games"] = skipped
    return d
