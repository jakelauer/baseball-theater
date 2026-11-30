"""adv-era, part 3: per-season pitch-drain slope (is the 2023 step the pitch clock or a trend?) and intentional-walk volume and gift by era.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/adv-era/re_extra.py
Independent code; input r3-test-choices' slim Retrosheet tables (read-only). Seed 13."""
import json, re
import numpy as np, pandas as pd

SRC = "poc/value-discovery/agents/r3-test-choices/scratch"
OUT = "poc/value-discovery/agents/adv-era/results"
rng = np.random.default_rng(13)
PITCH = r"[BCFHIKLMOPQRSTUXY]"
res = {"pitch drain slope by season (BF per extra pitch in first nine batters, within pitcher-season)": {}, "intentional walks by season": {}}
for y in range(1998, 2026):
	d = pd.read_parquet(f"{SRC}/plays_{y}.parquet", columns=["gid", "inning", "top_bot", "batteam", "pitteam", "pitcher", "pa", "iw", "pitches", "runs", "outs_pre", "outs_post",
		"br1_pre", "br2_pre", "br3_pre", "br1_post", "br2_post", "br3_post"])
	d["pa"] = d.pa.fillna(0).astype(int); d["iw"] = d.iw.fillna(0).astype(int)
	P = d[d.pa == 1]
	st = P.groupby(["gid", "pitteam"]).pitcher.transform("first")
	S = P[P.pitcher == st].copy()
	s_ = S.pitches.fillna("?")
	S["np"] = s_.str.count(PITCH); S["bad"] = s_.str.contains(r"[?U]") | (S.np == 0)
	S["k"] = S.groupby(["gid", "pitteam"]).cumcount()
	a = S.groupby(["gid", "pitteam"]).agg(pitcher=("pitcher", "first"), bf=("k", "size"), bad=("bad", "max"))
	a["p9"] = S[S.k < 9].groupby(["gid", "pitteam"]).np.sum()
	a = a[(a.bf >= 9) & ~a.bad]
	if len(a) > 500:
		yy = (a.bf - a.groupby("pitcher").bf.transform("mean")).to_numpy(float); xx = (a.p9 - a.groupby("pitcher").p9.transform("mean")).to_numpy(float)
		res["pitch drain slope by season (BF per extra pitch in first nine batters, within pitcher-season)"][y] = {"starts": int(len(a)), "share of starts usable": round(len(a) / S.groupby(["gid", "pitteam"]).ngroups, 3),
			"slope": round(float((xx * yy).sum() / (xx * xx).sum()), 4), "mean BF": round(float(a.bf.mean()), 2), "mean p9": round(float(a.p9.mean()), 1)}
	# intentional walks: per team-game, and gift over a pitched-to PA in the same state (own season run table)
	d["h"] = pd.factorize(d.gid.astype(str) + d.inning.astype(str) + d.top_bot.astype(str))[0]
	d["r2e"] = d.runs[::-1].groupby(d.h[::-1]).cumsum()[::-1]
	b0 = d.br1_pre.notna().astype(int) + 2 * d.br2_pre.notna().astype(int) + 4 * d.br3_pre.notna().astype(int)
	b1 = d.br1_post.notna().astype(int) + 2 * d.br2_post.notna().astype(int) + 4 * d.br3_post.notna().astype(int)
	d["s0"] = d.outs_pre.astype(int) * 8 + b0; d["s1"] = np.where(d.outs_post >= 3, 24, d.outs_post.clip(upper=2).astype(int) * 8 + b1)
	comp = d.groupby("h").outs_post.transform("max") >= 3
	RE = d[comp].groupby("s0").r2e.mean().reindex(range(25)).fillna(0).to_numpy().copy(); RE[24] = 0
	d["v"] = d.runs + RE[d.s1] - RE[d.s0]
	P = d[d.pa == 1]
	pv = P[P.iw == 0].groupby("s0").v.mean()
	I = P[P.iw == 1]
	tg = d.groupby(["gid", "batteam"]).ngroups
	res["intentional walks by season"][y] = {"per team-game": round(len(I) / tg, 3), "gift per IBB": round(float((I.v - I.s0.map(pv)).mean()), 3), "gift runs per team per 162": round(float((I.v - I.s0.map(pv)).sum() / tg * 162), 2)}
	print(y, flush=True)
json.dump(res, open(f"{OUT}/re_extra.json", "w"), indent=1)
for k, v in res.items():
	print(k)
	for y, r in v.items(): print(" ", y, r)
