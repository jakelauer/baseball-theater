"""Independent re-run of roster-change R1 (level design) and a conservation identity check.

Run from the worktree root:  python3 -I poc/value-discovery/agents/adv-roster/r1_replicate.py

Written from the RESULT.md description, not by executing roster-change's lib.py / run_wins.py.
Input: roster-change's per (season, team, player) credit table scratch/ps_full.parquet (built with
the prior study's code; read-only here) and its team targets tg_full.parquet. Ballasts are taken
from roster-change's r1__summary.json so the regressions are like-for-like.

Outputs (stdout + results/r1_replicate.json): stayers/arrivals slopes, partial R^2 of arrivals,
smear-minus-ours, FanGraphs-design encompassing coefficient, plus the phi conservation identity.
"""
from __future__ import annotations

import json
import os
import pathlib

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = pathlib.Path.cwd()
RC = ROOT / "poc/value-discovery/agents/roster-change"
HERE = ROOT / "poc/value-discovery/agents/adv-roster"
(HERE / "results").mkdir(exist_ok=True)
FR = {"MON": "WAS", "FLO": "MIA", "OAK": "ATH"}
NB = 2000

COLS = ["season", "team", "player", "pa", "outs", "war_pos_seq", "war_pit_seq", "war_pos_lw", "war_pit_fip",
	"off_lw", "tz_adj", "slack_seq", "cat_raa", "posadj", "lw_def_raa", "ded_seq", "kappa", "rpw", "rep_pos", "rep_pit",
	"t_res", "t_tz", "bip_on_range", "t_bipon", "bip", "t_bip"]


def conservation(ps: pd.DataFrame) -> dict:
	"""Fielders' phi-share must equal what pitchers lose, team by team (no double count)."""
	g = ps.groupby(["season", "team"])
	fld_gain = g.apply(lambda d: (d.tz_adj + d.slack_seq).sum())
	pit_loss = g.ded_seq.sum()
	tres = g.t_res.first()
	return {"max |sum(tz_adj+slack) - t_res| (runs per team-season)": float((fld_gain - tres).abs().max()),
		"max |sum(ded_seq) - t_res|": float((pit_loss - tres).abs().max()),
		"mean |t_res|": float(tres.abs().mean())}


