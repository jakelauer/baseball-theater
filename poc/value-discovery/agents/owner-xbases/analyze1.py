"""Step 3: is each XBC+ bucket a repeatable trait? size, sprint-speed link, mover test, leaderboards.

Run from the worktree root:  python3 poc/value-discovery/agents/owner-xbases/analyze1.py
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "poc/value-discovery/agents/owner-xbases")
from lib import D, COMP, load_rr, add_derived, names, sprint, wcorr, boot_ci  # noqa: E402

pd.set_option("display.width", 250)
ALL = COMP + ["xbc", "xbc_all", "bad_all", "own_all"]


def aggregate():
	rr = add_derived(load_rr())
	cols = [f"{c}_{u}" for c in COMP for u in ("r", "b")]
	# for team-mate baselines that share no play with the player:
	#  mates_<bucket> = what OTHER runners did on plays he was on; n_oth = how many other runners were on at his opportunities
	#  pt_* = play totals counted once per play (on the lead runner's row); n_play = plays with anyone on
	bc = rr.bases.values
	nrun = (bc & 1) + ((bc >> 1) & 1) + ((bc >> 2) & 1)
	rr["n_oth"] = ((nrun - 1) * rr.opp.values).astype(np.int16)
	top = np.where(bc & 4, 3, np.where(bc & 2, 2, 1))
	lead = rr.slot.values == top
	for k in ("clean", "bad", "stl"):
		rr[f"mates_{k}_r"] = rr[f"lead_{k}_r"] + rr[f"trail_{k}_r"]
	rr["mates_all_r"] = rr.mates_clean_r + rr.mates_bad_r + rr.mates_stl_r
	rr["own_all_r"] = rr.own_clean_r + rr.own_bad_r + rr.own_stl_r
	rr["play_bad_r"] = rr.own_bad_r + rr.oth_bad_r
	rr["play_xbc_r"] = rr.own_all_r + rr.oth_clean_r + rr.oth_bad_r + rr.oth_stl_r
	rr["pt_bad_all_r"] = np.where(lead, rr.play_bad_r, 0).astype(np.float32)
	rr["pt_xbc_r"] = np.where(lead, rr.play_xbc_r, 0).astype(np.float32)
	rr["pt_batout_r"] = np.where(lead, rr.batout_r, 0).astype(np.float32)
	rr["n_play"] = (lead & (rr.opp.values == 1)).astype(np.int8)
	cols += ["mates_clean_r", "mates_bad_r", "mates_stl_r", "mates_all_r", "pt_bad_all_r", "pt_xbc_r", "pt_batout_r", "n_oth", "n_play"]
	rr.drop(columns=["own_all_r"], inplace=True)
	ag = rr.groupby(["pid", "season", "team", "half"], observed=True)[cols + ["opp"]].sum().reset_index()
	for u in ("r", "b"):
		ag[f"own_all_{u}"] = ag[f"own_clean_{u}"] + ag[f"own_bad_{u}"] + ag[f"own_stl_{u}"]
		ag[f"bad_all_{u}"] = ag[f"own_bad_{u}"] + ag[f"oth_bad_{u}"]
		ag[f"xbc_{u}"] = ag[f"own_all_{u}"] + ag[f"oth_clean_{u}"] + ag[f"oth_bad_{u}"] + ag[f"oth_stl_{u}"]
		ag[f"xbc_all_{u}"] = ag[f"xbc_{u}"] + ag[f"batout_{u}"]
	ag.to_parquet(f"{D}/scratch/agg.parquet", index=False)
	return ag


def period(s):
	return np.where(s <= 2014, "fit 1998-2014", "test 2015-2025")


def reliability(ag, u="r"):
	rows = []
	ag = ag[ag.season != 2020]
	h = ag.groupby(["pid", "season", "half"])[[f"{c}_{u}" for c in ALL] + ["opp"]].sum().reset_index()
	h0, h1 = h[h.half == 0], h[h.half == 1]
	sh = h0.merge(h1, on=["pid", "season"], suffixes=("0", "1"))
	sh = sh[(sh.opp0 >= 75) & (sh.opp1 >= 75)]
	ps = ag.groupby(["pid", "season"])[[f"{c}_{u}" for c in ALL] + ["opp"]].sum().reset_index()
	nx = ps.copy()
	nx["season"] -= 1
	yy = ps.merge(nx, on=["pid", "season"], suffixes=("0", "1"))
	yy = yy[(yy.opp0 >= 150) & (yy.opp1 >= 150)]
	for per in ("fit 1998-2014", "test 2015-2025"):
		a = sh[period(sh.season) == per]
		b = yy[period(yy.season + 1) == per]
		b = b[period(b.season) == per]
		for c in ALL:
			k = f"{c}_{u}"
			xa, ya = (a[k + "0"] / a.opp0).values, (a[k + "1"] / a.opp1).values
			xb, yb = (b[k + "0"] / b.opp0).values, (b[k + "1"] / b.opp1).values
			r1 = np.corrcoef(xa, ya)[0, 1]
			r2 = np.corrcoef(xb, yb)[0, 1]
			lo1, hi1 = boot_ci(lambda i: np.corrcoef(xa[i], ya[i])[0, 1], a.pid.values, 300)
			lo2, hi2 = boot_ci(lambda i: np.corrcoef(xb[i], yb[i])[0, 1], b.pid.values, 300)
			# size: season totals for regulars
			q = ps[(period(ps.season) == per) & (ps.opp >= 300)]
			sd = q[k].std()
			rows.append(dict(period=per, comp=c, split_half_r=r1, sh_lo=lo1, sh_hi=hi1, sh_full_season=2 * r1 / (1 + r1) if r1 > 0 else np.nan, n_sh=len(a),
				yty_r=r2, yty_lo=lo2, yty_hi=hi2, n_yty=len(b), sd_season=sd, p05=q[k].quantile(.05), p95=q[k].quantile(.95), n_reg=len(q)))
	return pd.DataFrame(rows)


def sprint_link(ag):
	sp = sprint()
	ps = ag.groupby(["pid", "season"])[[f"{c}_r" for c in ALL] + ["opp"]].sum().reset_index()
	m = ps.merge(sp, on=["pid", "season"])
	m = m[(m.opp >= 150) & (m.season != 2020)]
	rows = []
	car = m.groupby("pid").agg(**{c: (f"{c}_r", "sum") for c in ALL}, opp=("opp", "sum"), sp=("sprint_speed", "mean")).reset_index()
	car = car[car.opp >= 600]
	for c in ALL:
		x, y = m.sprint_speed.values, (m[f"{c}_r"] / m.opp).values
		lo, hi = boot_ci(lambda i: np.corrcoef(x[i], y[i])[0, 1], m.pid.values, 300)
		slope = np.polyfit(x, y * 300, 1)[0]
		rows.append(dict(comp=c, r_season=np.corrcoef(x, y)[0, 1], lo=lo, hi=hi, n=len(m), runs_per_300opp_per_ftps=slope,
			r_career=np.corrcoef(car.sp, car[c] / car.opp)[0, 1], n_career=len(car)))
	return pd.DataFrame(rows)


def movers(ag):
	"""Does the bucket travel with the player (his old rate), or does it belong to the new team (new team-mates' rate)?
	Team-mates' rates use only plays the player was NOT on base for, so the two share no play.
	Only the team each stint was played for counts (largest stint per season)."""
	ag = ag[ag.season != 2020]
	extra = ["mates_clean_r", "mates_bad_r", "mates_stl_r", "mates_all_r", "pt_bad_all_r", "pt_xbc_r", "pt_batout_r", "n_oth", "n_play"]
	st = ag.groupby(["pid", "season", "team"])[[f"{c}_r" for c in ALL] + extra + ["opp"]].sum().reset_index()
	tm = st.groupby(["season", "team"])[[f"{c}_r" for c in ALL] + extra + ["opp"]].sum().reset_index()
	st = st.merge(tm, on=["season", "team"], suffixes=("", "_tm"))
	main = st.sort_values("opp").groupby(["pid", "season"]).tail(1)
	nx = main.copy()
	nx["season"] -= 1
	p = main.merge(nx, on=["pid", "season"], suffixes=("0", "1"))
	p = p[(p.opp0 >= 150) & (p.opp1 >= 150)]
	p["mover"] = p.team0 != p.team1

	def mates(c, t):
		if c in ("own_clean", "own_bad", "own_stl", "own_all"):
			k = c.replace("own_", "")
			num = p[f"{c}_r_tm{t}"] - p[f"{c}_r{t}"] - p[f"mates_{k}_r{t}"]
			den = p[f"opp_tm{t}"] - p[f"opp{t}"] - p[f"n_oth{t}"]
		else:  # play-total stats: team plays he was not on
			pt = {"bad_all": "pt_bad_all_r", "xbc": "pt_xbc_r", "batout": "pt_batout_r"}[c]
			num = p[f"{pt}_tm{t}"] - p[f"{c}_r{t}"]
			den = p[f"n_play_tm{t}"] - p[f"opp{t}"]
		return (num / den).values
	rows = []
	for c in ("own_clean", "own_bad", "own_stl", "own_all", "bad_all", "batout", "xbc"):
		k = f"{c}_r"
		old = (p[k + "0"] / p.opp0).values
		new = (p[k + "1"] / p.opp1).values
		mates_new, mates_old = mates(c, 1), mates(c, 0)
		for lab, msk in (("stayer", ~p.mover.values), ("mover", p.mover.values)):
			X = np.column_stack([np.ones(msk.sum()), old[msk], mates_new[msk], mates_old[msk]])
			y = new[msk]

			def fit(i, X=X, y=y):
				return np.linalg.lstsq(X[i], y[i], rcond=None)[0][1:]
			b = fit(np.arange(len(y)))
			ci = boot_ci(fit, p.pid.values[msk], 300)
			rows.append(dict(comp=c, group=lab, n=int(msk.sum()), r_old_new=np.corrcoef(old[msk], y)[0, 1], r_matesnew_new=np.corrcoef(mates_new[msk], y)[0, 1],
				b_own_old=b[0], own_lo=ci[0][0], own_hi=ci[1][0], b_mates_new=b[1], mn_lo=ci[0][1], mn_hi=ci[1][1], b_mates_old=b[2], mo_lo=ci[0][2], mo_hi=ci[1][2]))
	return pd.DataFrame(rows)


def leaders(ag, season=2025):
	nm = names()
	ps = ag[ag.season == season].groupby("pid")[[f"{c}_{u}" for c in ALL for u in ("r", "b")] + ["opp"]].sum().reset_index()
	ps = ps[ps.opp >= 150]
	ps["name"] = nm.name.reindex(ps.pid).values
	out = []
	for k, lab in (("xbc_b", "XBC+ bases (team extra bases above average while he is on, given the batting event)"), ("xbc_r", "XBC+ runs"),
			("own_all_r", "Runner's own credit, runs (clean + bad-defence + steals)"), ("bad_all_b", "Bad-defence bases above average while he is on (all team-mates)"),
			("own_bad_r", "His own bad-defence runs")):
		s = ps.sort_values(k, ascending=False)
		out.append(f"\n### {lab}: {season}, min 150 times on base at a plate appearance\nTop 10\n" + s.head(10)[["name", "opp", k, "own_clean_r", "own_bad_r", "own_stl_r", "oth_clean_r", "oth_bad_r"]].round(1).to_string(index=False)
			+ "\nBottom 10\n" + s.tail(10)[["name", "opp", k, "own_clean_r", "own_bad_r", "own_stl_r", "oth_clean_r", "oth_bad_r"]].round(1).to_string(index=False))
	return "\n".join(out)


if __name__ == "__main__":
	ag = aggregate()
	with open(f"{D}/results/analyze1.txt", "w") as f:
		for u in ("r", "b"):
			r = reliability(ag, u)
			r.to_csv(f"{D}/results/reliability_{u}.csv", index=False)
			f.write(f"\n## Reliability, unit={u} (rates per time on base; sd/p05/p95 are season totals for 300+ opps)\n" + r.round(3).to_string(index=False) + "\n")
		s = sprint_link(ag)
		f.write("\n## Link to Statcast sprint speed 2016-2025 (player-seasons 150+ opps)\n" + s.round(3).to_string(index=False) + "\n")
		for lab, sub in (("all seasons", ag), ("test 2015-2025 only", ag[ag.season >= 2015]), ("fit 1998-2014 only", ag[ag.season <= 2014])):
			m = movers(sub)
			f.write(f"\n## Mover vs stayer, runs per opportunity, {lab}\n" + m.round(3).to_string(index=False) + "\n")
		f.write(leaders(ag))
	print(open(f"{D}/results/analyze1.txt").read())
