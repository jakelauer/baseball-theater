"""Dry-run adapter: rewrite a DEVELOPMENT Statcast season into the exact column format of the 2026 Stats API extract
(lib/fetch_statsapi_season.py rows), plus a mock challenge table, so the 2026 reader (zone.load_statsapi) runs end to end
without opening 2026 data. Never used on 2026.

Mock challenges: 2% of takes within 2 in of the rulebook edge are "reviewed". Half of those are overturned, so their final
call is the opposite of the umpire's real call; the 2026 reader must flip them back. 5% of reviewed takes get no challenge
row (an ordinary replay review) and must come out `known` = False. Locations are the mid-plate rebuild, as 2026 reports them.
Games with an even game_pk get a mock raw feed (plate umpire + reviewDetails, the preferred source) and NO extract `ump`;
odd games have no feed and use the extract's `ump` plus the challenge table (the fallback), so both paths are exercised.
In feed games every reviewed take has reviewDetails (non-ABS reviews as reviewType "NO", never overturned here).
"""
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

import zone

CODE = {"called_strike": "C", "ball": "B", "blocked_ball": "*B", "swinging_strike": "S", "foul": "F", "hit_into_play": "X",
        "foul_tip": "T", "swinging_strike_blocked": "W", "hit_by_pitch": "H", "pitchout": "P", "foul_bunt": "L", "missed_bunt": "M"}


