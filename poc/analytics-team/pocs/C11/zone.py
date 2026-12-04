"""C11 "Tonight's zone by the third inning": one function per calculation.

Every season, development (Statcast 2023-2025) or judge (Stats API 2026), is reduced to the same
take table, so the tests never branch on the source. Run from the worktree root.

Reuse: `poc/analytics/lib/harness.py` (cluster_boot, the game bootstrap). The league call model,
surplus and covariance logic start from the C11 screen probe (screen/scratch/C11/probe.py); the
mid-plate rebuild is C26's geometry (screen/scratch/C26/probe_plane.py); the original-call
rebuild follows the ABS study's join (poc/value-discovery/agents/abs-challenge/prep.py).

Terms: surplus = called strikes beyond the league model, in logit units, one-step estimate
sum(y - p) / sum(p(1 - p)); its noise variance is 1 / sum(p(1 - p)) ("info").
"""
import glob
import gzip
import json
import os
import sys
import zipfile

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

pa.set_cpu_count(1)
pa.set_io_thread_count(1)

ROOT = "/home/user/baseball-theater/.claude/worktrees"
sys.path.insert(0, f"{ROOT}/poc-analytics-team/poc/analytics/lib")
from harness import cluster_boot  # noqa: E402  (shared game bootstrap)

PITCH = f"{ROOT}/poc-value-discovery/poc/value-discovery/data/savant_pitch"
RETRO = f"{ROOT}/poc-war-research/poc/war/data/retrosheet"
REG = f"{ROOT}/poc-war-research/poc/war/data/register"
LAB = f"{ROOT}/poc-analytics/poc/analytics/data"
CHAL = f"{ROOT}/poc-value-discovery/poc/value-discovery/agents/abs-challenge/scratch/challenges2026.parquet"
SCRATCH = f"{ROOT}/poc-analytics-team/poc/analytics-team/pocs/C11/scratch"

# Statcast home-team code -> Retrosheet code. Oakland is "ATH" in Statcast all three seasons but
# "OAK" in Retrosheet 2023-24 and "ATH" in 2025: the screen's 96.6% match came from this.
TEAM = {"AZ": "ARI", "CHC": "CHN", "CWS": "CHA", "KC": "KCA", "LAA": "ANA", "LAD": "LAN", "NYM": "NYN", "NYY": "NYA",
        "SD": "SDN", "SF": "SFN", "STL": "SLN", "TB": "TBA", "WSH": "WAS"}
TAKE_SAV = {"called_strike": 1, "ball": 0, "blocked_ball": 0}
TAKE_API = {"C": 1, "B": 0, "*B": 0}
PA_EVENTS = {"field_out", "strikeout", "grounded_into_double_play", "force_out", "sac_fly", "field_error", "fielders_choice",
             "fielders_choice_out", "double_play", "strikeout_double_play", "sac_fly_double_play", "triple_play", "walk",
             "intent_walk", "hit_by_pitch", "single", "double", "triple", "home_run", "sac_bunt", "sac_bunt_double_play",
             "catcher_interf"}
K_EV = {"strikeout", "strikeout_double_play"}
BB_EV = {"walk"}                      # intentional walks are not zone-driven
LOW = 0.3                             # low region: normalized height below 0.3 of the zone
EDGE = (0.1, 0.9)                     # edge calls: league p between 0.1 and 0.9
# Test (b) ratio leg. Materiality floor 0.15 (lead's decision 2026-12-04, set AFTER development showed 0.20, 0.24, 0.38);
# the screen's original 0.50 rule is still computed and reported as a description.
RATIO_FLOOR = 0.15
RATIO_HALF = 0.50
# The alternative the early read must beat in test (b): umpire prior (faded career), umpire last 3 games, venue previous 3 games
# under other umpires, earlier games of this series, late score margin; the tilt variant adds the tilt versions.
ALT = {"th": ["prior", "ump3", "park3", "ser", "mg"],
       "tl": ["prior", "ump3", "park3", "ser", "mg", "prior_l", "ump3_l", "park3_l", "ser_l"]}

# Frozen constants (estimated on development seasons 2023-2025 by dev.py; see PREREG.md).
FROZEN = {"tau_ump2": 0.040, "tau_game2_cross": 0.077, "tau_tilt2_cross": 0.10, "half_life_games": 30}


# ---------------------------------------------------------------- plumbing: umpires and ids
def register_umps():
    """Retrosheet id -> MLBAM id for every person in the Chadwick register (umpires included)."""
    parts = [pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype=str) for f in sorted(glob.glob(f"{REG}/people-*.csv"))]
    r = pd.concat(parts).dropna()
    return dict(zip(r.key_retro, r.key_mlbam.astype(int)))


def retro_games(year, reg):
    """One row per Retrosheet regular-season game: date, home code, home starting pitcher (MLBAM) and plate umpire (MLBAM).

    The home starter tells doubleheader games apart, so no game is dropped for being a doubleheader."""
    z = zipfile.ZipFile(f"{RETRO}/{year}plays.zip")
    d = pd.read_csv(z.open(f"{year}plays.csv"), usecols=["gid", "vis_home", "pitcher", "umphome", "gametype"], dtype=str)
    d = d[d.gametype == "regular"]
    sp = d[d.vis_home == "0"].drop_duplicates("gid")
    return pd.DataFrame({"rhome": sp.gid.str[:3].to_numpy(), "date": pd.to_datetime(sp.gid.str[3:11], format="%Y%m%d").to_numpy(),
                         "sp": sp.pitcher.map(reg).to_numpy(), "ump": sp.umphome.map(reg).to_numpy()})


# ---------------------------------------------------------------- plumbing: geometry
def mid_plate(d):
    """Location at mid-plate (y = 8.5 in from the back tip), from the Statcast 9-parameter path anchored at plate_x/plate_z (front, y = 17 in).

    Umpires call closest to mid-plate (C26), the ABS plane; 2026 Savant/Stats API locations are reported there."""
    vy0, ay = d.vy0.to_numpy(), d.ay.to_numpy()

    def t_at(y):
        return (-vy0 - np.sqrt(vy0 ** 2 - 2 * ay * (50 - y))) / ay

    t1 = t_at(17 / 12)
    dt = t_at(8.5 / 12) - t1
    vz1 = d.vz0.to_numpy() + d.az.to_numpy() * t1
    vx1 = d.vx0.to_numpy() + d.ax.to_numpy() * t1
    z = d.plate_z.to_numpy() + vz1 * dt + 0.5 * d.az.to_numpy() * dt ** 2
    x = d.plate_x.to_numpy() + vx1 * dt + 0.5 * d.ax.to_numpy() * dt ** 2
    return x, z


# ---------------------------------------------------------------- plumbing: series
def series_ids(games, season, min_overlap=4, max_gap=2):
    """Series key for each game: same venue, at most `max_gap` days after the previous game there, and the same visiting
    lineup (at least `min_overlap` top-half batters in common). The 2026 extract has no team columns, so both sources use
    lineups; on Statcast this is checked against `away_team` (series_agreement in the loader's diag).
    `games`: game_pk, date, park, bat (frozenset of top-half batters)."""
    g = games.sort_values(["park", "date", "game_pk"]).reset_index(drop=True)
    sid, cur = np.zeros(len(g), int), 0
    pp, pd_, pb = None, None, frozenset()
    for i, (pk, d, b) in enumerate(zip(g.park, g.date, g.bat)):
        if pk != pp or (d - pd_).days > max_gap or len(b & pb) < min_overlap:
            cur += 1
        sid[i] = cur
        pp, pd_, pb = pk, d, b
    return dict(zip(g.game_pk, [f"{season}_{x}" for x in sid]))


