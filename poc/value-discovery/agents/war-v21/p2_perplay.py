"""WAR v2.1, stage 2 (correction 2, Statcast seasons): the per-play batter/runner rule.

adv-follow's rule [read: agents/adv-follow/RESULT.md, worry 1b]: on a batted ball with runners on,
the batter gets what his measured ball and his own speed predict of the advancement leftover;
the runners on base get the rest. My implementation (binned, not adv-follow's 40-neighbour code):

  ball part   cross-fitted mean leftover of balls in the same cell, from the OTHER game folds
              (play-validate-bip's five folds, carried on war-v2's stage table): cell = event
              class x bases occupied x two outs x exit velocity (15 mph) x launch angle (15 deg) x
              direction (30 deg, field direction, not mirrored: which field the ball went to
              matters for a throw). Shrunk toward the (event, bases, two outs) mean with k = 50.
  speed part  the remainder regressed on the batter's sprint speed (season board), slope from
              the other folds; zero when he has no sprint speed.
  bat_pp      ball part + speed part. Runners get leftover - bat_pp, shared as v2 shares it.

Only the advancement piece (`adv`, the leftover beyond the double-play part, on plate
appearances with runners on) is split this way; plays with no Statcast ball fall back to the
fixed share in build. Conserving per play by construction (batter + runners = leftover).

Run from the worktree root (before p1_plays.py):
  nice -n 19 python3 -I poc/value-discovery/agents/war-v21/p2_perplay.py
Writes scratch/pp_<season>.parquet (row, bat_pp) and results/perplay.json.
"""
from __future__ import annotations

import glob
import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import p1_plays as p1  # noqa: E402

V2S = HERE.parent / "war-v2" / "scratch"
K = 50.0
BINS = (15, 15, 30)  # exit velocity mph, launch angle deg, direction deg: best cross-fitted R2 of six settings tried on 2025 (tune_pp.py)


def register() -> pd.Series:
	reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(p1.WAR / "register" / "people-*.csv")))])
	return reg.dropna().drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro


def main() -> None:
	t = p1.credit.pooled_tables(p1.YEARS)
	dpt = p1.s1_extras.dp_table()
	reg = register()
	out = {}
	for y in p1.SC_YEARS:
		d = p1.plays(y, t, dpt)
		d["row"] = np.arange(len(d))
		st = pd.read_parquet(V2S / f"stages_{y}.parquet", columns=["row", "launch_speed", "launch_angle", "spray", "fold"])
		x = d[d.with_on & (d.bip == 1)][["row", "ev", "outs_pre", "br1_pre", "br2_pre", "br3_pre", "batter", "adv"]].merge(st, on="row", how="inner")
		x = x.dropna(subset=["launch_speed", "launch_angle", "spray"])
		x["bases"] = x.br1_pre.notna().astype(int) + 2 * x.br2_pre.notna().astype(int) + 4 * x.br3_pre.notna().astype(int)
		x["k0"] = x.ev + "|" + x.bases.astype(str) + "|" + (x.outs_pre == 2).astype(str)
		x["k1"] = x.k0 + "|" + (x.launch_speed // BINS[0]).astype(int).astype(str) + "|" + (x.launch_angle // BINS[1]).astype(int).astype(str) + "|" + (x.spray // BINS[2]).astype(int).astype(str)
		s = pd.read_csv(p1.WAR / "savant" / f"sprint_{y}.csv", encoding="utf-8-sig")
		sp = pd.Series(pd.to_numeric(s.sprint_speed, errors="coerce").to_numpy(), index=s.player_id.map(reg)).dropna()
		sp = sp[~sp.index.duplicated()]
		x["sprint"] = x.batter.map(sp)
		ball = np.zeros(len(x))
		speed = np.zeros(len(x))
		for f in sorted(x.fold.unique()):
			tr, te = x[x.fold != f], x.fold.to_numpy() == f
			m0 = tr.groupby("k0").adv.mean()
			g1 = tr.groupby("k1").adv.agg(["sum", "size"])
			xt = x[te]
			b0 = xt.k0.map(m0).fillna(0.0).to_numpy()
			s1, n1 = xt.k1.map(g1["sum"]).fillna(0.0).to_numpy(), xt.k1.map(g1["size"]).fillna(0.0).to_numpy()
			# shrink the cell mean toward the coarse mean: (sum + K * b0) / (n + K)
			ball[te] = (s1 + K * b0) / (n1 + K)
			trb0 = tr.k0.map(m0).to_numpy()
			trs, trn = tr.k1.map(g1["sum"]).to_numpy(), tr.k1.map(g1["size"]).to_numpy()
			trball = (trs - tr.adv.to_numpy() + K * trb0) / (trn - 1 + K)  # leave-one-out inside the training folds
			rem = tr.adv.to_numpy() - trball
			ok = tr.sprint.notna().to_numpy()
			zc = tr.sprint.to_numpy()[ok] - np.nanmean(tr.sprint.to_numpy())
			slope = float((zc * rem[ok]).sum() / (zc * zc).sum())
			zt = xt.sprint.to_numpy() - np.nanmean(tr.sprint.to_numpy())
			speed[te] = np.where(np.isfinite(zt), slope * zt, 0.0)
		x["ball"], x["speed"] = ball, speed
		x["bat_pp"] = ball + speed
		x[["row", "bat_pp"]].to_parquet(p1.SCR / f"pp_{y}.parquet", index=False)
		a = x.adv.to_numpy()
		r2 = 1 - np.var(a - ball) / np.var(a)
		# fixed share that best copies the rule, per player-season (batter view): bat_pp ~ (1 - s) x adv
		pb = x.groupby("batter")[["bat_pp", "adv"]].sum()
		s_copy = 1 - float((pb.bat_pp * pb.adv).sum() / (pb.adv ** 2).sum())
		n_all = int((d.with_on & (d.bip == 1)).sum())
		out[str(y)] = {"balls in play with runners on": n_all, "with a measured ball": int(len(x)), "share of the advancement leftover explained by the measured ball (cross-fitted R2)": round(float(r2), 4),
			"of the remainder, by the batter's own speed": round(float(1 - np.var(a - ball - speed) / np.var(a - ball)), 4),
			"batter part per batter-season, SD (runs)": round(float(pb.bat_pp.std()), 2), "whole leftover on his balls per batter-season, SD (runs)": round(float(pb.adv.std()), 2),
			"fixed runner share that best copies the rule (batter-season level)": round(s_copy, 3)}
		print(y, out[str(y)], flush=True)
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / "results" / "perplay.json").write_text(json.dumps(out, indent="\t") + "\n")


if __name__ == "__main__":
	main()
