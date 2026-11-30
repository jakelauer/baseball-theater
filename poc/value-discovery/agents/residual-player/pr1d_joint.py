"""P-R1, part 4: one joint decomposition of the mover gap (same bootstrap draws for every piece).

Run from the worktree root after pr1_movers.py:
    nice -n 19 python3 poc/value-discovery/agents/residual-player/pr1d_joint.py

raw gap G = r_stay - r_move (year to year, raw series)
  context share     = (G - G_adj) / G            G_adj on the series with park, opponents, role, team staff
                                                 level and lineup removed (pr1_movers.py)
  composition share = (r_stay_adj - r_move_expected_adj) / G   movers' lower within-season reliability
  remaining share   = 1 - context - composition  real change at the move, unmeasured context, noise
Bootstrap 1,000 over players; 90% intervals. Eras: fit (pairs ending 1999-2014), test (2015-2025), all.
"""
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path("poc/value-discovery/agents/residual-player")
RNG = np.random.default_rng(23)


def wr(x, y, w):
	mx, my = np.average(x, weights=w), np.average(y, weights=w)
	return np.sum(w * (x - mx) * (y - my)) / np.sqrt(np.sum(w * (x - mx) ** 2) * np.sum(w * (y - my) ** 2))


def one(p, w):
	mv = p.mover.to_numpy()
	r = {}
	for ser in ("raw", "adj"):
		for g, m in (("s", ~mv), ("m", mv)):
			ww = w * m
			r[ser, g] = wr(p[ser].to_numpy(), p[ser + "_n"].to_numpy(), ww)
			R = []
			for suf in ("", "_n"):
				rh = wr(p[ser + "_h0" + suf].to_numpy(), p[ser + "_h1" + suf].to_numpy(), ww)
				R.append(max(2 * rh / (1 + rh), 1e-3))
			r[ser, g, "R"] = R[0] * R[1]
	G = r["raw", "s"] - r["raw", "m"]
	Ga = r["adj", "s"] - r["adj", "m"]
	exp = r["adj", "s"] * np.sqrt(r["adj", "m", "R"] / r["adj", "s", "R"])
	ctx = (G - Ga) / G
	comp = (r["adj", "s"] - exp) / G
	return np.array([G, Ga, ctx, comp, 1 - ctx - comp, r["raw", "s"], r["raw", "m"]])


rows = []
for who in ("batter", "pitcher"):
	for comp in ("last", "last_nb", "last_type", "last_res"):
		p = pd.read_parquet(HERE / f"scratch/pairs_{who}_{comp}.parquet")
		ctxc = [c for c in p.columns if c not in ("season", "player", "n", "nteam", "team", "raw", "raw_h0", "raw_h1", "adj_h0", "adj_h1",
			"n_h0", "n_h1", "mover", "era") and not c.endswith("_n")]
		p["adj"] = p.raw - p[ctxc].sum(axis=1); p["adj_n"] = p.raw_n - p[[c + "_n" for c in ctxc]].sum(axis=1)
		for era in ("fit", "test", "all"):
			q = (p if era == "all" else p[p.era == era]).reset_index(drop=True)
			u, inv = np.unique(q.player.to_numpy(), return_inverse=True)
			pt = one(q, np.ones(len(q)))
			bs = np.array([one(q, np.bincount(RNG.integers(0, len(u), len(u)), minlength=len(u))[inv].astype(float)) for _ in range(1000)])
			lo, hi = np.percentile(bs, 5, axis=0), np.percentile(bs, 95, axis=0)
			names = ["gap_raw", "gap_adj", "context", "composition", "remaining", "r_stay", "r_move"]
			row = dict(who=who, comp=comp, era=era, n_move=int(q.mover.sum()), n_stay=int((~q.mover).sum()))
			for i, nm in enumerate(names):
				row[nm] = round(pt[i], 3); row[nm + "_lo"] = round(lo[i], 3); row[nm + "_hi"] = round(hi[i], 3)
			rows.append(row)
t = pd.DataFrame(rows)
t.to_csv(HERE / "results/pr1_joint_decomposition.csv", index=False)
pd.set_option("display.width", 300, "display.max_columns", 40)
print(t[["who", "comp", "era", "n_move", "r_stay", "r_move", "gap_raw", "gap_raw_lo", "gap_raw_hi", "context", "context_lo", "context_hi", "composition",
		 "composition_lo", "composition_hi", "remaining", "remaining_lo", "remaining_hi"]].to_string())
