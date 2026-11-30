"""Step 3: the physical record per player, season and period, from Savant pitch-level data.
Periods: full = whole season; early = through 31 May; late = 1 June on.
2024 and 2025 are complete seasons. 2023 is read from the day files present when this runs and is
PARTIAL (the coverage is printed and written to scratch/phys_coverage.txt); bat tracking starts mid-July 2023.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/breakouts/s3_phys.py
Writes scratch/phys_bat.parquet, phys_pit.parquet, phys_types.parquet.
"""
import glob, pathlib
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
SAV = HERE.parents[1] / "data" / "savant_pitch"
COLS = ["game_date", "game_type", "pitch_type", "batter", "pitcher", "stand", "p_throws", "events", "description", "zone", "balls", "strikes",
	"release_speed", "pfx_x", "pfx_z", "release_spin_rate", "release_pos_x", "release_pos_z", "release_extension", "arm_angle",
	"launch_speed", "launch_angle", "hc_x", "hc_y", "bb_type", "estimated_woba_using_speedangle", "launch_speed_angle",
	"bat_speed", "swing_length", "attack_angle", "swing_path_tilt", "intercept_ball_minus_batter_pos_y_inches", "game_pk", "at_bat_number"]
SWING = {"foul", "hit_into_play", "swinging_strike", "swinging_strike_blocked", "foul_tip"}
WHIFF = {"swinging_strike", "swinging_strike_blocked", "foul_tip"}
NONPA = {"truncated_pa", "caught_stealing_2b", "caught_stealing_3b", "caught_stealing_home", "pickoff_1b", "pickoff_2b", "pickoff_3b", "pickoff_caught_stealing_2b",
	"pickoff_caught_stealing_3b", "pickoff_caught_stealing_home", "stolen_base_2b", "stolen_base_3b", "wild_pitch", "passed_ball", "other_advance", "game_advisory", "ejection"}


def load(y: int) -> tuple[pd.DataFrame, str]:
	f = SAV / f"{y}.parquet"
	if f.exists():
		d, cov = pd.read_parquet(f, columns=COLS), "complete"
	else:
		fs = sorted(glob.glob(str(SAV / "raw" / f"{y}-*.parquet")))
		d = pd.concat([pd.read_parquet(x, columns=COLS) for x in fs], ignore_index=True)
		cov = f"PARTIAL {len(fs)} day files"
	d = d[d.game_type == "R"].copy()
	d["date"] = pd.to_datetime(d.game_date)
	for c in COLS:  # day files can hold an all-empty numeric column as objects
		if c not in ("game_date", "game_type", "pitch_type", "stand", "p_throws", "events", "description", "bb_type"):
			d[c] = pd.to_numeric(d[c], errors="coerce").astype("float64")
	return d, f"{cov}, {d.date.min().date()} to {d.date.max().date()}, {len(d)} pitches"


def flags(d: pd.DataFrame) -> pd.DataFrame:
	d["swing"] = d.description.isin(SWING)
	d["whiff"] = d.description.isin(WHIFF)
	d["inz"] = d.zone.between(1, 9)
	d["outz"] = d.zone >= 11
	d["o_sw"] = d.outz & d.swing
	d["z_sw"] = d.inz & d.swing
	d["z_con"] = d.z_sw & ~d.whiff
	d["cs"] = d.description == "called_strike"
	d["first"] = (d.balls == 0) & (d.strikes == 0)
	d["first_k"] = d["first"] & (d.swing | d.cs)
	d["pa"] = d.events.notna() & ~d.events.isin(NONPA)
	d["k"] = d.events.isin(["strikeout", "strikeout_double_play"])
	d["bb"] = d.events.isin(["walk", "intent_walk"])
	d["hr"] = d.events == "home_run"
	d["bip"] = (d.description == "hit_into_play") & d.launch_speed.notna()
	d["gb"] = d.bip & (d.bb_type == "ground_ball")
	d["hh"] = d.bip & (d.launch_speed >= 95)
	d["ss"] = d.bip & d.launch_angle.between(8, 32)
	d["brl"] = d.bip & (d.launch_speed_angle == 6)
	ang = np.degrees(np.arctan2(d.hc_x - 125.42, 198.27 - d.hc_y))
	pull = ((d.stand == "R") & (ang < -15)) | ((d.stand == "L") & (ang > 15))
	d["pull_air"] = d.bip & pull & d.bb_type.isin(["fly_ball", "line_drive"])
	d["la"] = d.launch_angle.where(d.bip)
	d["ev"] = d.launch_speed.where(d.bip)
	d["xw"] = d.estimated_woba_using_speedangle.where(d.bip)
	d["fbv"] = d.release_speed.where(d.pitch_type.isin(["FF", "SI"]))
	d["is_fb"] = d.pitch_type.isin(["FF", "SI", "FC"])
	return d


SUMS = ["swing", "whiff", "inz", "outz", "o_sw", "z_sw", "z_con", "cs", "first", "first_k", "pa", "k", "bb", "hr", "bip", "gb", "hh", "ss", "brl", "pull_air", "is_fb"]


def agg(d: pd.DataFrame, key: str) -> pd.DataFrame:
	g = d.groupby(key)
	t = g[SUMS].sum().astype(float)
	t["n"] = g.size()
	means = {"la": "la", "ev": "ev", "xwcon": "xw", "fbv": "fbv", "rel_x": "release_pos_x", "rel_z": "release_pos_z", "ext": "release_extension", "arm": "arm_angle"}
	for k, c in means.items():
		t[k] = g[c].mean()
	t["ev90"] = g.ev.quantile(0.9)
	t["la_sd"] = g.la.std()
	if key == "batter":
		s = d[d.bat_speed.notna() & d.swing]
		s = s[s.bat_speed >= s.groupby("batter").bat_speed.transform(lambda v: v.quantile(0.1))]  # competitive swings: his fastest 90%
		gs = s.groupby("batter")
		t["n_track"] = gs.size()
		for k, c in {"bat_speed": "bat_speed", "swing_len": "swing_length", "attack": "attack_angle", "tilt": "swing_path_tilt", "depth": "intercept_ball_minus_batter_pos_y_inches"}.items():
			t[k] = gs[c].mean()
	return t.reset_index().rename(columns={key: "mlbam"})


if __name__ == "__main__":
	B, P, T, cov = [], [], [], []
	for y in (2023, 2024, 2025):
		d, c = load(y)
		cov.append(f"{y}: {c}")
		print(cov[-1], flush=True)
		d = flags(d)
		cut = pd.Timestamp(year=y, month=6, day=1)
		for per, x in (("full", d), ("early", d[d.date < cut]), ("late", d[d.date >= cut])):
			B.append(agg(x, "batter").assign(season=y, period=per))
			P.append(agg(x, "pitcher").assign(season=y, period=per))
			g = x[x.pitch_type.notna()].groupby(["pitcher", "pitch_type"])
			t = g.agg(n=("release_speed", "size"), velo=("release_speed", "mean"), px=("pfx_x", "mean"), pz=("pfx_z", "mean"), spin=("release_spin_rate", "mean"), whiff=("whiff", "sum"), swing=("swing", "sum")).reset_index()
			T.append(t.rename(columns={"pitcher": "mlbam"}).assign(season=y, period=per))
		del d
	pd.concat(B).to_parquet(SCR / "phys_bat.parquet", index=False)
	pd.concat(P).to_parquet(SCR / "phys_pit.parquet", index=False)
	pd.concat(T).to_parquet(SCR / "phys_types.parquet", index=False)
	(SCR / "phys_coverage.txt").write_text("\n".join(cov) + "\n")
