"""P-R1, part 2: how much of the mover gap is who the movers are (composition), not what they left behind.

Run from the worktree root after pr1_movers.py (reads its scratch/pairs_*.parquet):
    nice -n 19 python3 poc/value-discovery/agents/residual-player/pr1b_composition.py

Within one season a mover (one team all season y, another all season y+1) has a constant team context,
exactly like a stayer. So if movers' odd/even-game reliability inside a season is lower than stayers', the
movers are a population with less true spread (or more noise per PA), and their year-to-year r is lower
for that reason alone. Expected mover r if movers had the stayers' true year-to-year correlation:
    r_move_expected = r_stay * sqrt(Rm_y * Rm_y1) / sqrt(Rs_y * Rs_y1)
with R = full-season reliability (Spearman-Brown of the odd/even r). composition share =
(r_stay - r_move_expected) / (r_stay - r_move). Done on the raw series and on the fully context-adjusted
series (park, opponents, role, team staff level, lineup). Bootstrap 400 over players. 2020 excluded.
"""
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path("poc/value-discovery/agents/residual-player")
RNG = np.random.default_rng(11)


def wr(x, y, w):
	mx, my = np.average(x, weights=w), np.average(y, weights=w)
	return np.sum(w * (x - mx) * (y - my)) / np.sqrt(np.sum(w * (x - mx) ** 2) * np.sum(w * (y - my) ** 2))


def stats(p, ser, w):
	mv = p.mover.to_numpy()
	out = {}
	for g, m in (("s", ~mv), ("m", mv)):
		ww = w * m
		r = wr(p[ser].to_numpy(), p[ser + "_n"].to_numpy(), ww)
		R = []
		for suf in ("", "_n"):
			rh = wr(p[ser + "_h0" + suf].to_numpy(), p[ser + "_h1" + suf].to_numpy(), ww)
			R.append(2 * rh / (1 + rh))
		out[g] = (r, R)
	rs, Rs = out["s"]; rm, Rm = out["m"]
	exp = rs * np.sqrt(max(Rm[0] * Rm[1], 1e-6) / max(Rs[0] * Rs[1], 1e-6))
	return dict(r_stay=rs, r_move=rm, rel_stay=np.sqrt(Rs[0] * Rs[1]), rel_move=np.sqrt(max(Rm[0] * Rm[1], 0)), r_move_expected=exp,
				gap=rs - rm, comp_share=(rs - exp) / (rs - rm) if rs != rm else np.nan)


rows = []
for f in sorted((HERE / "scratch").glob("pairs_*.parquet")):
	_, who, comp = f.stem.split("_", 2)
	p = pd.read_parquet(f)
	p["adj"] = p.raw - (p.raw - p.raw)  # placeholder overwritten below
	# adjusted season means: raw minus every context column present
	ctx = [c for c in p.columns if c not in ("season", "player", "n", "nteam", "team", "raw", "raw_h0", "raw_h1", "adj_h0", "adj_h1",
		"n_h0", "n_h1", "mover", "era", "adj") and not c.endswith("_n")]
	p["adj"] = p.raw - p[ctx].sum(axis=1); p["adj_n"] = p.raw_n - p[[c + "_n" for c in ctx]].sum(axis=1)
	for era in ("fit", "test", "all"):
		q = p if era == "all" else p[p.era == era]
		q = q.reset_index(drop=True)
		u, inv = np.unique(q.player.to_numpy(), return_inverse=True)
		for ser in ("raw", "adj"):
			base = stats(q, ser, np.ones(len(q)))
			bs = []
			for _ in range(400):
				w = np.bincount(RNG.integers(0, len(u), len(u)), minlength=len(u))[inv].astype(float)
				bs.append(stats(q, ser, w)["comp_share"])
			bs = np.array(bs)
			rows.append(dict(who=who, comp=comp, era=era, series=ser, **{k: round(v, 4) for k, v in base.items()},
							 cs_lo=round(np.nanpercentile(bs, 5), 3), cs_hi=round(np.nanpercentile(bs, 95), 3)))
t = pd.DataFrame(rows)
t.to_csv(HERE / "results/pr1_composition.csv", index=False)
pd.set_option("display.width", 250, "display.max_rows", 200)
print(t.to_string())
