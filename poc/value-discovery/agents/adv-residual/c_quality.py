"""Adversarial re-derivation of by-quality's headline: 'every system over-credits the best tenth'.
Own code: B-R per-stint team totals loaded from the raw published files (aggregate results only leave scratch),
deciles by each system's own prediction recomputed inside each era and each bootstrap draw.
Benchmarks for the errors-in-variables worry:
  * P0  = the team's own PythagenPat on its real runs (a 'perfect run accountant': every real run credited once);
  * N0  = the same, park/schedule neutral (target-principles);
  * simulation: a system equal to true quality T (no tilt possible), and T plus independent noise u of SD s.
Then the decided-game explanation re-built with my own decided-state runs from the play-by-play.
"""
import pathlib
import numpy as np, pandas as pd
rng = np.random.default_rng(20261130)
HERE = pathlib.Path(__file__).resolve().parent
W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
MAP = {"CHC": "CHN", "CHW": "CHA", "FLA": "FLO", "KCR": "KCA", "LAA": "ANA", "LAD": "LAN", "NYM": "NYN", "NYY": "NYA", "SDP": "SDN", "SFG": "SFN", "STL": "SLN", "TBD": "TBA", "TBR": "TBA", "WSN": "WAS"}
def load_br():
	b = pd.read_csv(W / "bbref/war_daily_bat.txt", usecols=["year_ID", "team_ID", "WAR"], na_values="NULL", encoding="latin-1", low_memory=False)
	p = pd.read_csv(W / "bbref/war_daily_pitch.txt", usecols=["year_ID", "team_ID", "WAR"], na_values="NULL", encoding="latin-1", low_memory=False)
	x = pd.concat([b, p]); x = x[(x.year_ID >= 1998) & (x.year_ID <= 2025)]
	x["team"] = x.team_ID.replace(MAP)
	return x.groupby(["year_ID", "team"]).WAR.sum().rename("br_war").reset_index().rename(columns={"year_ID": "season"})
t = pd.read_parquet(HERE.parent / "by-quality/scratch/teams.parquet", columns=["season", "team", "g", "real", "P0", "N0", "N2x", "v2", "rs", "ra", "B-R published"])
br = load_br()
t = t.merge(br, on=["season", "team"], how="left")
print("B-R match: %d of %d team-seasons; unmatched codes:" % (t.br_war.notna().sum(), len(t)), sorted(set(br.team) - set(t.team)))
# fix Oakland/Athletics code if needed
t["br"] = 0.294 * 162 + t.br_war * 162 / t.g
print("corr of my B-R prediction with by-quality's 'B-R published': %.4f, max abs diff %.2f wins" % (np.corrcoef(t.br.fillna(0), t["B-R published"].fillna(0))[0, 1], (t.br - t["B-R published"]).abs().max()))
t = t[t.season != 2020].copy()
SYS = {"v2": "v2", "B-R": "br", "P0 (own Pythag, real runs)": "P0", "N0 (neutral Pythag, real runs)": "N0", "N2x (neutral BaseRuns+)": "N2x"}
def top_bottom(q, col, by=None):
	by = col if by is None else by
	r = q.real - q[col]
	dec = pd.qcut(q[by].rank(method="first"), 10, labels=False)
	return r[dec == 9].mean(), r[dec == 0].mean(), np.polyfit(q[col], r, 1)[0]
rows = []
for era, q in (("1998-2014", t[t.season <= 2014]), ("2015-2025", t[t.season >= 2015])):
	for name, col in SYS.items():
		qq = q[q[col].notna()].reset_index(drop=True)
		tp, bt, sl = top_bottom(qq, col)
		bs = np.array([top_bottom(qq.iloc[rng.integers(0, len(qq), len(qq))].reset_index(drop=True), col) for _ in range(1000)])
		lo, hi = np.percentile(bs, [2.5, 97.5], axis=0)
		rows.append(dict(era=era, system=name, n=len(qq), top10=tp, top_lo=lo[0], top_hi=hi[0], bottom10=bt, bot_lo=lo[1], bot_hi=hi[1], slope=sl, sl_lo=lo[2], sl_hi=hi[2]))
res = pd.DataFrame(rows)
pd.set_option("display.width", 200)
print(res.round(2).to_string(index=False))
res.round(3).to_csv(HERE / "results/quality_topdecile.csv", index=False)
# simulation: errors in variables
print("\nSimulation (1998-2025 shape): T with SD of P0, luck e SD = SD(actual - P0); system = T + u")
q = t.copy(); sdT = q.P0.std(); sde = (q.real - q.P0).std()
for s in (0.0, 1.0, 2.0, 3.0, 4.0):
	out = []
	for _ in range(400):
		T = 81 + sdT * rng.standard_normal(810); A = T + sde * rng.standard_normal(810); P = T + s * rng.standard_normal(810)
		dec = pd.qcut(pd.Series(P).rank(method="first"), 10, labels=False).to_numpy()
		out.append(((A - P)[dec == 9].mean(), (A - P)[dec == 0].mean(), np.polyfit(P, A - P, 1)[0]))
	o = np.mean(out, axis=0)
	print(f"  noise SD {s:.0f} wins: top tenth {o[0]:+.2f}, bottom {o[1]:+.2f}, slope {o[2]:+.3f}")
