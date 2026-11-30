"""Step 5: three follow-up tests.
 (a) Does a gain that came with a physical change last longer? Three seasons: gain 2023->2024, share kept in 2025.
 (b) Is the change the player's, or his club's? Destination-club effect on movers and club effect on stayers, 1998-2025,
     after removing regression to the mean; reliability across random halves of players.
 (c) Do new pitches cluster by club (2024, 2025)?
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/breakouts/s5_extra.py
"""
import json
import numpy as np, pandas as pd
from lib import RES, SCR

RNG = np.random.default_rng(7)
out = {}

# ---------- (a) retention
for kind, backs in (("bat", {"contact quality up (xwOBA on contact +.015)": lambda d: d.d_xwcon >= 0.015, "strikeouts down 2+ pts": lambda d: d.d_kpct <= -2, "hard-hit up 3+ pts": lambda d: d.d_hh >= 3, "walks up 1.5+ pts": lambda d: d.d_bbpct >= 1.5}),
		("pit", {"fastball up 0.5+ mph": lambda d: d.d_fbv >= 0.5, "new pitch": lambda d: d.new_pitch >= 1, "strikeouts up 2+ pts": lambda d: d.d_kpct >= 2, "called+swinging strikes up 1+ pt": lambda d: d.d_csw >= 1, "mix shift 15+ pts": lambda d: d.mix_shift >= 15})):
	A = pd.read_parquet(SCR / f"chg_{kind}_2324.parquet")
	B = pd.read_parquet(SCR / f"chg_{kind}_2425.parquet")[["mlbam", "rate1"]].rename(columns={"rate1": "rate25"})
	m = A.merge(B, on="mlbam")
	g = m[m.d_rate >= 8].copy()  # gainers: 8+ runs per 600 PA / 180 IP
	g["kept"] = g.rate25 - g.rate0
	res = {"n_gainers": len(g), "mean_gain": float(g.d_rate.mean()), "mean_kept": float(g.kept.mean()), "share_kept": float(g.kept.sum() / g.d_rate.sum())}
	for lab, f in backs.items():
		w = f(g).to_numpy()
		def ratio(ix: np.ndarray) -> float:
			x = g.iloc[ix]
			ww = w[ix]
			return x.kept[ww].sum() / x.d_rate[ww].sum() - x.kept[~ww].sum() / x.d_rate[~ww].sum()
		bs = [ratio(RNG.integers(0, len(g), len(g))) for _ in range(2000)]
		res[lab] = {"n_with": int(w.sum()), "kept_with": float(g.kept[w].sum() / g.d_rate[w].sum()), "kept_without": float(g.kept[~w].sum() / g.d_rate[~w].sum()), "diff": float(ratio(np.arange(len(g)))), "lo": float(np.nanpercentile(bs, 2.5)), "hi": float(np.nanpercentile(bs, 97.5))}
	out["retention_" + kind] = res

# ---------- (b) club effect
Y = pd.read_parquet(SCR / "yoy.parquet")
for kind, lo0, lo1 in (("bat", 300, 300), ("pit", 180, 180)):
	y = Y[(Y.kind == kind) & (Y.n0 >= lo0) & (Y.n1 >= lo1) & ~Y.teams0.str.contains("/") & ~Y.teams1.str.contains("/")].copy()
	b = np.polyfit(y.rate0, y.d, 1)
	y["res"] = y.d - np.polyval(b, y.rate0)  # change beyond regression to the mean
	y["moved"] = y.teams0 != y.teams1
	r = {"n": len(y), "n_movers": int(y.moved.sum()), "rtm_slope": float(b[0]), "sd_res": float(y.res.std()), "movers_mean_res": float(y.res[y.moved].mean()), "stayers_mean_res": float(y.res[~y.moved].mean())}
	bs = [y.res[y.moved].sample(frac=1, replace=True, random_state=int(s)).mean() for s in RNG.integers(0, 1 << 30, 1000)]
	r["movers_lo"], r["movers_hi"] = float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
	for lab, sub, key in (("dest_club_movers", y[y.moved], "teams1"), ("club_stayers", y[~y.moved], "teams1")):
		for era_lab, s in (("1999-2025", sub), ("2015-2025", sub[sub.to >= 2015])):
			# reliability: random halves of player-pairs within club-era (5-season blocks), 200 splits
			s = s.assign(block=(s.to // 5).astype(str) + s[key])
			rs = []
			for _ in range(200):
				h = RNG.integers(0, 2, len(s)).astype(bool)
				a, c = s[h].groupby("block").res.mean(), s[~h].groupby("block").res.mean()
				j = pd.concat([a, c], axis=1).dropna()
				rs.append(np.corrcoef(j.iloc[:, 0], j.iloc[:, 1])[0, 1])
			gm = s.groupby("block").res.agg(["mean", "size"])
			# variance of true club effects = observed variance of club means minus what sampling alone gives
			true_var = gm["mean"].var() - (s.res.var() / gm["size"]).mean()
			r[f"{lab}_{era_lab}"] = {"blocks": len(gm), "split_half_r": float(np.mean(rs)), "sd_club_means": float(gm["mean"].std()), "sd_true_est": float(np.sqrt(max(true_var, 0.0))), "n": len(s)}
	# club-season effect on stayers: does it repeat the next season?
	ts = y[~y.moved].groupby(["teams1", "to"]).res.agg(["mean", "size"]).reset_index()
	ts = ts[ts["size"] >= 4]
	nx = ts.assign(to=ts.to - 1)[["teams1", "to", "mean"]].rename(columns={"mean": "next"})
	j = ts.merge(nx, on=["teams1", "to"])
	r["club_stayers_next_season_r"] = float(np.corrcoef(j["mean"], j["next"])[0, 1])
	r["club_stayers_next_season_n"] = len(j)
	out["club_" + kind] = r

# ---------- (c) new pitches by club
pg = pd.read_parquet(SCR / "pg.parquet", columns=["season", "player", "team", "outs"])
nm = pd.read_parquet(SCR / "names.parquet")[["player", "mlbam"]].dropna()
for pair, yr in (("2324", 2024), ("2425", 2025)):
	c = pd.read_parquet(SCR / f"chg_pit_{pair}.parquet")
	t = pg[(pg.season == yr) & (pg.outs > 0)].groupby(["player", "team"]).outs.sum().reset_index().sort_values("outs").groupby("player").tail(1).merge(nm, on="player")
	c = c.merge(t[["mlbam", "team"]], on="mlbam")
	tab = c.groupby("team").new_pitch.agg(["sum", "size"])
	p = c.new_pitch.mean()
	chi = (((tab["sum"] - tab["size"] * p) ** 2) / (tab["size"] * p * (1 - p))).sum()
	sim = []
	for _ in range(5000):
		x = RNG.permutation(c.new_pitch.to_numpy())
		s = pd.Series(x).groupby(c.team.to_numpy()).sum()
		sim.append((((s - tab["size"] * p) ** 2) / (tab["size"] * p * (1 - p))).sum())
	out["new_pitch_by_club_" + str(yr)] = {"n": len(c), "share_new_pitch": float(p), "chi2": float(chi), "perm_p": float((np.array(sim) >= chi).mean()), "top_clubs": (tab["sum"] / tab["size"]).sort_values().tail(4).round(2).to_dict(), "types": c.new_type.value_counts().head(6).to_dict()}

(RES / "extra.json").write_text(json.dumps(out, indent=1, default=float))
print(json.dumps(out, indent=1, default=float))
