"""Step 2: league-average expectations, leftovers ("above average"), run values.

Run from the worktree root:  python3 poc/value-discovery/agents/owner-xbases/components.py
Reads scratch/long_*.parquet + plays_*.parquet; writes scratch/rr.parquet (one row per runner per play)
and results/run_values.csv.

Leftover = actual minus the league mean for the exact cell
(season, batting-event class, bases occupied, outs, which base the man is on).
Buckets, each in bases and in runs:
  clean = advancement on the batter's play with no error/WP/PB/balk on it
  bad   = bad-defence bases: the part of advancement on error plays beyond the clean norm, plus WP/PB/balk bases
  steal = stolen bases, caught stealing, pickoffs, indifference
Every bucket is "minus league average", so each sums to ~0 over the league.
"""
import gc
import numpy as np
import pandas as pd

D = "poc/value-discovery/agents/owner-xbases"
YEARS = list(range(1998, 2026))
FIT_MAX = 2014
K = 100.0  # shrink a season's cell mean toward the all-years mean with this many pseudo-rows


def shrunk_mean(df, val, cell, w=None):
	"""Season-specific cell mean, shrunk to the all-years cell mean. `w` restricts which rows define the mean."""
	x = df[val].astype(np.float64)
	if w is not None:
		x = x.where(w)
	t = pd.DataFrame({"x": x.fillna(0.0), "n": x.notna().astype(np.float64)})
	keys_s = [df[c] for c in ["season"] + cell]
	keys_a = [df[c] for c in cell]
	ss = t.groupby(keys_s, observed=True)[["x", "n"]].transform("sum")
	sa = t.groupby(keys_a, observed=True)[["x", "n"]].transform("sum")
	pooled = sa.x / sa.n.clip(lower=1)
	return ((ss.x + K * pooled) / (ss.n + K)).astype(np.float32)


def load():
	"""Load everything with player/team/game ids as integer codes (strings blow the 3 GB budget)."""
	ids, teams, gids = set(), set(), set()
	for y in YEARS:
		p = pd.read_parquet(f"{D}/scratch/plays_{y}.parquet", columns=["gid", "batteam", "batter", "pitcher", "f2"])
		ids |= set(p.batter.unique()) | set(p.pitcher.unique()) | set(p.f2.dropna().unique())
		teams |= set(p.batteam.unique())
		gids |= set(p.gid.unique())
		ids |= set(pd.read_parquet(f"{D}/scratch/long_{y}.parquet", columns=["pid"]).pid.unique())
	ids, teams, gids = sorted(ids), sorted(teams), sorted(gids)
	pd.Series(ids, name="retro").to_frame().to_parquet(f"{D}/scratch/ids.parquet")
	pd.Series(teams, name="team").to_frame().to_parquet(f"{D}/scratch/teams.parquet")
	pd.Series(gids, name="gid").to_frame().to_parquet(f"{D}/scratch/gids.parquet")
	ls, ps = [], []
	for y in YEARS:
		l = pd.read_parquet(f"{D}/scratch/long_{y}.parquet").drop(columns=["dest"])
		l["pid"] = pd.Categorical(l.pid, categories=ids).codes.astype(np.int32)
		ls.append(l)
		p = pd.read_parquet(f"{D}/scratch/plays_{y}.parquet", columns=["pid_play", "season", "gid", "half", "batteam", "pitteam", "batter", "pitcher", "pa", "ev", "bases", "outs_pre", "bad", "dre", "f2"])
		for c in ("batter", "pitcher", "f2"):
			p[c] = pd.Categorical(p[c], categories=ids).codes.astype(np.int32)
		for c in ("batteam", "pitteam"):
			p[c] = pd.Categorical(p[c], categories=teams).codes.astype(np.int16)
		p["gid"] = pd.Categorical(p.gid, categories=gids).codes.astype(np.int32)
		p["season"] = p.season.astype(np.int16)
		ps.append(p)
	evs = sorted(set().union(*[set(p.ev.unique()) for p in ps]))
	for p in ps:
		p["ev"] = pd.Categorical(p.ev, categories=evs)
	return pd.concat(ls, ignore_index=True), pd.concat(ps, ignore_index=True)