def _series_from_pitches(t, season, top_mask, park_col):
    games = t[top_mask].groupby("game_pk").agg(date=("date", "first"), park=(park_col, "first"), bat=("batter", lambda x: frozenset(x))).reset_index()
    return series_ids(games, season), games


# ---------------------------------------------------------------- loaders: one take table per season
TK_COLS = ["season", "game_pk", "date", "park", "ump", "inning", "half", "stand", "balls", "strikes", "x", "z", "top", "bot",
           "y", "y_final", "known", "margin", "catcher", "pid", "series"]


def load_savant(season, plane="mid"):
    """Development season from Statcast: takes, plate appearances and pitch speeds, umpire joined from Retrosheet."""
    cols = ["game_pk", "game_date", "home_team", "game_type", "inning", "inning_topbot", "stand", "balls", "strikes", "plate_x",
            "plate_z", "sz_top", "sz_bot", "description", "fielder_2", "events", "at_bat_number", "pitch_number", "pitcher",
            "home_score", "away_score", "release_speed", "vx0", "vy0", "vz0", "ax", "ay", "az", "batter", "away_team"]
    t = pq.read_table(f"{PITCH}/{season}.parquet", columns=cols).to_pandas()
    t = t[t.game_type == "R"]
    t["date"] = pd.to_datetime(t.game_date)
    code = dict(TEAM, ATH="OAK" if season <= 2024 else "ATH")
    t["rhome"] = t.home_team.map(lambda s: code.get(s, s))
    first = t[(t.inning == 1) & (t.inning_topbot == "Top")].sort_values(["game_pk", "at_bat_number", "pitch_number"]).drop_duplicates("game_pk")
    g = first[["game_pk", "date", "rhome", "pitcher"]].rename(columns={"pitcher": "sp"})
    rg = retro_games(season, register_umps())
    g = g.merge(rg, on=["date", "rhome", "sp"], how="left")
    match = float(g.ump.notna().mean())
    t = t.merge(g[["game_pk", "ump"]], on="game_pk", how="left")
    t = t[t.ump.notna()]
    t["half"] = np.where(t.inning_topbot == "Top", "T", "B")
    t["park"] = t.home_team + str(season)
    ser, games = _series_from_pitches(t, season, (t.inning_topbot == "Top").to_numpy(), "park")
    t["series"] = t.game_pk.map(ser)
    chk = series_ids(games.assign(bat=games.game_pk.map(t.groupby("game_pk").away_team.first()).map(lambda a: frozenset([a]))), season, 1)
    gs = games.sort_values(["park", "date", "game_pk"])
    a1, a2 = gs.game_pk.map(ser), gs.game_pk.map(chk)
    agree = float(((a1 == a1.shift()) == (a2 == a2.shift())).mean())
    tk = t[t.description.isin(TAKE_SAV.keys())].copy()
    if plane == "mid":
        tk["x"], tk["z"] = mid_plate(tk)
    else:
        tk["x"], tk["z"] = tk.plate_x, tk.plate_z
    tk = tk.rename(columns={"sz_top": "top", "sz_bot": "bot", "fielder_2": "catcher"})
    tk["y"] = tk.description.map(TAKE_SAV).astype(np.int8)
    tk["y_final"] = tk.y
    tk["known"] = True
    tk["pid"] = (tk.at_bat_number - 1) * 100 + tk.pitch_number
    tk["margin"] = (tk.home_score - tk.away_score).abs()
    tk["season"] = season
    tk = tk.dropna(subset=["x", "z", "top", "bot"])[TK_COLS]
    pas = t[t.events.isin(PA_EVENTS)][["game_pk", "inning", "half", "events"]].rename(columns={"events": "event"})
    vel = t[["game_pk", "inning", "half", "pitcher", "release_speed"]].rename(columns={"release_speed": "speed"}).dropna()
    diag = {"games": int(len(g)), "ump_match": round(match, 4), "takes": int(len(tk)), "plane": plane, "series_agreement": round(agree, 4),
            "series": int(len(set(ser.values())))}
    return tk.reset_index(drop=True), pas.reset_index(drop=True), vel.reset_index(drop=True), diag


def statsapi_raw(season):
    """Read the Stats API per-game extract (only the columns this test needs). Used only at the judging step for 2026."""
    cols = ["game_pk", "game_date", "venue", "at_bat", "inning", "top", "batter", "pitcher", "stand", "event", "outs_end", "on1",
            "on2", "on3", "ump", "pitch_n", "last", "balls", "strikes", "call", "px", "pz", "sz_top", "sz_bot", "review", "speed"]
    fs = sorted(glob.glob(f"{LAB}/statsapi_1_{season}/*.parquet"))
    parts = []
    for f in fs:
        have = pq.read_schema(f).names
        parts.append(pq.read_table(f, columns=[c for c in cols if c in have]).to_pandas())
    return pd.concat(parts, ignore_index=True)


def rebuild_margin(s):
    """Score margin |home - away| before each pitch, rebuilt from base-out states (the extract has no score).

    Runs on a play = runners before + batter (if his PA ended) - runners after - outs added. Exact when all runner
    movement is inside plays, which is how the Stats API files steals and pickoffs (as events inside the at-bat). A play that
    makes the third out scores no runs here."""
    p = s[s["last"].astype(bool)].sort_values(["game_pk", "at_bat"]).copy()
    p["n_post"] = p[["on1", "on2", "on3"]].notna().sum(axis=1)
    p["hk"] = p.game_pk.astype(str) + p.inning.astype(str) + p.top.astype(str)
    p["n_pre"] = p.groupby("hk").n_post.shift(1).fillna(0)
    p["o_pre"] = p.groupby("hk").outs_end.shift(1).fillna(0)
    bat = p.event.isin(PA_EVENTS).astype(int)
    p["runs"] = (p.n_pre + bat - p.n_post - (p.outs_end.fillna(0) - p.o_pre)).clip(lower=0)
    p.loc[p.outs_end >= 3, "runs"] = 0              # stranded runners leave the bases without scoring (time plays are ignored)
    p["home_r"] = np.where(p.top.astype(bool), 0, p.runs)
    p["away_r"] = np.where(p.top.astype(bool), p.runs, 0)
    cs = p.groupby("game_pk")[["home_r", "away_r"]].cumsum()
    p["m_after"] = (cs.home_r - cs.away_r)
    p["m_before"] = p.groupby("game_pk").m_after.shift(1).fillna(0)
    m = s[["game_pk", "at_bat"]].merge(p[["game_pk", "at_bat", "m_before"]], on=["game_pk", "at_bat"], how="left")
    return m.m_before.fillna(0).abs().to_numpy()


