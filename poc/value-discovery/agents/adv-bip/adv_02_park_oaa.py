"""Park effects inside the "fielder play" piece, and whether park-adjusting it changes the OAA check.

Uses adv_01_rebuild's own join and binned out model (EV, LA, spray, side; cross-fitted).
Park effect per ball = the RF rate of VISITING defences in that park (so the home team's own
fielders do not define their park), shrunk by its chance variance. Each team's RF is then
adjusted by the park rate on its home balls (visitors' balls there too, but here we only adjust
the team being rated, i.e. its home balls at home and its road balls at each road park).

Run: python3 poc/value-discovery/agents/adv-bip/adv_02_park_oaa.py [2025]
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import adv_01_rebuild as A  # noqa: E402


def corr(a, b):
	return float(np.corrcoef(np.asarray(a, float), np.asarray(b, float))[0, 1])


def slope(y, x):
	return float(np.cov(x, y)[0, 1] / np.var(x, ddof=1))


def main(tag: str) -> None:
	season = int(tag)
	b = A.join(tag)
	rng = np.random.default_rng(A.SEED)
	games = b.gid.unique()
	gf = pd.Series(rng.integers(0, A.NFOLD, len(games)), index=games)
	pc = A.pieces(b, "evla3_sp15", b.gid.map(gf).to_numpy())
	b["RF"] = pc["RF"]
	b["ch"] = pc["p"] * (1 - pc["p"]) * pc["delta"] ** 2
	home_of = b.groupby("site").pitteam.agg(lambda x: x.mode().iloc[0])
	b["home"] = b.pitteam == b.site.map(home_of)
	vis = b[~b.home]
	pk = vis.groupby("site").agg(RF=("RF", "sum"), ch=("ch", "sum"), n=("RF", "size"))
	rate = pk.RF / pk.n
	chv = pk.ch / pk.n ** 2
	tau2 = max(rate[pk.n >= 1000].var() - chv[pk.n >= 1000].mean(), 0.0)
	shrunk = rate * tau2 / (tau2 + chv)  # empirical-Bayes park rate per ball
	b["park_rate"] = b.site.map(shrunk).fillna(0.0)
	out = {"parks": {k: round(float(v), 4) for k, v in shrunk[pk.n >= 1000].sort_values().items()}, "tau_per_ball": float(np.sqrt(tau2))}
	print("park RF rate per ball (visiting defences, shrunk; + = defences look good there):")
	print(shrunk[pk.n >= 1000].sort_values().round(4).to_string())
	b["RF_adj"] = b.RF - b.park_rate
	T = b.groupby("pitteam").agg(RF=("RF", "sum"), RF_adj=("RF_adj", "sum"), park=("park_rate", "sum"))
	out["team SD RF"] = float(T.RF.std())
	out["team SD RF park-adjusted"] = float(T.RF_adj.std())
	out["team SD of park part"] = float(T.park.std())
	# team OAA runs, split across a player's stints by in-park balls on the field at positions 3-9
	reg = A.reg_map()
	inv = pd.Series(reg.index, index=reg.values)
	inv = inv[~inv.index.duplicated()]
	on = pd.concat([pd.DataFrame({"team": b.pitteam, "player": b[f"f{j}"]}) for j in range(3, 10)])
	stint = on.groupby(["player", "team"]).size().rename("n").reset_index()
	stint["share"] = stint.n / stint.groupby("player").n.transform("sum")
	stint["mlbam"] = stint.player.map(inv)
	oaa = pd.read_csv(A.WARDATA / f"savant/oaa_{season}.csv", encoding="utf-8-sig")[["player_id", "fielding_runs_prevented"]]
	stint = stint.merge(oaa, left_on="mlbam", right_on="player_id", how="left")
	out["oaa_rows"] = int(len(oaa))
	out["oaa_rows_matched_to_a_fielder"] = int(oaa.player_id.isin(stint.mlbam).sum())
	stint["oaa"] = stint.fielding_runs_prevented.fillna(0.0) * stint.share
	T["oaa"] = stint.groupby("team").oaa.sum()
	n = len(T)
	for c in ("RF", "RF_adj", "park"):
		x = T[c].to_numpy()
		y = T.oaa.to_numpy()
		bs = []
		for _ in range(2000):
			i = rng.integers(0, n, n)
			bs.append(corr(x[i], y[i]))
		out[f"corr({c}, team OAA)"] = [round(corr(x, y), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
		out[f"slope({c} on team OAA)"] = round(slope(x, y), 3)
	out["team SD OAA runs"] = float(T.oaa.std())
	print(json.dumps(out, indent=1))
	(A.RES / f"adv_park_oaa_{tag}.json").write_text(json.dumps(out, indent="\t") + "\n")


if __name__ == "__main__":
	main(sys.argv[1] if len(sys.argv) > 1 else "2025")