def savant_as_statsapi(season, seed=26):
    assert season <= 2025
    cols = ["game_pk", "game_date", "home_team", "game_type", "inning", "inning_topbot", "stand", "balls", "strikes", "plate_x",
            "plate_z", "sz_top", "sz_bot", "description", "events", "at_bat_number", "pitch_number", "pitcher", "batter",
            "outs_when_up", "on_1b", "on_2b", "on_3b", "home_score", "away_score", "release_speed", "vx0", "vy0", "vz0", "ax", "ay", "az"]
    t = pq.read_table(f"{zone.PITCH}/{season}.parquet", columns=cols).to_pandas()
    t = t[t.game_type == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
    # plate umpire as the extract would carry it (MLBAM id), from the same Retrosheet join the development reader uses
    t["date"] = pd.to_datetime(t.game_date)
    code = dict(zone.TEAM, ATH="OAK" if season <= 2024 else "ATH")
    t["rhome"] = t.home_team.map(lambda s: code.get(s, s))
    first = t[(t.inning == 1) & (t.inning_topbot == "Top")].drop_duplicates("game_pk")[["game_pk", "date", "rhome", "pitcher"]]
    g = first.rename(columns={"pitcher": "sp"}).merge(zone.retro_games(season, zone.register_umps()), on=["date", "rhome", "sp"], how="left")
    t = t.merge(g[["game_pk", "ump"]], on="game_pk", how="left")
    x, z = zone.mid_plate(t)
    # post-PA base/out state = the next PA's pre-pitch state in the same half-inning (3 outs, empty bases at the half's end)
    pa = t.drop_duplicates(["game_pk", "at_bat_number"])[["game_pk", "at_bat_number", "inning", "inning_topbot", "outs_when_up", "on_1b", "on_2b", "on_3b"]].copy()
    nx = pa.groupby(["game_pk", "inning", "inning_topbot"]).shift(-1)
    pa["outs_end"] = nx.outs_when_up.fillna(3)
    for b, o in (("on_1b", "on1"), ("on_2b", "on2"), ("on_3b", "on3")):
        pa[o] = np.where(nx.outs_when_up.isna(), np.nan, nx[b])
    t = t.merge(pa[["game_pk", "at_bat_number", "outs_end", "on1", "on2", "on3"]], on=["game_pk", "at_bat_number"])
    last = t.groupby(["game_pk", "at_bat_number"]).pitch_number.transform("max") == t.pitch_number
    raw = pd.DataFrame({
        "game_pk": t.game_pk, "game_date": t.game_date.astype(str).str[:10], "venue": t.home_team, "at_bat": t.at_bat_number - 1,
        "inning": t.inning, "top": t.inning_topbot == "Top", "batter": t.batter, "pitcher": t.pitcher, "stand": t.stand,
        "event": t.events.where(last), "outs_end": t.outs_end, "on1": t.on1, "on2": t.on2, "on3": t.on3, "ump": t.ump,
        "pitch_n": t.pitch_number, "last": last, "balls": t.balls, "strikes": t.strikes, "call": t.description.map(CODE),
        "px": x, "pz": z, "sz_top": t.sz_top, "sz_bot": t.sz_bot, "review": False, "speed": t.release_speed})
    truth_y = t.description.map(zone.TAKE_SAV)
    truth_margin = (t.home_score - t.away_score).abs()
    # mock reviews near the rulebook edge
    rng = np.random.default_rng(seed)
    take = raw.call.isin(zone.TAKE_API.keys()).to_numpy()
    zn = (raw.pz - raw.sz_bot) / (raw.sz_top - raw.sz_bot)
    near = take & ((np.abs(raw.px.abs() - 0.83) < 2 / 12) | (np.abs(zn - 0) < 0.08) | (np.abs(zn - 1) < 0.08)).to_numpy()
    rev = near & (rng.random(len(raw)) < 0.02)
    ot = rev & (rng.random(len(raw)) < 0.5)
    nochal = rev & (rng.random(len(raw)) < 0.05)
    raw.loc[rev, "review"] = True
    flip = {"C": "B", "B": "C", "*B": "C"}
    raw.loc[ot, "call"] = raw.loc[ot, "call"].map(flip)
    feed_game = (raw.game_pk % 2 == 0).to_numpy()
    feeds = {}
    for pk, u in raw[feed_game].groupby("game_pk").ump.first().items():
        feeds[int(pk)] = {"game_pk": int(pk), "ump": int(u) if pd.notna(u) else None, "reviews": []}
    fr = raw[rev & feed_game]
    for pk, ab, pn, o, nc in zip(fr.game_pk, fr.at_bat, fr.pitch_n, ot[rev & feed_game], nochal[rev & feed_game]):
        feeds[int(pk)]["reviews"].append({"at_bat": int(ab), "pitch_n": int(pn), "ot": int(o and not nc), "rtype": "NO" if nc else "MJ",
                                          "team": None, "call": None})
    # a non-ABS review is never an overturned ball/strike: undo the mock flip there so truth stays consistent
    undo = rev & nochal & ot & feed_game
    raw.loc[undo, "call"] = raw.loc[undo, "call"].map(flip)
    ot = ot & ~undo
    raw.loc[feed_game, "ump"] = np.nan
    cm = rev & ~nochal & ~feed_game
    chal = pd.DataFrame({"game_pk": raw.game_pk[cm], "event_inning": raw.inning[cm], "player_at_bat": raw.batter[cm], "pitcher": raw.pitcher[cm],
                         "pre_ball_count": raw.balls[cm], "pre_strike_count": raw.strikes[cm],
                         "plate_X": raw.px[cm] + rng.normal(0, 0.002, cm.sum()), "plate_Z": raw.pz[cm] + rng.normal(0, 0.002, cm.sum()),
                         "ot": ot[cm].astype(int), "orig_strike": truth_y[cm].astype(int), "chal": 1, "play_id": np.arange(cm.sum())})
    truth = pd.DataFrame({"game_pk": raw.game_pk, "at_bat": raw.at_bat, "pitch_n": raw.pitch_n, "y_true": truth_y, "margin_true": truth_margin,
                          "rev": rev, "ot": ot, "nochal": nochal & ~feed_game, "feed_game": feed_game})
    return raw, chal, feeds, truth


def check(tk, truth):
    """Compare the 2026 reader's rebuilt original calls and score margins with the known truth (joined on game and pitch)."""
    tr = truth.assign(pid=truth.at_bat * 100 + truth.pitch_n)
    m = tk[["game_pk", "pid", "y", "known", "margin"]].merge(tr, on=["game_pk", "pid"], how="left")
    kn = m.known.to_numpy(bool)
    return {"mock_reviewed": int(truth.rev.sum()), "mock_overturned": int(truth.ot.sum()), "mock_unknown_expected_fallback_games": int(truth.nochal.sum()),
            "mock_feed_games": int(truth.game_pk[truth.feed_game].nunique()),
            "takes_joined": int(m.y_true.notna().sum()), "takes": int(len(m)),
            "orig_call_accuracy_known_takes": round(float((m.y.to_numpy()[kn] == m.y_true.to_numpy()[kn]).mean()), 5),
            "unknown_equals_unchallenged_reviews": bool(((~kn) == m.nochal.to_numpy(bool)).all()),
            "margin_rebuild_exact_share": round(float((m.margin == m.margin_true).mean()), 4),
            "margin_rebuild_within_1": round(float(((m.margin - m.margin_true).abs() <= 1).mean()), 4)}
