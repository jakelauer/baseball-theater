"""adv-era, part 1: independent rebuild of era-check's on-deck numbers for 2022-2025 (universal DH).
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/adv-era/re_ondeck.py
Written without running or copying era-check's code. Differences in definition are deliberate (they test robustness):
  * my own half-inning keys, run table (complete three-out half innings only) and runs-to-end;
  * next hitter = the ACTUAL next batter of that team in that game (pinch hitters included), and the hitter after him likewise;
    the nominal lineup-card next hitter (od_id, a data column of r3-test-choices' slim tables) is used as a second version;
  * hitter quality = his PRIOR-season mean RE24 per PA (my table; intentional walks and sacrifice bunts out),
    shrunk with K = 200 PA toward that season's mean, minus that mean; no prior season -> 0 plus an indicator control.
Input (read-only): poc/value-discovery/agents/r3-test-choices/scratch/plays_<year>.parquet. Seed 7."""
import json
import numpy as np, pandas as pd

SRC = "poc/value-discovery/agents/r3-test-choices/scratch"
OUT = "poc/value-discovery/agents/adv-era/results"
K = 200.0
rng = np.random.default_rng(7)
COLS = ["gid", "inning", "top_bot", "batteam", "batter", "bat_f", "lp", "pa", "iw", "sh", "runs", "outs_pre", "outs_post",
	"br1_pre", "br2_pre", "br3_pre", "br1_post", "br2_post", "br3_post", "score_v", "score_h", "od_id"]


def season(y):
	d = pd.read_parquet(f"{SRC}/plays_{y}.parquet", columns=COLS)
	d["iw"] = d.iw.fillna(0).astype(int); d["sh"] = d.sh.fillna(0).astype(int); d["pa"] = d.pa.fillna(0).astype(int)
	half = d.gid.astype(str) + "|" + d.inning.astype(str) + "|" + d.top_bot.astype(str)
	d["h"] = pd.factorize(half)[0]
	# runs from the start of this row to the end of the half inning (reverse cumulative sum within the half)
	d["r2e"] = d.runs[::-1].groupby(d.h[::-1]).cumsum()[::-1]
	bases = lambda a, b, c: d[a].notna().astype(int) + 2 * d[b].notna().astype(int) + 4 * d[c].notna().astype(int)
	d["st0"] = d.outs_pre.astype(int) * 8 + bases("br1_pre", "br2_pre", "br3_pre")
	d["st1"] = np.where(d.outs_post >= 3, 24, d.outs_post.clip(upper=2).astype(int) * 8 + bases("br1_post", "br2_post", "br3_post"))
	complete = d.groupby("h").outs_post.transform("max") >= 3
	re = d[complete].groupby("st0").r2e.mean().reindex(range(25)).fillna(0.0).to_numpy().copy(); re[24] = 0.0
	d["v"] = d.runs + re[d.st1] - re[d.st0]                       # RE24 of the row
	d["season"] = y
	return d, re


def prior_quality(D):
	"""Per (season, batter): prior-season shrunk mean RE24 per PA, relative to the prior season's mean."""
	P = D[(D.pa == 1) & (D.iw == 0) & (D.sh == 0)]
	s = P.groupby(["season", "batter"]).v.agg(["sum", "count"]).reset_index()
	lg = P.groupby("season").v.mean()
	s["q"] = (s["sum"] + K * s.season.map(lg)) / (s["count"] + K) - s.season.map(lg)
	s["season"] = s.season + 1
	return s.set_index(["season", "batter"]).q


def boot_ols(y, X, cl, B=200):
	"""OLS of y on X (columns already demeaned); returns coef 0 and a cluster-bootstrap 95% interval."""
	k = pd.factorize(cl)[0]; nk = k.max() + 1; p = X.shape[1]
	XX = np.zeros((nk, p, p)); XY = np.zeros((nk, p))
	for a in range(p):
		XY[:, a] = np.bincount(k, X[:, a] * y, nk)
		for b in range(a, p):
			XX[:, a, b] = XX[:, b, a] = np.bincount(k, X[:, a] * X[:, b], nk)
	sol = lambda w: np.linalg.solve(np.tensordot(w, XX, 1), np.tensordot(w, XY, 1))
	b0 = sol(np.ones(nk))
	bs = np.array([sol(np.bincount(rng.integers(0, nk, nk), minlength=nk).astype(float)) for _ in range(B)])
	return b0, bs


