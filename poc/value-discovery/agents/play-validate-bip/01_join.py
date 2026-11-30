"""Step 1: join Savant batted balls to the prior study's Retrosheet plays, one row per batted ball.

Game key: date + the first pitcher of the top of the 1st (unique per game, handles doubleheaders,
needs no team-code crosswalk). Play key inside a game: inning, half, batter, and the k-th plate
appearance of that batter in that half-inning. Player ids are crossed with the Chadwick register.

Per batted ball we keep the physical record (exit velocity, launch angle, spray angle, Savant
xwOBA, first fielder) and the prior study's values re-derived exactly as credit.py does:
`lw` (season linear weight of the event), `lw_bbt` (season average for the batted-ball type).

Run from the worktree root:  python3 poc/value-discovery/agents/play-validate-bip/01_join.py
Writes scratch/bip_<season>.parquet and prints the match rate.
"""
from __future__ import annotations

import glob
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SAV = ROOT / "poc/value-discovery/data/savant_pitch"
SCR = HERE / "scratch"

SAV_COLS = ["game_date", "game_type", "game_pk", "at_bat_number", "pitch_number", "inning", "inning_topbot", "batter", "pitcher", "events", "type", "stand", "p_throws",
	"bb_type", "launch_speed", "launch_angle", "estimated_woba_using_speedangle", "estimated_ba_using_speedangle", "hc_x", "hc_y", "hit_location", "hit_distance_sc",
	"if_fielding_alignment", "of_fielding_alignment", "woba_value"] + [f"fielder_{i}" for i in range(2, 10)]


def register() -> pd.Series:
	"""MLBAM id -> Retrosheet id."""
	parts = [pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(WARDATA / "register/people-*.csv")))]
	r = pd.concat(parts).dropna()
	r["key_mlbam"] = r.key_mlbam.astype(int)
	return r.drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro


def main(season: int) -> None:
	reg = register()
	s = pd.read_parquet(SAV / f"{season}.parquet", columns=SAV_COLS)
	s = s[(s.game_type == "R") & s.events.notna() & (s.events != "") & (s.events != "truncated_pa")].copy()
	# one row per plate appearance: the last pitch
	s = s.sort_values(["game_pk", "at_bat_number", "pitch_number"]).drop_duplicates(["game_pk", "at_bat_number"], keep="last")
	s["date"] = s.game_date.str.replace("-", "").astype(int)
	s["top_bot"] = (s.inning_topbot == "Bot").astype(int)
	s["batter_r"] = s.batter.map(reg)
	s["pitcher_r"] = s.pitcher.map(reg)
	first = s[(s.inning == 1) & (s.top_bot == 0)].sort_values("at_bat_number").groupby("game_pk").pitcher_r.first().rename("sp_home")
	s = s.join(first, on="game_pk")
	s["k"] = s.groupby(["game_pk", "inning", "top_bot", "batter"]).cumcount()

	e = pd.read_parquet(WARDATA / f"events/{season}.parquet")
	e["row"] = np.arange(len(e))
	lw = e[e.pa == 1].groupby("ev0").dre.mean().rename("lw")  # credit.py: season linear weight
	e = e.join(lw, on="ev0")
	bip = e[(e.pa == 1) & (e.bip == 1)]
	e = e.join(bip.groupby("bbt").lw.mean().rename("lw_bbt"), on="bbt")
	firstp = e[(e.inning == 1) & (e.top_bot == 0)].groupby("gid").pitcher.first().rename("sp_home")
	e = e.join(firstp, on="gid")
	pa = e[e.pa == 1].copy()
	pa["k"] = pa.groupby(["gid", "inning", "top_bot", "batter"]).cumcount()

	key = ["date", "sp_home", "inning", "top_bot", "batter_r", "k"]
	m = pa.rename(columns={"batter": "batter_r"}).merge(s, on=key, how="left", suffixes=("", "_sv"), indicator=True)
	hit = m._merge == "both"
	print(f"{season}: Retrosheet PAs {len(pa)}, Savant PAs {len(s)}, matched {hit.sum()} ({hit.mean():.4%})")
	b = m[(m.bip == 1) | (m.ev0 == "HR")]
	bh = b._merge == "both"
	print(f"  batted balls (in play + HR): {len(b)}, matched {bh.sum()} ({bh.mean():.4%})")
	b = b[bh].copy()
	full = b.launch_speed.notna() & b.launch_angle.notna() & b.hc_x.notna() & b.hc_y.notna()
	print(f"  with exit velocity, launch angle and hit coordinates: {full.sum()} ({full.mean():.4%} of matched)")
	# sanity: does the Retrosheet event agree with Savant's?
	sv_hit = b.events.isin(["single", "double", "triple", "home_run"])
	rs_hit = b.ev0.isin(["1B", "2B", "3B", "HR"])
	print(f"  hit/no-hit agreement between the two sources: {(sv_hit == rs_hit).mean():.4%}")
	out_rows = b[(b.firstf > 0) & b.hit_location.notna() & ~rs_hit & (b.ev0 != "ROE")]
	print(f"  first fielder agreement on non-hits (Retrosheet firstf vs Savant hit_location): {(out_rows.firstf == out_rows.hit_location).mean():.4%} of {len(out_rows)}")
	# spray angle: 0 = straight to centre, negative = third-base side (degrees) [Savant hc_x/hc_y convention: home plate near (125.42, 198.27)]
	b["spray"] = np.degrees(np.arctan2(b.hc_x - 125.42, 198.27 - b.hc_y))
	keep = ["season", "gid", "date", "row", "inning", "top_bot", "batteam", "pitteam", "batter_r", "pitcher", "bat_f", "bathand", "pithand", "bip", "ev0", "ev", "bbt", "firstf", "s_pre", "dre", "lw", "lw_bbt",
		"single", "double", "triple", "hr", "roe", "outs_pre", "br1_pre", "br2_pre", "br3_pre"] + [f"e{i}" for i in range(1, 10)] + [f"f{i}" for i in range(2, 10)] + [
		"game_pk", "at_bat_number", "events", "stand", "bb_type", "launch_speed", "launch_angle", "estimated_woba_using_speedangle", "estimated_ba_using_speedangle",
		"hc_x", "hc_y", "spray", "hit_location", "hit_distance_sc", "if_fielding_alignment", "of_fielding_alignment", "woba_value"]
	b = b[keep].rename(columns={"batter_r": "batter"})
	for c in ("br1_pre", "br2_pre", "br3_pre"):
		b[c] = b[c].notna().astype(int)
	SCR.mkdir(exist_ok=True)
	b.to_parquet(SCR / f"bip_{season}.parquet", index=False)
	print("  wrote", len(b), "rows")


if __name__ == "__main__":
	for y in (sys.argv[1:] or ["2025"]):
		main(int(y))
