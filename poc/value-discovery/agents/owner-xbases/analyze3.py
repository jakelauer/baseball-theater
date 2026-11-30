"""Step 5: the "PCA effect", tested directly.

Run from the worktree root:  python3 poc/value-discovery/agents/owner-xbases/analyze3.py
A. Runner on first, second empty, measured at the START of the plate appearance (so a steal mid-PA cannot select which PAs we see):
   what the batter does, and how often the defence gives something away (WP/PB, balk, errors), vs the runner's speed,
   with batter-season and pitcher-season fixed effects.
B. Batter running to first on an infield ground ball: reached on error, throwing error, infield hit, vs the batter's speed,
   with the fielder (fielder-season-position) held fixed.
Speed: Statcast sprint speed 2016-2025 without 2020 (pre-declared: estimate 2016-2021, confirm 2022-2025);
       for 1998-2014 a proxy q = the man's own clean extra-base rate in his other seasons (SD units).
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "poc/value-discovery/agents/owner-xbases")
from lib import D, sprint, names, demean2, cluster_slope, boot_ci  # noqa: E402

pd.set_option("display.width", 250)
YEARS = [y for y in range(1998, 2026) if y != 2020]


def speed_tables():
	ids = pd.read_parquet(f"{D}/scratch/ids.parquet").retro
	code = pd.Series(np.arange(len(ids)), index=ids.values)
	sp = sprint()
	sp_s = pd.Series(sp.sprint_speed.values, index=sp.pid.values.astype(np.int64) * 10000 + sp.season.values)
	ag = pd.read_parquet(f"{D}/scratch/agg.parquet", columns=["pid", "season", "own_clean_b", "opp"])
	ps = ag[ag.season <= 2014].groupby(["pid", "season"])[["own_clean_b", "opp"]].sum().reset_index()
	tot = ps.groupby("pid")[["own_clean_b", "opp"]].transform("sum")
	ps["q"] = (tot.own_clean_b - ps.own_clean_b) / (tot.opp - ps.opp + 200.0)
	ps.loc[(tot.opp - ps.opp) < 100, "q"] = np.nan
	ps["q"] = ps.q / ps.q.std()
	q_s = pd.Series(ps.q.values, index=ps.pid.values.astype(np.int64) * 10000 + ps.season.values)
	return code, sp_s, q_s


def load_year(y):
	c = ["pid_play", "season", "gid", "half", "inning", "batteam", "batter", "pitcher", "bathand", "pa", "ev", "wp", "pb", "bk", "nerr", "therr", "roe", "stealrow", "dre",
		"br1_pre", "br2_pre", "br3_pre", "firstf", "hittype", "f3", "f4", "f5", "f6", "e1", "e2"]
	return pd.read_parquet(f"{D}/scratch/plays_{y}.parquet", columns=c)


def build():
	code, sp_s, q_s = speed_tables()
	A, B = [], []
	for y in YEARS:
		d = load_year(y)
		# plate-appearance groups: a new PA starts after a PA-ending row or when the half-inning changes
		newhalf = (d.gid != d.gid.shift()) | (d.inning != d.inning.shift()) | (d.batteam != d.batteam.shift())
		start = newhalf | (d.pa.shift(fill_value=1) == 1)
		d["pa_id"] = start.cumsum()
		nonpa = d.pa == 0
		d["wpb_n"] = d.wp + d.pb
		d["err_nonpa"] = np.where(nonpa, (d.nerr > 0), 0)
		d["catcher_err_nonpa"] = np.where(nonpa, (d.e2 > 0), 0)
		d["pitcher_err_nonpa"] = np.where(nonpa, (d.e1 > 0), 0)
		d["stl_att"] = np.where(nonpa, d.stealrow, 0)
		g = d.groupby("pa_id")
		first = g.head(1).set_index("pa_id")[["br1_pre", "br2_pre", "br3_pre"]]
		cnt = g[["wpb_n", "bk", "err_nonpa", "catcher_err_nonpa", "pitcher_err_nonpa", "stl_att"]].sum()
		last = d[d.pa == 1].set_index("pa_id")
		a = last.join(first, rsuffix="_start").join(cnt, rsuffix="_cnt")
		a = a[a.br1_pre_start.notna() & a.br2_pre_start.isna() & (a.ev != "IW")]
		a = pd.DataFrame({"season": y, "runner": code.reindex(a.br1_pre_start.values).values, "batter": code.reindex(a.batter.values).values, "pitcher": code.reindex(a.pitcher.values).values,
			"ev": a.ev.values, "dre": a.dre.values, "err_play": (a.nerr.values > 0), "therr_play": a.therr.values, "wpb": a.wpb_n_cnt.values if "wpb_n_cnt" in a else a.wpb_n.values,
			"bk": a.bk_cnt.values if "bk_cnt" in a else a.bk.values, "err_nonpa": a.err_nonpa_cnt.values if "err_nonpa_cnt" in a else a.err_nonpa.values,
			"c_err": a.catcher_err_nonpa_cnt.values if "catcher_err_nonpa_cnt" in a else a.catcher_err_nonpa.values,
			"p_err": a.pitcher_err_nonpa_cnt.values if "pitcher_err_nonpa_cnt" in a else a.pitcher_err_nonpa.values,
			"stl_att": a.stl_att_cnt.values if "stl_att_cnt" in a else a.stl_att.values})
		A.append(a)
		b = d[(d.pa == 1) & (d.hittype == "G") & d.firstf.isin([1, 3, 4, 5, 6])]
		fid = np.where(b.firstf == 1, b.pitcher, np.where(b.firstf == 3, b.f3, np.where(b.firstf == 4, b.f4, np.where(b.firstf == 5, b.f5, b.f6))))
		B.append(pd.DataFrame({"season": y, "half": b.half.values, "batter": code.reindex(b.batter.values).values, "fielder": code.reindex(fid).values, "pos": b.firstf.values, "lhb": (b.bathand == "L").values,
			"roe": b.roe.values, "therr": (b.roe.values == 1) & (b.therr.values == 1), "hit": b.ev.str.startswith("1B").values, "dre": b.dre.values,
			"runners": b.br1_pre.notna().values | b.br2_pre.notna().values | b.br3_pre.notna().values}))
	A, B = pd.concat(A, ignore_index=True), pd.concat(B, ignore_index=True)
	for df, who in ((A, "runner"), (B, "batter")):
		k = df[who].values.astype(np.int64) * 10000 + df.season.values
		df["sp"] = sp_s.reindex(k).values
		df["q"] = q_s.reindex(k).values
	return A, B


def fe_table(df, ys, who, g1, g2, f):
	rows = []
	for lab, xcol, msk in (("q per SD, 1998-2014", "q", df.season <= 2014), ("sprint per ft/s, 2016-2021", "sp", df.season <= 2021), ("sprint per ft/s, 2022-2025", "sp", df.season >= 2022), ("sprint per ft/s, 2016-2025", "sp", df.season >= 2016)):
		a = df[msk & df[xcol].notna()]
		G1, G2 = pd.factorize(g1(a))[0], pd.factorize(g2(a))[0]
		x = demean2(a[xcol].values, G1, G2)
		cl = pd.factorize(a[who])[0]
		for nm, fn in ys.items():
			yv = np.asarray(fn(a), float)
			b, se = cluster_slope(x, demean2(yv, G1, G2), cl)
			rows.append(dict(speed=lab, outcome=nm, base_rate_per100=100 * yv.mean(), slope_per100=100 * b, lo=100 * (b - 1.96 * se), hi=100 * (b + 1.96 * se), n=len(a)))
	t = pd.DataFrame(rows)
	f.write(t.round(3).to_string(index=False) + "\n")
	return t


if __name__ == "__main__":
	A, B = build()
	with open(f"{D}/results/analyze3.txt", "w") as f:
		# ---------- A ----------
		lw = A.groupby("ev").dre.mean()  # run value of each batting event with a man on first, second empty (state-specific)
		A["lw"] = A.ev.map(lw).values
		ys = {"batting value (runs)": lambda a: a.lw, "K": lambda a: a.ev == "K", "BB": lambda a: a.ev == "BB", "single": lambda a: a.ev.str.startswith("1B"), "XBH": lambda a: a.ev.isin(["2B", "3B", "HR"]),
			"HR": lambda a: a.ev == "HR", "ground out": lambda a: a.ev == "OUTG",
			"WP or PB during PA": lambda a: a.wpb, "balk": lambda a: a.bk, "error on a non-batting play (pickoff/steal throw)": lambda a: a.err_nonpa,
			"error on the batter's play": lambda a: a.err_play, "throwing error on the batter's play": lambda a: a.therr_play, "any gift (WP/PB/BK/any error)": lambda a: (a.wpb + a.bk + a.err_nonpa + a.err_play) > 0}
		f.write("## A. Runner on first, second empty at the START of the PA. Slope per 100 PA; batter-season + pitcher-season fixed effects; clustered by runner\n")
		ta = fe_table(A, ys, "runner", lambda a: a.batter.astype(np.int64) * 10000 + a.season, lambda a: a.pitcher.astype(np.int64) * 10000 + a.season, f)
		ta.to_csv(f"{D}/results/pca_runner_on_first.csv", index=False)
		# ---------- B ----------
		f.write("\n## B. Batter running to first on an infield ground ball. Slope per 100 grounders; fielder-season-position + season-position-bathand fixed effects; clustered by batter\n")
		ysb = {"reached on error": lambda a: a.roe == 1, "reached on throwing error": lambda a: a.therr, "infield-fielded single": lambda a: a.hit, "safe at first any way": lambda a: (a.roe == 1) | a.hit}
		tb = fe_table(B, ysb, "batter", lambda a: (a.fielder.astype(np.int64) * 10000 + a.season) * 10 + a.pos, lambda a: (a.season * 10 + a.pos) * 2 + a.lhb, f)
		tb.to_csv(f"{D}/results/pca_batter_to_first.csv", index=False)
		# batter-level forced-error skill: ROE above what that fielder allows to everyone
		cellk = (B.season.values * 10 + B.pos.values) * 2 + B.lhb.values
		base = pd.Series(B.roe.values).groupby(cellk).transform("mean").values
		fk = (B.fielder.values.astype(np.int64) * 10000 + B.season.values) * 10 + B.pos.values
		dev = pd.Series(B.roe.values - base)
		fs, fn = dev.groupby(fk).transform("sum").values, dev.groupby(fk).transform("size").values
		B["exp"] = base + (fs - dev.values) / (fn - 1 + 300.0)   # fielder's own deviation, leaving this play out, shrunk
		B["x_roe"] = B.roe - B.exp
		val = B[B.roe == 1].dre.mean() - B[(B.roe == 0) & ~B.hit].dre.mean()
		f.write(f"\nRun value of reaching on error instead of making the ground out: {val:.3f} runs. Base rate of ROE on infield grounders: {100 * B.roe.mean():.2f}%\n")
		h = B.groupby(["batter", "season", "half"]).agg(x=("x_roe", "sum"), n=("x_roe", "size")).reset_index()
		w = h[h.half == 0].merge(h[h.half == 1], on=["batter", "season"], suffixes=("0", "1"))
		w = w[(w.n0 >= 60) & (w.n1 >= 60)]
		ps = B.groupby(["batter", "season"]).agg(x=("x_roe", "sum"), n=("x_roe", "size"), sp=("sp", "first")).reset_index()
		nx = ps.copy()
		nx["season"] -= 1
		yy = ps.merge(nx, on=["batter", "season"], suffixes=("0", "1"))
		yy = yy[(yy.n0 >= 120) & (yy.n1 >= 120)]
		for per, lo_, hi_ in (("1998-2014", 1998, 2014), ("2015-2025", 2015, 2025)):
			a = w[(w.season >= lo_) & (w.season <= hi_)]
			b = yy[(yy.season >= lo_) & (yy.season + 1 <= hi_)]
			xa, ya, xb, yb = (a.x0 / a.n0).values, (a.x1 / a.n1).values, (b.x0 / b.n0).values, (b.x1 / b.n1).values
			c1 = boot_ci(lambda i: np.corrcoef(xa[i], ya[i])[0, 1], a.batter.values, 300)
			c2 = boot_ci(lambda i: np.corrcoef(xb[i], yb[i])[0, 1], b.batter.values, 300)
			reg = ps[(ps.season >= lo_) & (ps.season <= hi_) & (ps.n >= 150)]
			f.write(f"Batter ROE above expected, {per}: split-half r = {np.corrcoef(xa, ya)[0, 1]:.3f} [{c1[0]:.3f},{c1[1]:.3f}] (n={len(a)}); year-to-year r = {np.corrcoef(xb, yb)[0, 1]:.3f} [{c2[0]:.3f},{c2[1]:.3f}] (n={len(b)}); "
				f"SD of season total (150+ grounders) = {reg.x.std():.2f} ROE = {reg.x.std() * val:.2f} runs\n")
		s = ps[(ps.n >= 120) & ps.sp.notna()]
		f.write(f"Correlation of season ROE-above-expected rate with sprint speed (2016-2025, 120+ grounders): r = {np.corrcoef(s.sp, s.x / s.n)[0, 1]:.3f} (n={len(s)})\n")
		nm = names()
		l = ps[(ps.season == 2025) & (ps.n >= 100)].copy()
		l["name"] = nm.name.reindex(l.batter).values
		l["runs"] = l.x * val
		l = l.sort_values("x", ascending=False)[["name", "n", "x", "runs", "sp"]].rename(columns={"n": "IF grounders", "x": "ROE above expected", "sp": "sprint ft/s"})
		f.write("\n### 2025 leaders, reached on error above expected (given the fielder), min 100 infield grounders\nTop 10\n" + l.head(10).round(2).to_string(index=False) + "\nBottom 10\n" + l.tail(10).round(2).to_string(index=False) + "\n")
	print(open(f"{D}/results/analyze3.txt").read())