def dm(v, keys):
	s = pd.Series(v)
	return (s - s.groupby(keys).transform("mean")).to_numpy()


frames, sizes = [], {}
for y in range(2021, 2026):
	d, re = season(y)
	frames.append(d)
	print(y, len(d), "RE(0 outs, empty)", round(re[0], 3), flush=True)
D = pd.concat(frames, ignore_index=True); del frames
Q = prior_quality(D)

P = D[D.pa == 1].copy()
P["ri"] = np.flatnonzero(D.pa.to_numpy() == 1)
# actual next batter and the one after, same team, same game
tg = P.gid.astype(str) + P.batteam.astype(str)
P["nx1"] = P.batter.groupby(tg).shift(-1); P["nx2"] = P.batter.groupby(tg).shift(-2)
P["nx1_bf"] = P.bat_f.groupby(tg).shift(-1)
# the next PA in the same half inning: its row index and the state after it
P["h_next"] = P.h.groupby(P.h).shift(-1)
P["ri_next"] = P.ri.groupby(P.h).shift(-1)
P = P[P.season >= 2022].copy()
r2e = D.r2e.to_numpy(); runs = D.runs.to_numpy(); st1 = D.st1.to_numpy()
re_by = {}
for y in range(2022, 2026):
	dd = D[D.season == y]; comp = dd.groupby("h").outs_post.transform("max") >= 3
	t = dd[comp].groupby("st0").r2e.mean().reindex(range(25)).fillna(0.0).to_numpy().copy(); t[24] = 0; re_by[y] = t
REy = np.vstack([re_by[y] for y in range(2022, 2026)])
yi = (P.season - 2022).to_numpy()
# runs after the batter's PA to the end of the half = r2e(own row) - runs(own row)
after_runs = r2e[P.ri] - runs[P.ri]
P["after"] = after_runs - REy[yi, P.st1.to_numpy()]
# split at the end of the next PA in the half (non-PA rows in between belong to the next PA)
has = P.ri_next.notna().to_numpy()
rn = P.ri_next.fillna(0).astype(int).to_numpy()
runs_after_next = np.where(has, r2e[rn] - runs[rn], 0.0)
st_after_next = np.where(has, st1[rn], 24)
P["later"] = np.where(has, runs_after_next - REy[yi, st_after_next], 0.0)
P["next_own"] = P.after - P.later
qi = lambda col: Q.reindex(pd.MultiIndex.from_arrays([P.season, P[col]])).to_numpy()
for c in ["nx1", "nx2", "od_id", "batter"]:
	q = qi(c); P[f"q_{c}"] = np.nan_to_num(q); P[f"new_{c}"] = np.isnan(q).astype(float)