def original_calls(tk, chal):
    """Rebuild the umpire's ORIGINAL call for reviewed takes: flip `y_final` back where an ABS challenge was overturned.

    `review` in the extract is bool(reviewDetails), true for challenges and other replay reviews alike, and `call` is the
    final call. The overturn flag comes from the Savant challenge table (one row per challenge), joined on game, inning,
    batter, pitcher and pre-pitch count, nearest location first. This is the FALLBACK source, used only for games whose raw
    feed is missing (flip_from_feeds is preferred). Reviewed takes that find no challenge row are marked unknown (`known` = False): the original-call read drops them, the final-call read keeps them."""
    rv = tk[tk.review].reset_index()
    ch = chal[chal.chal == 1][["game_pk", "event_inning", "player_at_bat", "pitcher", "pre_ball_count", "pre_strike_count", "plate_X",
                                 "plate_Z", "ot", "orig_strike", "play_id"]]
    m = rv.merge(ch, left_on=["game_pk", "inning", "batter", "pitcher", "balls", "strikes"],
                 right_on=["game_pk", "event_inning", "player_at_bat", "pitcher", "pre_ball_count", "pre_strike_count"])
    m["dd"] = (m.px - m.plate_X).abs() + (m.pz - m.plate_Z).abs()
    m = m.sort_values("dd").drop_duplicates("play_id").drop_duplicates("index")
    tk = tk.copy()
    tk["ot"] = 0
    tk.loc[m["index"].to_numpy(), "ot"] = m.ot.to_numpy()
    tk["y"] = np.where(tk.ot == 1, 1 - tk.y_final, tk.y_final).astype(np.int8)
    matched = tk.index.isin(m["index"])
    unknown = tk.review & ~matched
    diag = {"reviewed_takes": int(tk.review.sum()), "matched_challenges": int(matched.sum()), "overturned_flipped": int(tk.ot.sum()),
            "unmatched_reviewed_unknown": int(unknown.sum()), "challenges_in_table": int(len(ch)),
            "plane_check_median_abs_dz_ft": round(float(m.dd.median()), 4) if len(m) else None,
            "plane_check_median_signed_dz_ft": round(float((m.pz - m.plate_Z).median()), 4) if len(m) else None,
            "orig_matches_table": round(float((tk.loc[m["index"], "y"].to_numpy() == m.orig_strike.to_numpy()).mean()), 4) if len(m) else None}
    tk["known"] = ~unknown
    return tk, diag


ABS_TYPES = {"MJ"}   # reviewType of an ABS ball/strike challenge; only these flip a call (adversary fix 2)


def feed_info(path):
    """From one raw Stats API game feed (v1.1 feed/live JSON, gzipped): the plate umpire's MLBAM id
    (liveData.boxscore.officials, officialType "Home Plate"), every review, and gameData.absChallenges for reconciliation.

    Reviews are read at the PITCH level and at the PLAY level, with additionalReviews at both (adversary fix 1, its
    verify/C11/fix_feed_info.py): a challenge of the pitch that ends a plate appearance (called strike three, ball four) is
    stored on the play, and is attributed to the play's last isPitch event. Keys match the extract (at_bat = atBatIndex,
    pitch_n = 1-based index among isPitch events). Tested only on the three 2024 sample feeds (test_feed_info.py)."""
    with gzip.open(path) as fh:
        f = json.load(fh)
    ld = f["liveData"]
    ump = next((o.get("official", {}).get("id") for o in ld.get("boxscore", {}).get("officials", []) if o.get("officialType") == "Home Plate"), None)
    rev = []
    for play in ld["plays"]["allPlays"]:
        ab = play.get("about", {}).get("atBatIndex")
        ps = [e for e in play.get("playEvents", []) if e.get("isPitch")]
        for i, e in enumerate(ps):
            rd = e.get("reviewDetails")
            for r in ([rd] + list(rd.get("additionalReviews", []))) if rd else []:
                rev.append({"at_bat": ab, "pitch_n": i + 1, "ot": int(bool(r.get("isOverturned"))), "rtype": r.get("reviewType"),
                            "team": r.get("challengeTeamId"), "call": e.get("details", {}).get("call", {}).get("code"), "level": "pitch"})
        prd = play.get("reviewDetails")
        if prd and ps:
            for r in [prd] + list(prd.get("additionalReviews", [])):
                if r.get("reviewType") in ABS_TYPES:      # a ball/strike challenge on the play = its last pitch
                    rev.append({"at_bat": ab, "pitch_n": len(ps), "ot": int(bool(r.get("isOverturned"))), "rtype": r.get("reviewType"),
                                "team": r.get("challengeTeamId"), "call": ps[-1].get("details", {}).get("call", {}).get("code"), "level": "play"})
    return {"game_pk": f["gameData"]["game"]["pk"], "ump": ump, "reviews": rev, "abs_summary": f["gameData"].get("absChallenges")}


def load_feeds(season):
    """feed_info for every raw feed of the season (statsapi_raw_1_<season>/<game_pk>.json.gz), cached in scratch.
    Returns ({game_pk: info}, complete) where complete = the fetch's DONE marker exists."""
    d = f"{LAB}/statsapi_raw_1_{season}"
    if not os.path.isdir(d):
        return {}, False
    cache = f"{SCRATCH}/feed_info_v2_{season}.json"
    have = {}
    if os.path.exists(cache):
        have = {int(k): v for k, v in json.load(open(cache)).items()}
    for fp in sorted(glob.glob(f"{d}/*.json.gz")):
        pk = int(os.path.basename(fp).split(".")[0])
        if pk not in have:
            try:
                have[pk] = feed_info(fp)
            except Exception as e:  # a truncated file counts as missing; that game falls back
                print("feed unreadable", pk, repr(e)[:80], flush=True)
    os.makedirs(SCRATCH, exist_ok=True)
    json.dump({str(k): v for k, v in have.items()}, open(cache, "w"))
    return have, os.path.exists(f"{d}/DONE")


def _feed_reviews(feeds):
    rows = [{"game_pk": pk, **r} for pk, v in feeds.items() for r in v["reviews"]]
    return pd.DataFrame(rows, columns=["game_pk", "at_bat", "pitch_n", "ot", "rtype", "team", "call", "level"])


def flip_from_feeds(tk, feeds):
    """Original call from the raw feeds (PREFERRED source). Duplicate keys are dropped first, keeping the overturned row.
    Flip `y_final` back ONLY for an overturned ABS challenge (reviewType MJ); an overturned review of any other type on a
    take is `known` = False (adversary fix 2). `known` comes from the feed's own review list: a take with a feed review is
    resolved even if the extract's `review` flag is False (play-level challenges); a take the extract flags but the feed
    does not is unknown."""
    rv = _feed_reviews(feeds).sort_values("ot", ascending=False).drop_duplicates(["game_pk", "at_bat", "pitch_n"])
    tk = tk.copy()
    m = tk[["game_pk", "at_bat", "pitch_n"]].merge(rv[["game_pk", "at_bat", "pitch_n", "ot", "rtype", "level"]], on=["game_pk", "at_bat", "pitch_n"], how="left")
    has = m.ot.notna().to_numpy()
    ot = m.ot.fillna(0).astype(int).to_numpy() == 1
    mj = m.rtype.isin(ABS_TYPES).to_numpy()
    flip = ot & mj
    other_ot = ot & ~mj
    tk["ot"] = flip.astype(int)
    tk["y"] = np.where(flip, 1 - tk.y_final, tk.y_final).astype(np.int8)
    tk["known"] = ~(other_ot | (tk.review.to_numpy() & ~has))
    diag = {"feed_reviewed_takes": int(has.sum()), "feed_flipped_MJ": int(flip.sum()),
            "feed_flipped_play_level": int((flip & (m.level == "play").to_numpy()).sum()),
            "overturned_take_reviews_by_type": {str(k): int(v) for k, v in m.rtype[ot].value_counts().items()},
            "unknown_non_MJ_overturned": int(other_ot.sum()), "unknown_flagged_without_feed_review": int((tk.review.to_numpy() & ~has).sum())}
    return tk, diag


