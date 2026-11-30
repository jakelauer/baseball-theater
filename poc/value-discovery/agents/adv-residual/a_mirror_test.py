"""Tests on the independently built mirror (scratch/mirror_ts.parquet).
1. Agreement with residual-team's leftover rows (their scratch), per team-season.
2. Is it already inside v2's defence pot under another name? corr with v2 pitching and fielding credit.
3. The identity behind 'slope 1 against the real-runs residual': real runs allowed minus linear-weight runs
   allowed = state-sequencing + opponents' leftover (+ inning-start constant). So a term v2 omits from the defence
   side must have slope ~1 against any real-runs residual: the slope is arithmetic, not evidence of who earned it.
4. Slope of (N0 - v2 predicted) on the mirror, fit/confirm, my code, bootstrap over team-seasons.
"""
import numpy as np, pandas as pd
rng = np.random.default_rng(20261130)
m = pd.read_parquet("scratch/mirror_ts.parquet")
lg = pd.read_parquet("../residual-team/scratch/leftover_game.parquet")
theirs = lg.groupby(["season", "team"])[["a_dp", "a_adv", "a_alone"]].sum().reset_index()
x = m.merge(theirs, on=["season", "team"], how="inner")
print("match rows", len(x), "of", len(m))
for mine, th in (("d_dp", "a_dp"), ("d_adv", "a_adv"), ("d_alone", "a_alone")):
	print(f"  corr mine {mine} vs theirs {th}: {np.corrcoef(x[mine], x[th])[0,1]:.3f}; SD {x[mine].std():.2f} vs {x[th].std():.2f}")
x["mir"] = -(x.d_dp + x.d_adv + x.d_alone)          # credit to the defence (runs saved)
x["mir_th"] = -(x.a_dp + x.a_adv + x.a_alone)
t = pd.read_parquet("../by-quality/scratch/teams.parquet")
x = x.merge(t[["season", "team", "g", "real", "N0", "N2x", "v2", "v2c_pit", "v2c_fld", "v2c_off", "rs", "ra"]], on=["season", "team"])
print("rows with v2:", len(x))
cc = [np.corrcoef(x.mir, z)[0, 1] for z in (x.v2c_fld, x.v2c_pit, x.v2c_fld + x.v2c_pit, x.v2c_off)]
print("corr mirror with v2 fielding %.2f, pitching %.2f, pit+fld %.2f, offence %.2f" % tuple(cc))
# 3. identity: real runs allowed vs linear-weight runs allowed
x["ra_minus_lw"] = x.d_dre - x.d_lw      # = d_seq + d_left exactly
print("identity check max |(d_dre-d_lw)-(d_seq+d_left)| = %.2e" % np.abs(x.ra_minus_lw - (x.d_seq + x.d_left)).max())
v = x.ra_minus_lw.var()
print("var share of (real RA - lw RA) from opp leftover: %.2f, from state-sequencing: %.2f, cov term %.2f" % (x.d_left.var() / v, x.d_seq.var() / v, 2 * np.cov(x.d_left, x.d_seq)[0, 1] / v))
# 4. regression of N0 - v2 on mirror in wins
x = x[x.season != 2020].copy()
rpg = x.groupby("season").apply(lambda q: (q.rs.sum() + q.ra.sum()) / q.g.sum()).rename("rpg")
x = x.join(rpg, on="season")
xexp = x.rpg ** 0.287
# derivation: W = 162 RS^x/(RS^x+RA^x); dW/dRS at RS=RA=R is 162 x /(4 R), R = team season runs = rpg/2*162 -> x/(2 rpg)
x["wpr"] = xexp / (2 * x.rpg)
x["mir_w"] = x.mir * x.wpr * 162 / x.g
x["r_real"] = x.N0 - x.v2
x["r_act"] = x.real - x.v2
def slope(q, ycol):
	b = np.polyfit(q.mir_w, q[ycol], 1)[0]
	bs = [np.polyfit(q.mir_w.to_numpy()[i], q[ycol].to_numpy()[i], 1)[0] for i in (rng.integers(0, len(q), len(q)) for _ in range(1000))]
	r0 = np.sqrt(np.mean((q[ycol] - q[ycol].mean()) ** 2)); r1 = np.sqrt(np.mean((q[ycol] - q.mir_w - (q[ycol] - q.mir_w).mean()) ** 2))
	return b, np.percentile(bs, 2.5), np.percentile(bs, 97.5), r0, r1
print("mirror SD in wins: %.2f" % x.mir_w.std())
for era, q in (("fit 1998-2014", x[x.season <= 2014]), ("confirm 2015-2025", x[x.season >= 2015])):
	for ycol in ("r_real", "r_act"):
		b, lo, hi, r0, r1 = slope(q, ycol)
		print(f"  {era} {ycol}: slope {b:.2f} ({lo:.2f}, {hi:.2f}); RMS (centred) {r0:.2f} -> {r1:.2f} with mirror at coefficient 1")
x.to_parquet("scratch/mirror_merged.parquet", index=False)