res = {}
A = P[(P.st1 < 24) & (P.bat_f != 1)].reset_index(drop=True)
sizes["state-left sample PAs"] = int(len(A))
key = A.season.astype(str) + "_" + A.st1.astype(str)
ts = A.season.astype(str) + A.batteam.astype(str)
for ver, c1, c2 in [("actual next batter", "nx1", "nx2"), ("lineup-card next hitter (od_id)", "od_id", "nx2")]:
	sd = float(A[f"q_{c1}"][A[f"new_{c1}"] == 0].std())
	x = dm(A[f"q_{c1}"].to_numpy(), key); n1 = dm(A[f"new_{c1}"].to_numpy(), key)
	x2 = dm(A[f"q_{c2}"].to_numpy(), key); n2 = dm(A[f"new_{c2}"].to_numpy(), key)
	r = {"sd of quality (runs/PA), hitters with a prior season": round(sd, 4), "share with no prior season": round(float(A[f"new_{c1}"].mean()), 3)}
	for yv in ["after", "next_own", "later"]:
		yy = dm(A[yv].to_numpy(), key)
		b0, bs = boot_ols(yy, np.column_stack([x, n1]), ts)
		r[f"{yv} per +1 SD"] = [round(b0[0] * sd, 4), round(float(np.percentile(bs[:, 0], 2.5) * sd), 4), round(float(np.percentile(bs[:, 0], 97.5) * sd), 4)]
	yy = dm(A["later"].to_numpy(), key)
	b0, bs = boot_ols(yy, np.column_stack([x, n1, x2, n2]), ts)
	r["later per +1 SD, hitter after next controlled"] = [round(b0[0] * sd, 4), round(float(np.percentile(bs[:, 0], 2.5) * sd), 4), round(float(np.percentile(bs[:, 0], 97.5) * sd), 4)]
	r["later: coefficient on hitter after next, per +1 SD of his quality"] = round(b0[2] * sd, 4)
	# weakest decile of quality among hitters with a prior
	ok = A[f"new_{c1}"].to_numpy() == 0
	qv = A[f"q_{c1}"].to_numpy()
	cut = np.quantile(qv[ok], 0.1)
	low = ok & (qv <= cut)
	for yv in ["after", "next_own", "later"]:
		yy = dm(A[yv].to_numpy(), key)
		k = pd.factorize(ts)[0]; nk = k.max() + 1
		s1 = np.bincount(k[low], yy[low], nk); c1_ = np.bincount(k[low], None, nk)
		bs = [s1[i].sum() / c1_[i].sum() for i in (rng.integers(0, nk, nk) for _ in range(200))]
		r[f"weakest decile, {yv} (state-demeaned)"] = [round(float(yy[low].mean()), 4), round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]
	res[ver] = r
	print(ver, json.dumps(r), flush=True)
sizes["actual next batter differs from lineup-card hitter (share)"] = round(float((A.nx1 != A.od_id).mean()), 3)

# ---- intentional walks, same hitter (batter-season fixed effects), first base open and a runner on 2B and/or 3B
b = P.st0.to_numpy() % 8; o = P.st0.to_numpy() // 8
I = P[np.isin(b, [2, 4, 6]) & (P.bat_f != 1)].reset_index(drop=True)
b = I.st0.to_numpy() % 8; o = I.st0.to_numpy() // 8
diff = np.where(I.top_bot == 0, I.score_v - I.score_h, I.score_h - I.score_v)
fe = I.season.astype(str) + I.batter.astype(str)
ctl = [((b == bb) & (o == oo)).astype(float) for bb in (2, 4, 6) for oo in (0, 1, 2) if (bb, oo) != (2, 0)]
late = (I.inning >= 7).to_numpy().astype(float)
ctl += [late, late * (np.abs(diff) <= 1), (diff >= 3).astype(float), (diff <= -3).astype(float)]
slot = [(I.lp == s).to_numpy().astype(float) for s in range(2, 10)]
W = {"PAs": int(len(I)), "batter-seasons": int(fe.nunique()), "IBB per 100": round(float(I.iw.mean() * 100), 3)}
yy = dm(I.iw.to_numpy().astype(float), fe)
for ver, c in [("lineup-card next hitter", "od_id"), ("actual next batter", "nx1")]:
	sd = float(I[f"q_{c}"][I[f"new_{c}"] == 0].std())
	for nm, extra in [("base controls", []), ("plus batting-slot dummies", slot)]:
		X = np.column_stack([dm(v, fe) for v in [I[f"q_{c}"].to_numpy(), I[f"new_{c}"].to_numpy()] + ctl + extra])
		b0, bs = boot_ols(yy, X, I.batter, B=200)
		W[f"{ver}, {nm}: IBB per 100 PA per -1 SD"] = [round(-b0[0] * sd * 100, 3), round(float(np.percentile(-bs[:, 0] * sd * 100, 2.5)), 3), round(float(np.percentile(-bs[:, 0] * sd * 100, 97.5)), 3)]
		print(ver, nm, W[f"{ver}, {nm}: IBB per 100 PA per -1 SD"], flush=True)
res["intentional walks 2022-2025"] = W
res["sizes"] = sizes
json.dump(res, open(f"{OUT}/re_ondeck.json", "w"), indent=1)
print(json.dumps(res, indent=1))