def main() -> None:
	ps = pd.read_parquet(RC / "scratch/ps_full.parquet", columns=COLS)
	tg = pd.read_parquet(RC / "scratch/tg_full.parquet", columns=["season", "team", "g", "w_neutral"])
	ps["fr"], tg["fr"] = ps.team.replace(FR), tg.team.replace(FR)
	out = {"conservation": conservation(ps)}
	g = tg.set_index(["season", "fr"]).g
	y = tg.set_index(["season", "fr"]).w_neutral
	# smear: team-season average credit per PT, given to every player on that team-season row
	grp = ps.groupby(["season", "team"])
	ps["sm_pos"] = ps.pa * grp.war_pos_seq.transform("sum") / grp.pa.transform("sum")
	ps["sm_pit"] = ps.outs * grp.war_pit_seq.transform("sum") / grp.outs.transform("sum").replace(0, np.nan)
	ps["sm_pit"] = ps.sm_pit.fillna(0.0)
	ball = json.loads((RC / "results/r1__summary.json").read_text())["ballasts"]
	systems = {"ours": ("war_pos_seq", "war_pit_seq", ball["ours: sequencing-neutral (phi 0.465)"]),
		"fgd": ("war_pos_lw", "war_pit_fip", ball["FanGraphs-design replica"]),
		"smear": ("sm_pos", "sm_pit", ball["NEGATIVE CONTROL: team smear"])}
	# source = season y-1 aggregated over teams; destination rows per (y, franchise, player)
	src = ps.groupby(["season", "player"])[["pa", "outs"] + [c for s in systems.values() for c in s[:2]]].sum()
	src_team = set(zip(ps.season, ps.fr, ps.player))
	dst = ps.groupby(["season", "fr", "player"], as_index=False)[["pa", "outs"]].sum()
	dst = dst[dst.season >= 1999].copy()
	key_prev = pd.MultiIndex.from_arrays([dst.season - 1, dst.player])
	has_prev = key_prev.isin(src.index)
	stay = np.array([(s - 1, f, p) in src_team for s, f, p in zip(dst.season, dst.fr, dst.player)])
	dst["cat"] = np.where(stay, "stay", np.where(has_prev, "arr", "nop"))
	sc = (162 / g.reindex(pd.MultiIndex.from_frame(dst[["season", "fr"]]))).to_numpy()
	idx = g[g.index.get_level_values(0) >= 1999].index
	feats = {}
	for name, (cp, cq, (kp, kq)) in systems.items():
		for kk, (kp2, kq2) in (("own", (kp, kq)), ("refk", tuple(ball["ours: sequencing-neutral (phi 0.465)"]))):
			r_pos = (src[cp] / (src.pa + kp2)).reindex(key_prev).fillna(0).to_numpy()
			r_pit = (src[cq] / (src.outs + kq2)).reindex(key_prev).fillna(0).to_numpy()
			v = (r_pos * dst.pa.to_numpy() + r_pit * dst.outs.to_numpy()) * sc
			for c in ("stay", "arr"):
				m = (dst.cat == c).to_numpy()
				feats[(name, kk, c)] = pd.Series(v[m]).groupby([dst.season.to_numpy()[m], dst.fr.to_numpy()[m]]).sum().reindex(idx).fillna(0)
	ctrl = {}
	for c in ("arr", "nop"):
		m = (dst.cat == c).to_numpy()
		for col in ("pa", "outs"):
			ctrl[f"{c}_{col}"] = pd.Series(dst[col].to_numpy()[m] * sc[m]).groupby([dst.season.to_numpy()[m], dst.fr.to_numpy()[m]]).sum().reindex(idx).fillna(0)
	ctrl = pd.DataFrame(ctrl)
	dm = lambda s: s - s.groupby(level=0).transform("mean")
	Y = dm(y.reindex(idx)).to_numpy()
	C = dm(ctrl).to_numpy()
	yrs = idx.get_level_values(0).to_numpy()
	test = (yrs >= 2015) & ~np.isin(yrs, (2020, 2021))
	allr = ~np.isin(yrs, (2020, 2021))
	out["n"] = {"test": int(test.sum()), "all": int(allr.sum())}

	def fit(X, yy):
		A = np.column_stack([np.ones(len(yy)), X])
		b = np.linalg.lstsq(A, yy, rcond=None)[0]
		return b, ((yy - A @ b) ** 2).sum()

	def pr2(X, yy, j):
		b, s1 = fit(X, yy)
		_, s0 = fit(np.delete(X, j, axis=1), yy)
		return b[1:], 1 - s1 / s0

	rng = np.random.default_rng(7)
	res = {}
	for lab, sel in (("test", test), ("all", allr)):
		n = sel.sum()
		bidx = rng.integers(0, n, (NB, n))
		Xs = {nm: np.column_stack([dm(feats[(nm, "own", "stay")]).to_numpy(), dm(feats[(nm, "own", "arr")]).to_numpy(), C])[sel] for nm in systems}
		Ys = Y[sel]
		for nm, X in Xs.items():
			b, r2 = pr2(X, Ys, 1)
			bs = np.array([np.r_[(q := pr2(X[i], Ys[i], 1))[0][:2], q[1]] for i in bidx])
			res[(lab, nm)] = (b, r2, bs)
			out[f"{lab}:{nm}"] = {"stay": [round(b[0], 3)] + list(np.percentile(bs[:, 0], [2.5, 97.5]).round(3)),
				"arr": [round(b[1], 3)] + list(np.percentile(bs[:, 1], [2.5, 97.5]).round(3)),
				"partial_r2_arr": [round(r2, 4)] + list(np.percentile(bs[:, 2], [2.5, 97.5]).round(4))}
		d = res[(lab, "smear")][2][:, 2] - res[(lab, "ours")][2][:, 2]
		out[f"{lab}:smear_minus_ours_pr2"] = [round(res[(lab, "smear")][1] - res[(lab, "ours")][1], 4)] + list(np.percentile(d, [2.5, 97.5]).round(4))
		# encompassing: ours at ours' ballast + (fgd - ours) arrivals and stayers differences at ours' ballast
		diff_a = dm(feats[("fgd", "refk", "arr")] - feats[("ours", "refk", "arr")]).to_numpy()[sel]
		diff_s = dm(feats[("fgd", "refk", "stay")] - feats[("ours", "refk", "stay")]).to_numpy()[sel]
		Z = np.column_stack([Xs["ours"], diff_a, diff_s])
		j = Xs["ours"].shape[1]
		bz, _ = fit(Z, Ys)
		bzs = np.array([fit(Z[i], Ys[i])[0][j + 1] for i in bidx])
		out[f"{lab}:encompass_fgd_arr"] = [round(bz[j + 1], 3)] + list(np.percentile(bzs, [2.5, 97.5]).round(3))
		out[f"{lab}:sd_fgd_minus_ours_arr"] = round(float(diff_a.std()), 3)
		# franchise-clustered bootstrap (a club's seasons share players and front offices)
		frs = idx.get_level_values(1).to_numpy()[sel]
		uf = np.unique(frs)
		members = [np.flatnonzero(frs == f) for f in uf]
		cr = np.random.default_rng(8)
		ce, cs = [], []
		for _ in range(NB):
			i = np.concatenate([members[k] for k in cr.integers(0, len(uf), len(uf))])
			ce.append(fit(Z[i], Ys[i])[0][j + 1])
			cs.append(pr2(Xs["smear"][i], Ys[i], 1)[1] - pr2(Xs["ours"][i], Ys[i], 1)[1])
		out[f"{lab}:encompass_fgd_arr_cluster_ci"] = list(np.percentile(ce, [2.5, 97.5]).round(3))
		out[f"{lab}:smear_minus_ours_pr2_cluster_ci"] = list(np.percentile(cs, [2.5, 97.5]).round(4))
	(HERE / "results/r1_replicate.json").write_text(json.dumps(out, indent="\t", default=float) + "\n")
	print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
	main()