def main():
	long, plays = load()
	# value of the batting event itself: league mean run change for that event in that base-out state
	pam = plays.pa == 1
	plays["ev_val"] = np.float32(0)
	plays.loc[pam, "ev_val"] = shrunk_mean(plays[pam], "dre", ["ev", "bases", "outs_pre"]).values
	small = ["pid_play", "season", "half", "pa", "ev", "bases", "outs_pre", "bad"]
	df = long.merge(plays[small], on="pid_play", how="left")
	del long
	gc.collect()
	cell = ["ev", "bases", "outs_pre", "slot"]
	is_pa = df.pa == 1

	# --- advancement on the batter's play ---
	for u in ("b", "o"):
		a = f"adv_{u}"
		M = shrunk_mean(df, a, cell, is_pa)
		m0 = shrunk_mean(df, a, cell, is_pa & (df.bad == 0))
		raw = np.where(is_pa & (df.bad == 1), df[a] - m0, 0.0)
		df["_raw"] = raw
		eraw = shrunk_mean(df, "_raw", cell, is_pa)
		df[f"bad_{u}"] = np.where(is_pa, raw - eraw, 0.0).astype(np.float32)
		df[f"clean_{u}"] = np.where(is_pa, df[a] - M - df[f"bad_{u}"], 0.0).astype(np.float32)
		df[f"tot_{u}"] = np.where(is_pa, df[a] - M, 0.0).astype(np.float32)
	df.drop(columns="_raw", inplace=True)

	# --- between-pitch events: actual minus (league rate per plate appearance in that state) ---
	rcell = ["bases", "outs_pre", "slot"]
	run = df.slot > 0
	for c in ("steal_b", "steal_o", "gift_b", "gift_o"):
		t = pd.DataFrame({"x": df[c].astype(np.float64), "n": is_pa.astype(np.float64)})
		ss = t.groupby([df.season] + [df[k] for k in rcell], observed=True)[["x", "n"]].transform("sum")
		sa = t.groupby([df[k] for k in rcell], observed=True)[["x", "n"]].transform("sum")
		rate = (ss.x + K * sa.x / sa.n.clip(lower=1)) / (ss.n + K)
		df[c + "x"] = np.where(run, df[c] - np.where(is_pa, rate, 0.0), 0.0).astype(np.float32)
	df["bad_b"] += df.gift_bx
	df["bad_o"] += df.gift_ox
	df.rename(columns={"steal_bx": "stl_b", "steal_ox": "stl_o"}, inplace=True)

	# --- run value of a leftover base / leftover out, by slot and outs (fit on <= FIT_MAX only) ---
	play_y = plays.loc[pam, ["pid_play", "season", "dre", "ev_val"]].copy()
	play_y["y"] = play_y.dre - play_y.ev_val
	fit = df[is_pa & (df.season <= FIT_MAX)]
	col = (fit.slot.values.astype(int) * 3 + fit.outs_pre.values.astype(int))
	pidx, inv = np.unique(fit.pid_play.values, return_inverse=True)
	X = np.zeros((len(pidx), 24))
	np.add.at(X, (inv, col), fit.tot_b.values)
	np.add.at(X, (inv, 12 + col), fit.tot_o.values)
	y = play_y.set_index("pid_play").y.reindex(pidx).values.astype(np.float64)
	beta = np.linalg.solve(X.T @ X, X.T @ y)
	r2 = 1 - ((y - X @ beta) ** 2).sum() / ((y - y.mean()) ** 2).sum()
	rv = pd.DataFrame({"slot": np.repeat([0, 1, 2, 3], 3), "outs": np.tile([0, 1, 2], 4), "runs_per_extra_base": beta[:12], "runs_per_extra_out": beta[12:]})
	rv.to_csv(f"{D}/results/run_values.csv", index=False)
	print(rv.round(3).to_string(), "\nR2 of leftover runs explained by leftover bases/outs (fit seasons):", round(r2, 3), flush=True)
	cb = beta[:12][df.slot.values.astype(int) * 3 + df.outs_pre.values.astype(int)]
	co = beta[12:][df.slot.values.astype(int) * 3 + df.outs_pre.values.astype(int)]
	for k in ("clean", "bad", "stl"):
		df[f"{k}_r"] = (cb * df[f"{k}_b"] + co * df[f"{k}_o"]).astype(np.float32)

	# --- what the OTHER men on the play did, seen from each runner ---
	metrics = ["clean_b", "bad_b", "clean_r", "bad_r", "stl_r", "stl_b"]
	pidx, inv = np.unique(df.pid_play.values, return_inverse=True)
	slot = df.slot.values.astype(int)
	arr = {m: np.zeros((len(pidx), 4), dtype=np.float32) for m in metrics}
	for m in metrics:
		arr[m][inv, slot] = df[m].values
	print("mem ok", flush=True)
	runv = run.values
	ri = inv[runv]
	rs = slot[runv]
	rr = df[run].copy()
	del df
	gc.collect()
	rr = rr.merge(plays[["pid_play", "gid", "batteam", "pitteam", "batter", "pitcher", "f2", "ev_val"]], on="pid_play", how="left")
	for m in metrics:
		a = arr[m][ri]
		lead = np.where(rs[:, None] < np.arange(4)[None, :], a, 0).sum(1)
		trail = np.where((rs[:, None] > np.arange(4)[None, :]) & (np.arange(4)[None, :] > 0), a, 0).sum(1)
		rr[f"lead_{m}"] = lead.astype(np.float32)
		rr[f"trail_{m}"] = trail.astype(np.float32)
		if not m.startswith("stl"):
			rr[f"bat_{m}"] = a[:, 0]
	# slot category: which base, and is the base ahead open
	b = rr.bases.values
	rr["slotcat"] = np.where(rs == 1, np.where(b & 2, "1_blocked", "1_open"), np.where(rs == 2, np.where(b & 4, "2_blocked", "2_open"), "3")).astype(object)
	rr["opp"] = (rr.pa == 1).astype(np.int8)
	rr["team"] = rr.batteam
	keep = ["pid_play", "season", "gid", "half", "team", "pitteam", "pid", "batter", "pitcher", "f2", "slot", "slotcat", "bases", "outs_pre", "opp", "ev", "bad", "ev_val",
		"clean_b", "bad_b", "stl_b", "clean_r", "bad_r", "stl_r", "clean_o", "bad_o", "stl_o", "gain", "gift_b", "steal_b"] + [c for c in rr.columns if c.startswith(("lead_", "trail_", "bat_")) and c != "batteam"]
	rr = rr[keep]
	rr["slotcat"] = rr.slotcat.astype("category")
	rr["ev"] = rr.ev.astype(str).astype("category")
	rr.to_parquet(f"{D}/scratch/rr.parquet", index=False)
	print("runner rows", len(rr), "opps", int(rr.opp.sum()))
	print(rr.groupby("season")[["clean_r", "bad_r", "stl_r"]].sum().round(1).to_string())
	print(rr.groupby("slotcat", observed=True)[["clean_b", "bad_b", "stl_b", "clean_r", "bad_r", "stl_r"]].agg(["mean", "std"]).round(4).to_string())


if __name__ == "__main__":
	main()
