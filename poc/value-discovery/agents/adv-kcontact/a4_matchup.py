"""adv-kcontact matchup rebuild with rates from OTHER SEASONS (removes shared-season leakage).

For each batter (pitcher) in season y, his K tendency = log of (his K / league-expected K) summed over the
seasons y-1 and y+1 inside the SAME era block (fit 1998-2014; test 2015-2025 ex 2020), so no fit/test mixing.
Quality = his run value per PA minus league, same seasons. Both need 200+ PA in those seasons.
Model (OLS, run value per PA): rv = a + bq + pq + zb + zp + zb*zp + (bq*pq). zb, zp standardised with fit SDs.
Logit for P(K): logit = a + lb + lp + lb*lp (Newton). Bootstrap: 60 resamples of dates.
Sample: non-pitcher batters, no IBB, no bunts, ex 2020.
Run from the worktree root: nice -n 19 python3 -I poc/value-discovery/agents/adv-kcontact/a4_matchup.py
"""
import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
rng = np.random.default_rng(13)
NB = 60
FIT = list(range(1998, 2015))
TEST = [y for y in range(2015, 2026) if y != 2020]


def neighbours(y):
	blk = FIT if y in FIT else TEST
	i = blk.index(y)
	return [blk[j] for j in (i - 1, i + 1) if 0 <= j < len(blk)]


def irls(X, y, w=None, it=7):
	b = np.zeros(X.shape[1])
	b[0] = np.log(y.mean() / (1 - y.mean()))
	w = np.ones(len(y)) if w is None else w
	for _ in range(it):
		p = 1 / (1 + np.exp(-(X @ b)))
		H = (X * (p * (1 - p) * w)[:, None]).T @ X
		b = b + np.linalg.solve(H, X.T @ ((y - p) * w))
	return b


def wols(X, y, w):
	Xw = X * w[:, None]
	return np.linalg.solve(Xw.T @ X, Xw.T @ y)


def main():
	cols = ["season", "date", "batter", "pitcher", "bat_f", "cls", "rv", "iw"]
	d = pd.concat([pd.read_parquet(SCR / f"pa_{y}.parquet", columns=cols) for y in FIT + TEST], ignore_index=True)
	d = d[(d.bat_f != 1) & (d.iw == 0) & (d.cls != "BU")].reset_index(drop=True)
	d["k"] = (d.cls == "K").astype(float)
	lg = d.groupby("season").agg(lk=("k", "mean"), lr=("rv", "mean"))
	d = d.join(lg, on="season")
	for who in ("batter", "pitcher"):
		s = d.groupby(["season", who]).agg(n=("k", "size"), k=("k", "sum"), ek=("lk", "sum"), rv=("rv", "sum"), er=("lr", "sum")).reset_index()
		rows = []
		for y in FIT + TEST:
			nb = s[s.season.isin(neighbours(y))].groupby(who)[["n", "k", "ek", "rv", "er"]].sum()
			nb = nb[nb.n >= 200]
			rows.append(pd.DataFrame({"season": y, who: nb.index, who[0] + "lk": np.log((nb.k + 0.5) / (nb.ek + 0.5)).to_numpy(), who[0] + "q": ((nb.rv - nb.er) / nb.n).to_numpy()}))
		d = d.merge(pd.concat(rows), on=["season", who], how="inner")
	fit = d.season <= 2014
	sb, sp = d.blk[fit].std(), d.plk[fit].std()
	d["zb"], d["zp"] = d.blk / sb, d.plk / sp
	lgl = np.log(d.lk / (1 - d.lk))
	XA = np.column_stack([np.ones(len(d)), lgl - lgl.mean(), d.blk, d.plk, d.blk * d.plk])
	XB = np.column_stack([np.ones(len(d)), d.bq, d.pq, d.zb, d.zp, d.zb * d.zp, d.bq * d.pq * 1000])
	nmB = ["const", "batter quality", "pitcher quality", "batter K /SD", "pitcher K /SD", "KxK runs per PA per SDxSD", "quality x quality (x1000)"]
	y, v = d.k.to_numpy(), d.rv.to_numpy()
	dt, _ = pd.factorize(d.date)
	out = {"sd_logratio_fit": {"batter": round(float(sb), 3), "pitcher": round(float(sp), 3)}}
	for era, m in (("fit 1998-2014", fit.to_numpy()), ("test 2015-2025", ~fit.to_numpy()), ("2023-2025", (d.season >= 2023).to_numpy())):
		Xa, Xb, ya, va = XA[m], XB[m], y[m], v[m]
		ud, inv = np.unique(dt[m], return_inverse=True)
		ba, bb = irls(Xa, ya), wols(Xb, va, np.ones(len(va)))
		bsa, bsb = [], []
		for _ in range(NB):
			w = np.bincount(rng.integers(0, len(ud), len(ud)), minlength=len(ud)).astype(float)[inv]
			bsa.append(irls(Xa, ya, w, it=5))
			bsb.append(wols(Xb, va, w))
		bsa, bsb = np.array(bsa), np.array(bsb)
		q = lambda a: [round(float(np.percentile(a, 2.5)), 5), round(float(np.percentile(a, 97.5)), 5)]
		out[era] = {"n_pa": int(m.sum()),
			"logit_K": {n: [round(float(ba[i]), 4)] + q(bsa[:, i]) for i, n in enumerate(["const", "league", "batter", "pitcher", "batter x pitcher"])},
			"run_value": {n: [round(float(bb[i]), 5)] + q(bsb[:, i]) for i, n in enumerate(nmB)}}
		print(era, json.dumps(out[era]), flush=True)
	(HERE / "results" / "a4_matchup.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