def reconcile_feeds(feeds, s):
    """Checks that can fail, run before any outcome (adversary fix 3).
    rec_share: share of feed games (with an absChallenges summary) whose parsed MJ count and MJ overturn count equal the
    summary's used and successful challenges. call_share: share of feed review keys whose call code equals the extract's
    `call` at the same key (a missing key counts as unequal). Also whether any MJ review appears at all."""
    ok, n_sum = 0, 0
    for v in feeds.values():
        sm = v.get("abs_summary")
        if not sm:
            continue
        n_sum += 1
        mj = [r for r in v["reviews"] if r["rtype"] in ABS_TYPES]
        if not sm.get("hasChallenges"):
            ok += len(mj) == 0
            continue
        used = sum(sm.get(t, {}).get("usedSuccessful", 0) + sm.get(t, {}).get("usedFailed", 0) for t in ("away", "home"))
        won = sum(sm.get(t, {}).get("usedSuccessful", 0) for t in ("away", "home"))
        ok += (used == len(mj)) and (won == sum(r["ot"] for r in mj))
    rv = _feed_reviews(feeds)
    m = rv.merge(s[["game_pk", "at_bat", "pitch_n", "call"]].rename(columns={"call": "xcall"}), on=["game_pk", "at_bat", "pitch_n"], how="left")
    return {"feed_games": len(feeds), "feed_games_with_abs_summary": n_sum, "rec_share": (ok / n_sum) if n_sum else None,
            "review_keys": int(len(m)), "call_share": float((m.call == m.xcall).mean()) if len(m) else None,
            "mj_present": bool(rv.rtype.isin(ABS_TYPES).any())}


def load_statsapi(season, raw=None, chal=None, feeds=None):
    """Judge season from the Stats API extract, reduced to the same take table as load_savant.

    Plate umpire and overturns come from the raw feeds (load_feeds; lead's decision 2026-12-04) wherever a game's feed exists.
    For a game with no feed: the extract's `ump` if filled (the fetch code writes None, so usually not: the game is then
    dropped and counted) and the Savant challenge table for overturns. `raw`/`chal`/`feeds` let the dry run inject a
    Statcast season rewritten into these formats."""
    s = (statsapi_raw(season) if raw is None else raw).copy()
    s["margin"] = rebuild_margin(s)          # before the pitch_n > 0 filter, so pitchless PAs stay in the base-state chain (fix 7)
    s = s[s.pitch_n > 0].copy()
    complete = True
    if feeds is None:
        feeds, complete = load_feeds(season)
    if "ump" not in s:
        s["ump"] = np.nan
    fu = s.game_pk.map({pk: v["ump"] for pk, v in feeds.items()})
    games = s.game_pk.nunique()
    ump_diag = {"games_in_extract": int(games), "games_with_feed": int(s.game_pk[s.game_pk.isin(feeds)].nunique()), "feeds_complete": complete,
                "games_ump_from_feed": int(s.game_pk[fu.notna()].nunique()),
                "games_ump_from_extract": int(s.game_pk[fu.isna() & s.ump.notna()].nunique())}
    s["ump"] = fu.fillna(s.ump)
    ump_diag["games_dropped_no_umpire"] = int(games - s.game_pk[s.ump.notna()].nunique())
    ump_fill = float(s.ump.notna().mean())
    recon = reconcile_feeds(feeds, s) if feeds else {"feed_games": 0}
    s["half"] = np.where(s.top.astype(bool), "T", "B")
    s["date"] = pd.to_datetime(s.game_date)
    s["park"] = s.venue.astype(str)
    ser, _ = _series_from_pitches(s, season, s.top.astype(bool).to_numpy(), "park")
    s["series"] = s.game_pk.map(ser)
    s = s[s.ump.notna()]
    tk = s[s.call.isin(TAKE_API.keys())].copy()
    tk["y_final"] = tk.call.map(TAKE_API).astype(np.int8)
    tk["review"] = tk.review.fillna(False).astype(bool)
    tk = tk.dropna(subset=["px", "pz", "sz_top", "sz_bot"])
    if chal is None:
        chal = pd.read_parquet(CHAL) if os.path.exists(CHAL) else None
    in_feed = tk.game_pk.isin(feeds).to_numpy()
    parts, rdiag = [], dict(ump_diag)
    if in_feed.any():
        pf, d1 = flip_from_feeds(tk[in_feed], {k: v for k, v in feeds.items()})
        parts.append(pf)
        rdiag.update(d1)
    if (~in_feed).any():
        if chal is not None:
            pc, d2 = original_calls(tk[~in_feed], chal)
            rdiag.update({f"fallback_{k}": v for k, v in d2.items() if not k.startswith("plane")})
        else:
            pc = tk[~in_feed].assign(y=tk.y_final[~in_feed], known=~tk.review[~in_feed])
            rdiag["fallback"] = "challenge table MISSING: reviewed takes of feedless games dropped from the original-call read"
        parts.append(pc)
    if chal is not None:   # diagnostics only: the plane check, and agreement of the two overturn sources over EVERY take the table matches
        t2, d3 = original_calls(tk.assign(review=True), chal)
        rdiag.update({k: v for k, v in d3.items() if k.startswith("plane")})
        if in_feed.any():
            both = t2.index[in_feed & t2.known.to_numpy()]
            rdiag["feed_vs_table_overturn_agreement"] = round(float((parts[0].loc[both, "ot"] == t2.loc[both, "ot"]).mean()), 4) if len(both) else None
            rdiag["feed_vs_table_takes_compared"] = int(len(both))
    tk = pd.concat(parts).sort_index()
    tk = tk.drop(columns=["top"]).rename(columns={"px": "x", "pz": "z", "sz_top": "top", "sz_bot": "bot"})
    tk["catcher"] = np.nan
    tk["season"] = season
    tk["pid"] = tk.at_bat * 100 + tk.pitch_n
    tk = tk[TK_COLS].reset_index(drop=True)
    last = s[s["last"].astype(bool)]
    pas = last[last.event.isin(PA_EVENTS)][["game_pk", "inning", "half", "event"]]
    vel = s[["game_pk", "inning", "half", "pitcher", "speed"]].dropna()
    diag = {"games": int(s.game_pk.nunique()), "ump_fill_after_feeds": round(ump_fill, 4), "takes": int(len(tk)), "series": int(len(set(ser.values()))),
            "reconcile": recon, **rdiag}
    return tk, pas.reset_index(drop=True), vel.reset_index(drop=True), diag


