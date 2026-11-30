"""Step 6: checks behind the recommended credit rule.

Run from the worktree root:  python3 poc/value-discovery/agents/owner-xbases/analyze4.py
1. Pete Crow-Armstrong's 2025 line, with percentiles.
2. "Net" runner credit: on a ground-ball out with a man on first, the batter's leftover is the mirror image of the runner's
   (the defence retires one or the other). Does giving the batter's leftover on those plays to the runner make the runner's
   credit more or less repeatable / portable?
3. The batter's side: is the batter's own leftover with a man on first his own trait, or does it depend on who is on first?
"""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "poc/value-discovery/agents/owner-xbases")
from lib import D, load_rr, names, sprint  # noqa: E402

pd.set_option("display.width", 250)


def yty(ps, k, n="n", minn=150, lo=2015, hi=2025):
	ps = ps[ps.season != 2020]
	nx = ps.copy()
	nx["season"] -= 1
	m = ps.merge(nx, on=[ps.columns[0], "season"], suffixes=("0", "1"))
	m = m[(m[n + "0"] >= minn) & (m[n + "1"] >= minn) & (m.season >= lo) & (m.season + 1 <= hi)]
	return np.corrcoef(m[k + "0"] / m[n + "0"], m[k + "1"] / m[n + "1"])[0, 1], len(m)


if __name__ == "__main__":
	out = []
	nm = names()
	ag = pd.read_parquet(f"{D}/scratch/agg.parquet")
	a = ag[ag.season == 2025].groupby("pid").sum(numeric_only=True).reset_index()
	a = a[a.opp >= 150]
	a["name"] = nm.name.reindex(a.pid).values
	cols = ["xbc_b", "xbc_r", "own_all_r", "own_clean_r", "own_bad_r", "own_stl_r", "oth_clean_r", "oth_bad_r", "bad_all_b", "bad_all_r", "batout_r"]
	me = a[a.name == "Pete Crow-Armstrong"]
	out.append(f"## Pete Crow-Armstrong 2025 (opps={int(me.opp.iloc[0])}; {len(a)} players with 150+ opps)")
	for c in cols:
		out.append(f"{c:14s} {me[c].iloc[0]:7.1f}   percentile {100 * (a[c] < me[c].iloc[0]).mean():.0f}")

	rr = load_rr(["season", "pid", "batter", "team", "slot", "opp", "ev", "clean_r", "bat_clean_r", "stl_r", "bad_r"])
	rr = rr[rr.season != 2020]
	force = (rr.slot.values == 1) & (rr.ev.astype(str).values == "OUTG")
	rr["net_r"] = rr.clean_r + np.where(force, rr.bat_clean_r, 0)
	rr["mirror_r"] = np.where(force, rr.bat_clean_r, 0).astype(np.float32)
	ps = rr.groupby(["pid", "season"]).agg(clean_r=("clean_r", "sum"), net_r=("net_r", "sum"), mirror_r=("mirror_r", "sum"), n=("opp", "sum")).reset_index()
	out.append("\n## Runner credit, plain vs net of the batter's mirror-image leftover on ground-ball outs with him on first")
	for per, lo, hi in (("1998-2014", 1998, 2014), ("2015-2025", 2015, 2025)):
		for k in ("clean_r", "net_r", "mirror_r"):
			r, n = yty(ps, k, lo=lo, hi=hi)
			q = ps[(ps.season >= lo) & (ps.season <= hi) & (ps.n >= 300)]
			out.append(f"{per} {k:9s} year-to-year r = {r:.3f} (n={n}); SD of season total (300+ opps) = {q[k].std():.2f} runs; mean = {q[k].mean():.2f}")
	sp = sprint()
	m = ps.merge(sp, on=["pid", "season"])
	m = m[m.n >= 150]
	for k in ("clean_r", "net_r", "mirror_r"):
		out.append(f"sprint link {k:9s} r = {np.corrcoef(m.sprint_speed, m[k] / m.n)[0, 1]:.3f}; runs per 300 opps per ft/s = {np.polyfit(m.sprint_speed, 300 * m[k] / m.n, 1)[0]:.2f} (n={len(m)})")
	# movers: does it travel
	st = rr.groupby(["pid", "season", "team"]).agg(clean_r=("clean_r", "sum"), net_r=("net_r", "sum"), n=("opp", "sum")).reset_index()
	main = st.sort_values("n").groupby(["pid", "season"]).tail(1)
	nx = main.copy()
	nx["season"] -= 1
	p = main.merge(nx, on=["pid", "season"], suffixes=("0", "1"))
	p = p[(p.n0 >= 150) & (p.n1 >= 150)]
	for k in ("clean_r", "net_r"):
		for lab, msk in (("stayers", p.team0 == p.team1), ("movers", p.team0 != p.team1)):
			q = p[msk]
			out.append(f"{k:8s} {lab}: slope new on old = {np.polyfit(q[k + '0'] / q.n0, q[k + '1'] / q.n1, 1)[0]:.3f}, r = {np.corrcoef(q[k + '0'] / q.n0, q[k + '1'] / q.n1)[0, 1]:.3f} (n={len(q)})")

	# batter's side
	b = rr[(rr.slot == 1) & (rr.opp == 1)]
	bs = b.groupby(["batter", "season"]).agg(bat_clean_r=("bat_clean_r", "sum"), n=("opp", "sum")).reset_index()
	out.append("\n## Batter's own leftover (given his batting event) with a man on first: is it the batter's trait?")
	for per, lo, hi in (("1998-2014", 1998, 2014), ("2015-2025", 2015, 2025)):
		r, n = yty(bs, "bat_clean_r", minn=100, lo=lo, hi=hi)
		q = bs[(bs.season >= lo) & (bs.season <= hi) & (bs.n >= 150)]
		out.append(f"{per}: year-to-year r = {r:.3f} (n={n}); SD of season total (150+ PA with a man on first) = {q.bat_clean_r.std():.2f} runs")
	mb = bs.merge(sp.rename(columns={"pid": "batter"}), on=["batter", "season"])
	mb = mb[mb.n >= 100]
	out.append(f"link to the BATTER's sprint speed: r = {np.corrcoef(mb.sprint_speed, mb.bat_clean_r / mb.n)[0, 1]:.3f}; runs per 150 PA per ft/s = {np.polyfit(mb.sprint_speed, 150 * mb.bat_clean_r / mb.n, 1)[0]:.2f} (n={len(mb)})")
	open(f"{D}/results/analyze4.txt", "w").write("\n".join(out) + "\n")
	print("\n".join(out))
