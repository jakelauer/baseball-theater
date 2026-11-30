"""Shared loaders for the adversarial check (independent of follow-value's and play-validate-run's code).

Advancement leftover y on a plate appearance with runners on and no error charged:
  y = dre - E[dre | refined event ev, base-out state s_pre], the expectation table pooled over the FIT
  seasons 1998-2014 only (follow-value pooled all seasons; this removes that small leak), then centred by
  season x event (a descriptive season baseline, as linear weights are built each season).
Runner share of a play with k runners: y / k each (both target agents do the same)."""
import pathlib
import numpy as np
import pandas as pd

WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
COLS = ["season", "gid", "date", "inning", "top_bot", "batteam", "batter", "pitcher", "br1_pre", "br2_pre", "br3_pre", "pa", "bip", "ev", "ev0", "bbt",
	"s_pre", "dre", "roe"] + [f"e{i}" for i in range(1, 10)]


def load_runners_on(years):
	parts = []
	for y in years:
		d = pd.read_parquet(WAR / "events" / f"{y}.parquet", columns=COLS)
		d["row"] = np.arange(len(d))
		g = sorted(d.gid.unique())
		d["gpar"] = d.gid.map({k: i % 2 for i, k in enumerate(g)}).astype(np.int8)
		d = d[d.pa == 1]
		err = d[[f"e{i}" for i in range(1, 10)]].sum(axis=1) > 0
		d["n_on"] = d[["br1_pre", "br2_pre", "br3_pre"]].notna().sum(axis=1)
		parts.append(d[(d.n_on > 0) & ~err & (d.roe == 0)].drop(columns=[f"e{i}" for i in range(1, 10)] + ["roe", "pa"]))
	return pd.concat(parts, ignore_index=True)


def add_leftover(d):
	fit = d[(d.season <= 2014) & (d.season != 2020)]
	tab = fit.groupby(["ev", "s_pre"]).dre.mean().rename("e_fit")
	d = d.join(tab, on=["ev", "s_pre"])
	alt = d.groupby(["ev", "s_pre"]).dre.transform("mean")  # only for cells unseen in the fit years
	d["e_fit"] = d.e_fit.fillna(alt)
	d["y"] = d.dre - d.e_fit
	d["y"] -= d.groupby(["season", "ev"]).y.transform("mean")
	return d


def register():
	reg = pd.concat([pd.read_csv(f, usecols=["key_retro", "key_mlbam"], low_memory=False) for f in sorted((WAR / "register").glob("people-*.csv"))])
	reg = reg.dropna().drop_duplicates("key_mlbam")
	reg["key_mlbam"] = reg.key_mlbam.astype(float).astype(np.int64)
	return reg.set_index("key_mlbam").key_retro


def sprint(reg):
	parts = []
	for f in sorted((WAR / "savant").glob("sprint_*.csv")):
		x = pd.read_csv(f, encoding="utf-8-sig")[["player_id", "sprint_speed"]]
		x["season"] = int(f.stem.split("_")[1])
		parts.append(x)
	s = pd.concat(parts)
	s["player"] = s.player_id.map(reg)
	s["speed"] = pd.to_numeric(s.sprint_speed, errors="coerce")
	s = s.dropna(subset=["player", "speed"]).drop_duplicates(["season", "player"])
	s["speed"] -= s.groupby("season").speed.transform("mean")
	return s.set_index(["season", "player"]).speed


def backfit(df, y, blocks, lam=5.0, iters=400):
	"""Play-level additive model y = sum of one effect per block column, by backfitting with a ridge of
	lam plays per effect. Returns dict block -> Series of effects, and play counts."""
	r = df[y].to_numpy(float).copy()
	codes = {b: pd.factorize(df[b]) for b in blocks}
	eff = {b: np.zeros(len(codes[b][1])) for b in blocks}
	cnt = {b: np.bincount(codes[b][0], minlength=len(codes[b][1])).astype(float) for b in blocks}
	for it in range(iters):
		delta = 0.0
		for b in blocks:
			c = codes[b][0]
			r += eff[b][c]
			new = np.bincount(c, weights=r, minlength=len(eff[b])) / (cnt[b] + lam)
			delta = max(delta, float(np.abs(new - eff[b]).max()))
			eff[b] = new
			r -= new[c]
		if delta < 1e-7:
			break
	return {b: pd.Series(eff[b], index=codes[b][1]) for b in blocks}, {b: pd.Series(cnt[b], index=codes[b][1]) for b in blocks}, it