def load_season(season, **kw):
    return load_savant(season, kw.get("plane", "mid")) if season <= 2025 else load_statsapi(season)


# ---------------------------------------------------------------- league call model
def _newton_offsets(lo, y, grp, mask=None, iters=8):
    """One additive logit offset per group, by Newton steps (groups are independent)."""
    m = np.ones(len(y), bool) if mask is None else mask
    g = pd.factorize(grp)[0]
    d = np.zeros(g.max() + 1)
    for _ in range(iters):
        q = 1 / (1 + np.exp(-(lo + d[g])))
        num = np.bincount(g[m], (y - q)[m], minlength=len(d))
        den = np.bincount(g[m], (q * (1 - q))[m], minlength=len(d))
        d += np.where(den > 0, num / np.maximum(den, 1e-9), 0)
    return pd.Series(d, index=pd.factorize(grp)[1])


def league_p(tk):
    """Expected called-strike probability for each take from this season's OWN takes, fitted 2-fold out of game.

    Location bins by batter side (x 1.2 in, height 5% of the batter's zone), smoothed to a coarser cell; one logit shift per
    count group; then one offset per (ISO week, height band). Fitting inside the evaluated season, with week offsets, means a
    league-wide change (the 2026 shorter top, a plane change, a mid-season drift) is part of the baseline, never a game effect."""
    tk = tk.copy()
    tk["zn"] = (tk.z - tk.bot) / (tk.top - tk.bot)
    tk["bx"] = np.floor(tk.x / 0.1).clip(-25, 25).astype(int)
    tk["bz"] = np.floor(tk.zn / 0.05).clip(-15, 35).astype(int)
    tk["cx"], tk["cz"] = tk.bx // 2, tk.bz // 2
    tk["cg"] = np.select([(tk.strikes == 2) & (tk.balls < 3), (tk.balls == 3) & (tk.strikes < 2), (tk.balls == 3) & (tk.strikes == 2)], [1, 2, 3], 0)
    tk["wb"] = tk.date.dt.isocalendar().week.astype(int).astype(str) + "_" + np.select([tk.zn < LOW, tk.zn > 0.7], ["L", "H"], "M")
    fold = (tk.game_pk % 2).to_numpy()
    p = np.empty(len(tk))
    y = tk.y.to_numpy().astype(float)
    for f in (0, 1):
        tr, te = tk[fold != f], tk[fold == f]
        c = tr.groupby(["stand", "cx", "cz"]).y.agg(["sum", "count"])
        c["pc"] = (c["sum"] + 0.5) / (c["count"] + 1)
        fc = tr.groupby(["stand", "bx", "bz", "cx", "cz"]).y.agg(["sum", "count"]).reset_index().merge(c.pc.reset_index(), on=["stand", "cx", "cz"])
        fc["pf"] = (fc["sum"] + 10 * fc.pc) / (fc["count"] + 10)

        def base(df):
            m = df[["stand", "bx", "bz", "cx", "cz"]].merge(fc[["stand", "bx", "bz", "pf"]], on=["stand", "bx", "bz"], how="left")
            m = m.merge(c.pc.reset_index(), on=["stand", "cx", "cz"], how="left")
            b = m.pf.fillna(m.pc).fillna(0.0).clip(0.002, 0.998).to_numpy()
            return np.log(b / (1 - b))

        lo_tr, lo_te = base(tr), base(te)
        ytr = y[fold != f]
        ptr = 1 / (1 + np.exp(-lo_tr))
        cs = _newton_offsets(lo_tr, ytr, tr.cg.to_numpy(), (ptr > 0.05) & (ptr < 0.95))
        lo_tr = lo_tr + cs.reindex(tr.cg.to_numpy()).fillna(0).to_numpy()
        lo_te = lo_te + cs.reindex(te.cg.to_numpy()).fillna(0).to_numpy()
        wk = _newton_offsets(lo_tr, ytr, tr.wb.to_numpy())
        lo_te = lo_te + wk.reindex(te.wb.to_numpy()).fillna(0).to_numpy()
        p[fold == f] = 1 / (1 + np.exp(-lo_te))
    tk["p"] = np.clip(p, 1e-4, 1 - 1e-4)
    tk["r"] = tk.y - tk.p
    tk["w"] = tk.p * (1 - tk.p)
    tk["low"] = tk.zn < LOW
    return tk


def log_loss(y, p):
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


# ---------------------------------------------------------------- game cells and priors
def game_cells(tk, late=(4, 9)):
    """Per game: surplus and info for each half (T/B) x period (E = innings 1-3, L = innings late[0]-late[1]), overall and low-tilt.

    Low tilt = surplus on low-region takes minus the overall surplus of the same cell (noise var ~ 1/I_low - 1/I_all)."""
    t = tk[(tk.inning <= 3) | ((tk.inning >= late[0]) & (tk.inning <= late[1]))].copy()
    t["per"] = np.where(t.inning <= 3, "E", "L")
    t["rl"], t["wl"] = t.r * t.low, t.w * t.low
    a = t.groupby(["game_pk", "half", "per"])[["r", "w", "rl", "wl"]].sum().unstack(["half", "per"])
    a.columns = [f"{v}_{h}{p}" for v, h, p in a.columns]
    G = t.groupby("game_pk").agg(date=("date", "first"), ump=("ump", "first"), park=("park", "first"), season=("season", "first"),
                                     series=("series", "first")).join(a)
    for h in "TB":
        for p in "EL":
            G[f"th_{h}{p}"] = G[f"r_{h}{p}"] / G[f"w_{h}{p}"]
            G[f"I_{h}{p}"] = G[f"w_{h}{p}"]
            G[f"tl_{h}{p}"] = G[f"rl_{h}{p}"] / G[f"wl_{h}{p}"] - G[f"th_{h}{p}"]
            G[f"Il_{h}{p}"] = 1 / (1 / G[f"wl_{h}{p}"] - 1 / G[f"w_{h}{p}"]).clip(lower=1e-6)
    whole = t.groupby("game_pk")[["r", "w", "rl", "wl"]].sum()
    G["thG"], G["IG"] = whole.r / whole.w, whole.w
    G["tlG"] = whole.rl / whole.wl - G.thG
    G["IlG"] = 1 / (1 / whole.wl - 1 / whole.w).clip(lower=1e-6)
    return G.reset_index().sort_values(["date", "game_pk"]).reset_index(drop=True)


def ump_prior(G, val, info, tau2, half_life):
    """Each game's umpire prior from STRICTLY EARLIER dates: exponentially weighted (half-life in his games) mean, shrunk to 0.

    Follows the NOTES "own norm" rule (this season plus last, faded over ~30 games, shrunk to the league). Returns the prior and
    its effective info. Same-date games (doubleheaders) never see each other."""
    G = G.reset_index(drop=True)
    out = np.zeros(len(G))
    ieff = np.zeros(len(G))
    lam = 0.5 ** (1 / half_life)
    for _, idx in G.groupby("ump").groups.items():
        idx = np.asarray(sorted(idx, key=lambda i: (G.at[i, "date"], G.at[i, "game_pk"])))
        dates = G.loc[idx, "date"].to_numpy()
        v = G.loc[idx, val].to_numpy()
        w = G.loc[idx, info].to_numpy()
        ok = np.isfinite(v) & np.isfinite(w)
        for j in range(len(idx)):
            prev = np.where((dates < dates[j]) & ok)[0]
            prev = prev[prev < j] if len(prev) else prev
            if len(prev) == 0:
                continue
            k = j - prev                                   # games ago
            a = lam ** k
            sw = (a * w[prev]).sum()
            mean = (a * w[prev] * v[prev]).sum() / sw
            ie = sw ** 2 / (a ** 2 * w[prev]).sum()
            out[idx[j]] = mean * tau2 / (tau2 + 1 / ie)
            ieff[idx[j]] = ie
    return out, ieff


