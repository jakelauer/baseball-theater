"""Small feasibility checks behind brain-targets/RESULT.md (run from the worktree root, ~2 min, 1 core).

E1  noise floor and team-only baseline of the prior study's other-half test (attribution_splits.parquet, 'bsr' column)
E2  playing-time churn between halves: random game split vs chronological split (2017-2019)
E3  sensitivity of each split to a credit-preserving teammate shuffle (placebo WAR), hitters only, 2017-2019
E4  base rates: multi-team player-seasons; regulars' games missed
All randomness seeded. Reads $WARDATA only; writes nothing.
"""
import numpy as np
import pandas as pd

W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
SEASONS = [2017, 2018, 2019]


def e1():
	a = pd.read_parquet(f"{W}/attribution_splits.parquet", columns=["season", "team", "bsr", "split", "dir"])
	p = a.pivot_table(index=["season", "team", "split"], columns="dir", values="bsr").reset_index()
	p.columns = ["season", "team", "split", "A", "B"]
	p = p[p.season != 2020]
	tr, te = p[p.season <= 2014], p[p.season >= 2015]
	noise = np.sqrt(((te.A - te.B) ** 2).mean() / 2)
	coef = np.linalg.lstsq(np.c_[np.ones(len(tr)), tr.A], tr.B, rcond=None)[0]
	e = np.r_[(te.B - coef[0] - coef[1] * te.A) ** 2, (te.A - coef[0] - coef[1] * te.B) ** 2]
	talent = np.sqrt(te[["A", "B"]].stack().var() - noise ** 2)
	print(f"E1 per-half target noise SD {noise:.2f}; team-only baseline RMSE {np.sqrt(e.mean()):.2f} (coef {coef[1]:.3f}); talent SD {talent:.2f}; mean-only {te.B.std():.2f}")


def halves(rng):
	b = pd.read_parquet(f"{W}/credit/bat.parquet", columns=["gid", "team", "player", "pa", "season"], filters=[("season", "in", SEASONS)])
	g = b[["season", "gid"]].drop_duplicates()
	g["date"] = g.gid.str[3:11]
	g["rand"] = rng.integers(0, 2, len(g))
	g["chron"] = (g.groupby("season").date.rank(pct=True) > 0.5).astype(int)
	return b.merge(g, on=["season", "gid"])


def e2_e3(b, rng):
	ps = pd.read_parquet(f"{W}/player_season.parquet", columns=["season", "team", "player", "pa", "war_pos_seq"], filters=[("season", "in", SEASONS)])
	ps = ps[ps.pa > 0].assign(rate=lambda d: d.war_pos_seq / d.pa)
	for col in ["rand", "chron"]:
		s = b.groupby(["season", "team", col, "player"]).pa.sum().unstack(col, fill_value=0)
		sh = s / s.groupby(level=[0, 1]).transform("sum")
		churn = (sh[0] - sh[1]).abs().groupby(level=[0, 1]).sum() / 2
		s = s.reset_index().merge(ps[["season", "team", "player", "rate"]], on=["season", "team", "player"])
		s = s[s[0] > 0].copy()
		s["X"] = s.rate * s[0]
		s["ratio"] = (s[1] / s[0]).clip(upper=5)
		right = (s.X * s.ratio).groupby([s.season, s.team]).sum() * 2
		sds = []
		for _ in range(30):
			s["Xp"] = s.groupby(["season", "team"]).X.transform(lambda x: x.sample(frac=1, random_state=int(rng.integers(1e9))).values)
			sds.append(((s.Xp * s.ratio).groupby([s.season, s.team]).sum() * 2 - right).std())
		print(f"E2 {col}: PA-share churn mean {churn.mean():.3f} sd {churn.std():.3f}   E3 shuffle-placebo SD {np.mean(sds):.2f} wins/162")


def e4(b):
	ps = pd.read_parquet(f"{W}/player_season.parquet", columns=["season", "team", "player", "pa", "bf"])
	ps = ps[ps.season != 2020]
	m = ps.groupby(["season", "player"]).team.nunique()
	multi = ps[ps.set_index(["season", "player"]).index.isin(m[m > 1].index)]
	big = multi[(multi.pa >= 150) | (multi.bf >= 150)].groupby(["season", "player"]).size()
	n = ps.season.nunique()
	print(f"E4 multi-team player-seasons {(m > 1).sum()} ({(m > 1).sum() / n:.1f}/season); >=150 PA or BF in 2+ stints {(big >= 2).sum()} ({(big >= 2).sum() / n:.1f}/season)")
	gp = b.groupby(["season", "team", "player"]).gid.nunique()
	tg = b.groupby(["season", "team"]).gid.nunique()
	r = gp / tg.reindex(gp.index.droplevel(2)).values
	reg = r[r > 0.6]
	print(f"E4 regulars (>60% of games, {SEASONS}) {len(reg)}; mean games missed {((1 - reg) * 162).mean():.1f}")


if __name__ == "__main__":
	rng = np.random.default_rng(11)
	e1()
	b = halves(rng)
	e2_e3(b, rng)
	e4(b)