def last_k(G, key, val, info, k=3, exclude_same_ump=False):
    """Info-weighted mean of `val` over the last k games of the same `key` (umpire or park) on earlier dates; 0 when none."""
    G = G.reset_index(drop=True)
    out = np.zeros(len(G))
    for _, idx in G.groupby(key).groups.items():
        idx = np.asarray(sorted(idx, key=lambda i: (G.at[i, "date"], G.at[i, "game_pk"])))
        dates = G.loc[idx, "date"].to_numpy()
        ump = G.loc[idx, "ump"].to_numpy()
        v = G.loc[idx, val].to_numpy()
        w = G.loc[idx, info].to_numpy()
        for j in range(len(idx)):
            prev = np.where((dates < dates[j]) & np.isfinite(v))[0]
            if exclude_same_ump:
                prev = prev[ump[prev] != ump[j]]
            prev = prev[-k:]
            if len(prev):
                out[idx[j]] = (w[prev] * v[prev]).sum() / w[prev].sum()
    return out


def add_priors(G, frozen=FROZEN):
    """Live-available alternatives for each game: umpire prior (overall, tilt), umpire last 3, venue previous 3 under other umpires,
    and the earlier games of this series (same two teams, other plate umpires: the series environment)."""
    G = G.copy()
    G["prior"], G["prior_I"] = ump_prior(G, "thG", "IG", frozen["tau_ump2"], frozen["half_life_games"])
    G["prior_l"], _ = ump_prior(G, "tlG", "IlG", frozen["tau_ump2"], frozen["half_life_games"])
    G["ump3"] = last_k(G, "ump", "thG", "IG")
    G["park3"] = last_k(G, "park", "thG", "IG", exclude_same_ump=True)
    G["ump3_l"] = last_k(G, "ump", "tlG", "IlG")
    G["park3_l"] = last_k(G, "park", "tlG", "IlG", exclude_same_ump=True)
    G["ser"] = last_k(G, "series", "thG", "IG", k=10)            # earlier games of THIS series (round-2 umpires lens, lead 2026-12-04)
    G["ser_l"] = last_k(G, "series", "tlG", "IlG", k=10)
    return G


def loo_season_means(G, val, info):
    """For each game: the umpire's info-weighted mean of `val` over his OTHER games this season, split by game parity.

    Returns (mA, mB): means over his other games with even / odd within-season index. Subtracting mA from one deviation and
    mB from the other removes his season level without sharing estimation noise between the two (so it cannot fake covariance)."""
    G = G.reset_index(drop=True)
    mA = np.full(len(G), np.nan)
    mB = np.full(len(G), np.nan)
    for _, idx in G.groupby(["ump", "season"]).groups.items():
        idx = np.asarray(sorted(idx, key=lambda i: (G.at[i, "date"], G.at[i, "game_pk"])))
        v = G.loc[idx, val].to_numpy()
        w = G.loc[idx, info].to_numpy()
        ok = np.isfinite(v) & np.isfinite(w)
        par = np.arange(len(idx)) % 2
        for j in range(len(idx)):
            for p, dst in ((0, mA), (1, mB)):
                s = ok & (par == p) & (np.arange(len(idx)) != j)
                if s.sum() >= 3:
                    dst[idx[j]] = (w[s] * v[s]).sum() / w[s].sum()
    return mA, mB


# ---------------------------------------------------------------- test (a): cross-half persistence
def cov_pairs(G, kind="th", ref="loo", windows=("E", "L")):
    """Per-game deviation pairs for the cross-half and same-half covariances.

    kind 'th' = overall surplus, 'tl' = low tilt. ref 'loo' = minus the umpire's season level from his other games (parity split);
    ref 'prior' = minus the live prior from earlier dates. Returns a frame with columns for both pairings of each design."""
    G = G.reset_index(drop=True)
    E, L = windows
    val = "thG" if kind == "th" else "tlG"
    info = "IG" if kind == "th" else "IlG"
    if ref == "loo":
        mA, mB = loo_season_means(G, val, info)
    else:
        mA = mB = (G.prior if kind == "th" else G.prior_l).to_numpy()
    d = pd.DataFrame({"game_pk": G.game_pk, "season": G.season})
    for h in "TB":
        d[f"e{h}"] = G[f"{kind}_{h}{E}"].to_numpy() - mA
        d[f"l{h}"] = G[f"{kind}_{h}{L}"].to_numpy() - mB
    return d.replace([np.inf, -np.inf], np.nan).dropna()


def _cov(a, b):
    a = a - a.mean()
    b = b - b.mean()
    return float((a * b).sum() / (len(a) - 1))


def cross_cov(d):
    """Cross-half: early of one battery's half against late of the OTHER half (no shared catcher, pitcher or hitter)."""
    return (_cov(d.eT.to_numpy(), d.lB.to_numpy()) + _cov(d.eB.to_numpy(), d.lT.to_numpy())) / 2


def same_cov(d):
    return (_cov(d.eT.to_numpy(), d.lT.to_numpy()) + _cov(d.eB.to_numpy(), d.lB.to_numpy())) / 2


def boot_games(d, fn, n=1000, seed=11):
    """Game bootstrap (harness.cluster_boot), 95% percentile interval of fn over resampled games."""
    arr = d.reset_index(drop=True)
    pos = {g: i for i, g in enumerate(arr.game_pk.to_numpy())}
    vals = cluster_boot(arr.game_pk.to_numpy(), lambda gs: fn(arr.iloc[[pos[g] for g in gs]]), n=n, seed=seed)
    return np.percentile(vals, [2.5, 97.5]), vals


def test_a(G, kind="th", n_boot=1000):
    d = cov_pairs(G, kind)
    c, s = cross_cov(d), same_cov(d)
    ci, bs = boot_games(d, cross_cov, n_boot)
    legs = {"ci_above_0": bool(ci[0] > 0), "same_above_0": bool(s > 0), "ratio_ge_0.50": bool(c >= 0.5 * s)}
    return {"games": len(d), "cross": c, "cross_ci": ci, "same": s, "ratio": c / s if s > 0 else np.nan, "legs": legs,
            "pass": bool(ci[0] > 0 and s > 0 and c >= 0.5 * s), "boot_sd": float(np.std(bs))}


# ---------------------------------------------------------------- test (b): log loss on late edge calls
def late_calls(tk, G, kind="th", frozen=FROZEN):
    """Late (innings 4-9) edge takes with the live alternatives and the shrunk CROSS-half early read attached."""
    t = tk[(tk.inning >= 4) & (tk.inning <= 9) & (tk.p > EDGE[0]) & (tk.p < EDGE[1])][["game_pk", "half", "y", "p", "margin", "low"]].copy()
    if kind == "tl":
        t = t[t.low]
    Gi = G.set_index("game_pk")
    tau = frozen["tau_game2_cross"] if kind == "th" else frozen["tau_tilt2_cross"]
    rows = []
    for h, o in (("T", "B"), ("B", "T")):              # late calls in half h are forecast from the early calls of half o
        if kind == "th":
            th, I, pr = Gi[f"th_{o}E"], Gi[f"I_{o}E"], Gi.prior
        else:
            th, I, pr = Gi[f"tl_{o}E"], Gi[f"Il_{o}E"], Gi.prior_l
        e = ((th - pr) * tau / (tau + 1 / I)).fillna(0.0)
        rows.append(pd.DataFrame({"game_pk": Gi.index, "half": h, "early": e.to_numpy()}))
    ex = pd.concat(rows)
    cols = [c for c in ALT[kind] if c != "mg"]
    t = t.merge(ex, on=["game_pk", "half"]).merge(G[["game_pk"] + cols], on="game_pk")
    t["mg"] = np.minimum(t.margin, 8) / 8
    t["lo"] = np.log(t.p / (1 - t.p))
    return t.reset_index(drop=True)


def _fit_logit(t, cols, iters=12):
    X = np.column_stack([np.ones(len(t))] + [t[c].to_numpy(float) for c in cols])
    b = np.zeros(X.shape[1])
    lo, y = t.lo.to_numpy(), t.y.to_numpy(float)
    for _ in range(iters):
        q = 1 / (1 + np.exp(-(lo + X @ b)))
        b += np.linalg.solve(X.T @ (X * (q * (1 - q))[:, None]) + 1e-6 * np.eye(len(b)), X.T @ (y - q))
    return b


def _pred(t, cols, b):
    X = np.column_stack([np.ones(len(t))] + [t[c].to_numpy(float) for c in cols])
    return 1 / (1 + np.exp(-(t.lo.to_numpy() + X @ b)))


def crossfit_ll(t, cols):
    """Per-call log loss with coefficients fitted on the other half of the games (2-fold by game, inside the evaluated season)."""
    f = ((t.game_pk // 2) % 2).to_numpy()            # a different split from the league model's game_pk % 2
    out = np.empty(len(t))
    for k in (0, 1):
        b = _fit_logit(t[f != k], cols)
        out[f == k] = log_loss(t.y.to_numpy()[f == k], _pred(t[f == k], cols, b))
    return out


def test_b(tk, G, kind="th", n_boot=1000):
    t = late_calls(tk, G, kind)
    alt = ALT[kind]
    ref = "prior" if kind == "th" else "prior_l"
    t["l_lg"] = crossfit_ll(t, [])
    t["l_car"] = crossfit_ll(t, [ref])
    t["l_alt"] = crossfit_ll(t, alt)
    t["l_full"] = crossfit_ll(t, alt + ["early"])
    g = t.groupby("game_pk")[["l_lg", "l_car", "l_alt", "l_full"]].sum().reset_index()
    n = len(t)
    gain = float((g.l_alt - g.l_full).sum() / n)
    car = float((g.l_lg - g.l_car).sum() / n)
    g["n"] = t.groupby("game_pk").size().to_numpy()
    ci, bs = boot_games(g, lambda z: float((z.l_alt - z.l_full).sum() / z.n.sum()), n_boot)
    car_ci, _ = boot_games(g, lambda z: float((z.l_lg - z.l_car).sum() / z.n.sum()), n_boot)   # same resamples (same seed)
    return {"calls": n, "games": len(g), "ll_league": float(g.l_lg.sum() / n), "ll_career": float(g.l_car.sum() / n),
            "ll_alt": float(g.l_alt.sum() / n), "ll_full": float(g.l_full.sum() / n), "gain": gain, "gain_ci": ci,
            "career_gain": car, "career_ci": car_ci, "ratio_informative": bool(car_ci[0] > 0), "ratio": gain / car if car > 0 else np.nan,
            "legs": {"ci_above_0": bool(ci[0] > 0), "career_above_0": bool(car > 0), "ratio_ge_floor": bool(gain >= RATIO_FLOOR * car)},
            "pass": bool(ci[0] > 0 and car > 0 and gain >= RATIO_FLOOR * car),
            "half_rule": bool(ci[0] > 0 and car > 0 and gain >= RATIO_HALF * car), "boot_sd": float(np.std(bs))}


# ---------------------------------------------------------------- test (c): strikeouts minus walks
def kbb_rows(pas, G, frozen=FROZEN):
    """One row per (game, half): K-BB per PA in innings 4-9 and the shrunk cross-half early read (from the other half)."""
    p = pas[(pas.inning >= 4) & (pas.inning <= 9)].copy()
    p["K"] = p.event.isin(K_EV).astype(int)
    p["BB"] = p.event.isin(BB_EV).astype(int)
    a = p.groupby(["game_pk", "half"]).agg(K=("K", "sum"), BB=("BB", "sum"), PA=("K", "size")).reset_index()
    Gi = G.set_index("game_pk")
    tau = frozen["tau_game2_cross"]
    rows = []
    for h, o in (("T", "B"), ("B", "T")):
        e = ((Gi[f"th_{o}E"] - Gi.prior) * tau / (tau + 1 / Gi[f"I_{o}E"])).fillna(0.0)
        rows.append(pd.DataFrame({"game_pk": Gi.index, "half": h, "early": e.to_numpy(), "prior": Gi.prior.to_numpy(),
                                  "ps": (Gi.park.astype(str) + Gi.season.astype(str)).to_numpy()}))
    a = a.merge(pd.concat(rows), on=["game_pk", "half"])
    a["kbb"] = (a.K - a.BB) / a.PA
    return a[a.PA > 0].reset_index(drop=True)


def kbb_coef(a):
    """PA-weighted slope of late K-BB rate on the early read, with the prior, all demeaned within park-season."""
    w = a.PA.to_numpy(float)
    X = {}
    for c in ("kbb", "early", "prior"):
        v = a[c].to_numpy(float)
        m = pd.Series(v * w).groupby(a.ps.to_numpy()).transform("sum") / pd.Series(w).groupby(a.ps.to_numpy()).transform("sum")
        X[c] = v - m.to_numpy()
    Z = np.column_stack([X["early"], X["prior"]])
    b = np.linalg.solve(Z.T @ (Z * w[:, None]), Z.T @ (w * X["kbb"]))
    return float(b[0])


def test_c(pas, G, n_boot=1000):
    a = kbb_rows(pas, G)
    b = kbb_coef(a)
    ci, _ = boot_games(a, kbb_coef, n_boot)
    sd = float(a.early.std())
    return {"rows": len(a), "PA": int(a.PA.sum()), "coef": b, "coef_ci": ci, "sd_early": sd, "pts_per_sd": 100 * b * sd,
            "pts_ci": 100 * ci * sd, "pass": bool(ci[0] > 0)}


# ---------------------------------------------------------------- placebos and negative controls
def placebo_neighbor(G, mode, n_boot=1000):
    """Cross-half covariance between this game's early deviations and the late deviations of a NEIGHBOUR game, which has a
    different plate umpire (or, for 'ump', the same umpire on a later date):
    'series'     the next game of the same series (same two teams, same venue): the series environment;
    'park_other' the first later game at the same venue within 4 days in a DIFFERENT series: venue and tracking only;
    'ump'        the umpire's next game: his form beyond his season level."""
    d = cov_pairs(G, "th", ref="loo").merge(G[["game_pk", "date", "park", "ump", "series"]], on="game_pk")
    key = {"series": "series", "park_other": "park", "ump": "ump"}[mode]
    d = d.sort_values([key, "date", "game_pk"]).reset_index(drop=True)
    nxt = np.full(len(d), -1)
    for _, idx in d.groupby(key).groups.items():
        idx = np.asarray(idx)
        for a, i in enumerate(idx):
            for j in idx[a + 1:]:
                gap = (d.date[j] - d.date[i]).days
                if mode == "park_other" and gap > 4:
                    break
                if gap < 1 or d.ump[j] == d.ump[i] and mode != "ump":
                    continue
                if mode == "park_other" and d.series[j] == d.series[i]:
                    continue
                nxt[i] = j
                break
    ok = nxt >= 0
    n = nxt[ok]
    pp = pd.DataFrame({"game_pk": d.game_pk[ok].to_numpy(), "eT": d.eT[ok].to_numpy(), "lB": d.lB.to_numpy()[n],
                       "eB": d.eB[ok].to_numpy(), "lT": d.lT.to_numpy()[n]})
    c = cross_cov(pp)
    ci, _ = boot_games(pp, cross_cov, n_boot)
    return {"pairs": len(pp), "cross": c, "ci": ci}


def placebo_same_night(G, n_boot=1000):
    """P3 (adversary fix 6, its attack.py night_placebo): this game's early deviations against the mean late deviations of the
    OTHER games that date (other venues, other umpires), on dates with at least 3 games. Expected to include 0."""
    d = cov_pairs(G, "th", "loo").merge(G[["game_pk", "date"]], on="game_pk")
    for c in ("eT", "eB", "lT", "lB"):
        sm = d.groupby("date")[c].transform("sum")
        n = d.groupby("date")[c].transform("count")
        d[c + "_oth"] = (sm - d[c]) / (n - 1)
    dd = d[d.groupby("date").game_pk.transform("count") >= 3]
    pp = pd.DataFrame({"game_pk": dd.game_pk, "eT": dd.eT, "lB": dd.lB_oth, "eB": dd.eB, "lT": dd.lT_oth})
    c = cross_cov(pp)
    ci, _ = boot_games(pp, cross_cov, n_boot)
    return {"games": len(pp), "cross": c, "ci": ci}


def dh_pairs(G):
    """Doubleheader partners at one venue on one date with different plate umpires (adversary's attack.py dh_pairs): game 1's
    early deviations against game 2's late deviations, both ways. Also returns the partners' own within-game pairs."""
    d = cov_pairs(G, "th", "loo").merge(G[["game_pk", "date", "park", "ump"]], on="game_pk")
    rows, own = [], []
    for _, g in d.groupby(["park", "date"]):
        if len(g) == 2 and g.ump.nunique() == 2:
            a, b = g.iloc[0], g.iloc[1]
            for x, y in ((a, b), (b, a)):
                rows.append({"game_pk": int(x.game_pk), "eT": x.eT, "lB": y.lB, "eB": x.eB, "lT": y.lT})
                own.append({"game_pk": int(x.game_pk), "eT": x.eT, "lB": x.lB, "eB": x.eB, "lT": x.lT})
    return pd.DataFrame(rows, columns=["game_pk", "eT", "lB", "eB", "lT"]), pd.DataFrame(own, columns=["game_pk", "eT", "lB", "eB", "lT"])


def placebo_doubleheader(Gs, n_boot=1000):
    """P4 (adversary fix 6): doubleheader partner, other plate umpire, pooled over the given season game tables. Description
    only (about 30 doubleheaders a season, SE about 0.065). Expected below the primary measured on the same games."""
    pp, own = zip(*[dh_pairs(G) for G in Gs])
    pp, own = pd.concat(pp, ignore_index=True), pd.concat(own, ignore_index=True)
    if len(pp) < 4:
        return {"pairs": len(pp), "cross": np.nan, "ci": [np.nan, np.nan], "primary_same_games": np.nan}
    ci, _ = boot_games(pp, cross_cov, n_boot)
    return {"pairs": len(pp), "cross": cross_cov(pp), "ci": ci, "primary_same_games": cross_cov(own)}


def negative_velocity(vel, G, n_boot=1000):
    """Negative control: the cross-half early zone read against late pitch speed relative to each pitcher's own season mean
    (leave-this-game-out). The umpire cannot move pitch speed; park radar calibration and the night can."""
    v = vel[(vel.inning >= 4) & (vel.inning <= 9)].merge(G[["game_pk", "season"]], on="game_pk")
    ps = vel.merge(G[["game_pk", "season"]], on="game_pk").groupby(["pitcher", "season"]).speed.agg(["sum", "count"])
    gs = vel.groupby(["pitcher", "game_pk"]).speed.agg(["sum", "count"]).reset_index().merge(G[["game_pk", "season"]], on="game_pk")
    gs = gs.merge(ps.rename(columns={"sum": "S", "count": "N"}).reset_index(), on=["pitcher", "season"])
    gs["norm"] = (gs.S - gs["sum"]) / (gs.N - gs["count"]).replace(0, np.nan)
    v = v.merge(gs[["pitcher", "game_pk", "norm"]], on=["pitcher", "game_pk"])
    v["dv"] = v.speed - v.norm
    lv = v.dropna(subset=["dv"]).groupby(["game_pk", "half"]).dv.mean().unstack()
    d = cov_pairs(G, "th", ref="loo").set_index("game_pk").join(lv, how="inner").dropna()
    d = d.reset_index()
    fn = lambda z: (_cov(z.eT.to_numpy(), z.B.to_numpy()) + _cov(z.eB.to_numpy(), z["T"].to_numpy())) / 2
    c = fn(d)
    ci, _ = boot_games(d, fn, n_boot)
    sd = float(np.sqrt((d.eT.var() + d.eB.var()) / 2 * (d.B.var() + d["T"].var()) / 2))
    return {"games": len(d), "cov": c, "ci": ci, "corr": c / sd}


# ---------------------------------------------------------------- one season, everything
def build(season, history=(), plane="mid", umps=None, late=(4, 9)):
    """Take table with league p for `season`, and the game table with priors computed over history seasons + this season."""
    hist = []
    for s in history:
        tk_h, _, _, _ = load_season(s, plane=plane)
        hist.append(game_cells(league_p(tk_h), late))
        del tk_h
    tk, pas, vel, diag = load_season(season, plane=plane, umps=umps)
    tk = league_p(tk)
    G = game_cells(tk, late)
    allG = add_priors(pd.concat(hist + [G], ignore_index=True).sort_values(["date", "game_pk"]).reset_index(drop=True))
    G = allG[allG.season == season].reset_index(drop=True)
    return tk, pas, vel, G, allG, diag
