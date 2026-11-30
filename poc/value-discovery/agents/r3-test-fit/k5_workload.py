"""K5: workload-based positional adjustment.

v2 pays each fielder a per-out constant by position (C +12.5, SS +7.5, 2B/3B/CF +2.5, LF/RF -7.5, 1B -12.5 runs per
162 games, from war-v2 rows_fld). Those constants sum to zero inside every team-game, so team totals never move.
K5 asks whether the constant should scale with the work the position actually got.

Rule W (league-normalised): new_i = P(p,s) * load_i / L(p,s), with P the league total of positional runs at
  position p in season s and L the league total load there. Keeps each position's league total; moves team totals.
Rule W0 (team re-zeroed): rule W, then the team-game sum of the changes is taken back out of that team's fielders
  in proportion to their outs, so every team total is unchanged (pure redistribution between teammates).
C and 1B stay per out (no meaningful chance load). Pitchers have no positional term in v2.

Load, coarse (1998-2025): infielders (2B, 3B, SS) = ground balls while on the field; outfielders = fly balls and
  line drives in play (home runs out).
Load, Statcast (2023-2025): sum over balls in play while he is at p of P(p fields | cell) x (1 - P(out | cell)),
  cell = exit velocity x launch angle x spray (10 x 10 x 9); P(p fields) from Savant hit_location.
Writes results/k5.json and results/k5_top_bottom_2025.csv (our own stat only).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from lib import AG, FIT, RES, SAVANT, SCR, SEED, WARDATA, ci, register

rng = np.random.default_rng(SEED)
WL_POS = [4, 5, 6, 7, 8, 9]


def coarse_loads():
	"""chances per (gid, team, player, pos) from Retrosheet events."""
	out = []
	for y in range(1998, 2026):
		e = pd.read_parquet(WARDATA / f"events/{y}.parquet", columns=["gid", "pitteam", "pa", "bbt", "ev0", "f4", "f5", "f6", "f7", "f8", "f9"])
		e = e[(e.pa == 1) & (e.ev0 != "SH")]
		g = e[e.bbt == "G"]
		a = e[e.bbt.isin(["F", "L"]) & (e.ev0 != "HR")]
		for pos in WL_POS:
			d = g if pos <= 6 else a
			c = d.groupby(["gid", "pitteam", f"f{pos}"]).size().rename("load").reset_index().rename(columns={"pitteam": "team", f"f{pos}": "player"})
			c["pos"] = pos
			c["season"] = y
			out.append(c)
	return pd.concat(out, ignore_index=True)


def statcast_loads(reg):
	m2r = dict(zip(reg.key_mlbam, reg.key_retro))
	parts = []
	for y in (2023, 2024, 2025):
		cols = ["game_type", "type", "events", "bb_type", "launch_speed", "launch_angle", "hc_x", "hc_y", "hit_location"] + [f"fielder_{p}" for p in WL_POS]
		t = pq.read_table(SAVANT / f"{y}.parquet", columns=cols, filters=[("type", "=", "X")]).to_pandas()
		t = t[(t.game_type == "R") & (t.events != "home_run")].copy()
		t["season"] = y
		parts.append(t)
	S = pd.concat(parts, ignore_index=True)
	S["spray"] = np.degrees(np.arctan2(S.hc_x - 125.42, 198.27 - S.hc_y))
	S = S.dropna(subset=["launch_speed", "launch_angle", "spray"])
	S["out"] = S.events.isin(["field_out", "force_out", "grounded_into_double_play", "double_play", "fielders_choice_out", "triple_play", "sac_fly", "sac_fly_double_play"]).astype(float)
	S["cell"] = (pd.qcut(S.launch_speed, 10, labels=False, duplicates="drop") * 1000 + pd.qcut(S.launch_angle, 10, labels=False, duplicates="drop") * 10
		+ pd.cut(S.spray, [-90, -35, -25, -15, -5, 5, 15, 25, 35, 90], labels=False).fillna(0)).astype(int)
	pout = S.groupby("cell").out.mean()
	hl = S.dropna(subset=["hit_location"])
	share = pd.crosstab(hl.cell, hl.hit_location.astype(int), normalize="index")
	rows = []
	for pos in WL_POS:
		w = S.cell.map(share[pos] if pos in share.columns else 0).fillna(0) * (1 - S.cell.map(pout))
		d = pd.DataFrame({"season": S.season, "mlbam": S[f"fielder_{pos}"], "load_sc": w, "pos": pos})
		rows.append(d.groupby(["season", "mlbam", "pos"]).load_sc.sum().reset_index())
	L = pd.concat(rows)
	L["player"] = L.mlbam.map(m2r)
	return L.dropna(subset=["player"])


def main() -> None:
	reg = register()
	F = pd.read_parquet(AG / "war-v2/scratch/rows_fld.parquet", columns=["season", "gid", "team", "player", "pos", "outs", "pos_adj"])
	F = F[F.pos.between(2, 9)]
	C = coarse_loads()
	F = F.merge(C, on=["season", "gid", "team", "player", "pos"], how="left").fillna({"load": 0.0})
	wl = F.pos.isin(WL_POS)
	P = F.groupby(["season", "pos"]).pos_adj.transform("sum")
	Lt = F.groupby(["season", "pos"]).load.transform("sum")
	F["new_W"] = np.where(wl, P * F.load / Lt, F.pos_adj)
	F["dW"] = F.new_W - F.pos_adj
	# team re-zero within team-game, in proportion to outs
	tg = F.groupby(["gid", "team"])
	F["dW0"] = F.dW - tg.dW.transform("sum") * F.outs / tg.outs.transform("sum")
	out = {"check: v2 positional runs sum to zero per team-game (max |sum|)": float(tg.pos_adj.sum().abs().max())}
	# player-season (per position) changes, full-timers
	ps = F.groupby(["season", "team", "player", "pos"])[["outs", "pos_adj", "load", "dW", "dW0"]].sum().reset_index()
	ft = ps[ps.outs >= 2400]  # about 100 full games
	res = {}
	for pos in WL_POS:
		d = ft[ft.pos == pos]
		res[str(pos)] = {"n fielder-seasons (>=2400 outs)": int(len(d)), "SD dW runs": round(float(d.dW.std()), 2), "SD dW0 runs": round(float(d.dW0.std()), 2),
			"v2 positional runs, mean": round(float(d.pos_adj.mean()), 2), "load per 27 outs, mean (SD)": [round(float((d.load / d.outs * 27).mean()), 2), round(float((d.load / d.outs * 27).std()), 2)]}
	out["coarse rule, change per fielder-season (runs)"] = res
	# shortstop behind ground-ball vs strikeout staffs: top and bottom decile of team grounders per 27 outs, scaled to 3900 outs (~1300 innings)
	ss = ft[ft.pos == 6].copy()
	ss["lpo"] = ss.load / ss.outs
	q1, q9 = ss.lpo.quantile([0.1, 0.9])
	rate = (ss.pos_adj / ss.outs).mean()
	lo, hi = ss[ss.lpo <= q1], ss[ss.lpo >= q9]
	out["shortstop example (coarse W rule, per 3900 outs)"] = {"grounders per 27 outs, bottom/top decile": [round(float(lo.lpo.mean() * 27), 2), round(float(hi.lpo.mean() * 27), 2)],
		"v2 positional runs": round(float(rate * 3900), 2), "W rule, bottom decile staff": round(float((lo.pos_adj + lo.dW).sum() / lo.outs.sum() * 3900), 2),
		"W rule, top decile staff": round(float((hi.pos_adj + hi.dW).sum() / hi.outs.sum() * 3900), 2)}
	# team totals: rule W leaks into team totals; does that leak help or hurt team accounting? (fit-free)
	tt = F.groupby(["season", "team"]).agg(dW=("dW", "sum"), g=("gid", "nunique")).reset_index()
	sc = pd.read_parquet(AG / "war-v2/scratch/season_consts.parquet")[["season", "rpw", "rpg"]]
	tt = tt.merge(sc, on="season")
	tt["dWwins"] = tt.dW / (tt.rpw + tt.rpg / 18 * 0.93) * 162 / tt.g
	m = pd.read_parquet(AG / "outliers/scratch/merged_est.parquet")[["season", "team", "pred", "N2x", "N0" if "N0" in pd.read_parquet(AG / "outliers/scratch/merged_est.parquet").columns else "P0", "real", "final_resid"]]
	tm = pd.read_parquet(AG / "outliers/scratch/teams.parquet")[["season", "team", "N0"]]
	m = m.drop(columns=[c for c in ("N0", "P0") if c in m.columns]).merge(tm, on=["season", "team"])
	m = m[m.season != 2020].merge(tt[["season", "team", "dWwins"]], on=["season", "team"])
	acc = {"SD of team-total leak under rule W (wins/162)": round(float(m.dWwins.std()), 3)}
	for tgt in ("N2x", "N0", "real"):
		for era, d in (("fit", m[m.season <= FIT[1]]), ("test", m[m.season > FIT[1]])):
			a = d[tgt] - d.pred
			b = d[tgt] - d.pred - d.dWwins
			bs = []
			for _ in range(1000):
				i = rng.integers(0, len(d), len(d))
				bs.append(np.sqrt(np.mean(b.to_numpy()[i] ** 2)) - np.sqrt(np.mean(a.to_numpy()[i] ** 2)))
			acc[f"{tgt} {era}: RMSE v2 -> v2+W (change, ci)"] = [round(float(np.sqrt(np.mean(a ** 2))), 3), round(float(np.sqrt(np.mean(b ** 2))), 3), round(float(np.mean(bs)), 3)] + ci(bs)
	acc["corr(leak, Gap E remainder)"] = round(float(m.dWwins.corr(m.final_resid)), 3)
	out["team accounting under rule W (league-normalised, not re-zeroed)"] = acc

	# ---------------- Statcast difficulty load ----------------
	L = statcast_loads(reg)
	Fs = F[F.season >= 2023].groupby(["season", "player", "pos"])[["outs", "pos_adj", "load"]].sum().reset_index()
	Fs = Fs.merge(L[["season", "player", "pos", "load_sc"]], on=["season", "player", "pos"], how="left").fillna({"load_sc": 0.0})
	wl2 = Fs.pos.isin(WL_POS)
	P2 = Fs.groupby(["season", "pos"]).pos_adj.transform("sum")
	L2 = Fs.groupby(["season", "pos"]).load_sc.transform("sum")
	Fs["dS"] = np.where(wl2, P2 * Fs.load_sc / L2, Fs.pos_adj) - Fs.pos_adj
	ft2 = Fs[Fs.outs >= 2400].copy()
	r2 = {}
	for pos in WL_POS:
		d = ft2[ft2.pos == pos]
		r2[str(pos)] = {"n": int(len(d)), "SD dS runs (league-normalised)": round(float(d.dS.std()), 2), "corr(coarse load/out, Statcast load/out)": round(float((d.load / d.outs).corr(d.load_sc / d.outs)), 3),
			"difficulty load per 27 outs mean (SD)": [round(float((d.load_sc / d.outs * 27).mean()), 3), round(float((d.load_sc / d.outs * 27).std()), 3)]}
	out["Statcast difficulty load 2023-2025, change per fielder-season (runs)"] = r2
	# repeatability of a fielder's difficulty load per out (does it describe his staff/park, not noise?) yoy within same team
	# does the load follow the player (his skill/role) or stay with the team (staff/park)? season-centred, by mover status
	c = ft.copy()
	c["lpo"] = c.load / c.outs
	c["lpo"] -= c.groupby(["season", "pos"]).lpo.transform("mean")
	nx = c[["season", "player", "pos", "team", "lpo"]].copy()
	nx["season"] -= 1
	z = c.merge(nx, on=["season", "player", "pos"], suffixes=("", "_n"))
	z = z[~z.season.isin([2019, 2020])]
	same, mv = z[z.team == z.team_n], z[z.team != z.team_n]

	def rci(d):
		a, b = d.lpo.to_numpy(), d.lpo_n.to_numpy()
		bs = [np.corrcoef(a[i], b[i])[0, 1] for i in (rng.integers(0, len(a), len(a)) for _ in range(1000))]
		return [round(float(np.corrcoef(a, b)[0, 1]), 3)] + ci(bs) + [int(len(d))]

	out["coarse load per out (season-centred), year to year r [r, lo, hi, n]"] = {"same team": rci(same), "moved team": rci(mv)}
	gb = F[F.pos == 6].groupby(["season", "team"]).agg(l=("load", "sum"), o=("outs", "sum"))
	gb["lpo"] = gb.l / gb.o
	gb["lpo"] -= gb.groupby("season").lpo.transform("mean")
	out["team grounders per out at SS (season-centred) SD x 27"] = round(float(gb.lpo.std() * 27), 3)
	# our own 2025 leaderboard of the change (SS and CF), names from the register
	names = []
	for f in sorted((WARDATA / "register").glob("people-*.csv")):
		names.append(pd.read_csv(f, usecols=["key_retro", "name_first", "name_last"], dtype=str).dropna(subset=["key_retro"]))
	names = pd.concat(names).drop_duplicates("key_retro")
	lb = ft2[(ft2.season == 2025) & ft2.pos.isin([6, 8])].merge(names, left_on="player", right_on="key_retro", how="left")
	lb["name"] = lb.name_first + " " + lb.name_last
	tb = []
	for pos in (6, 8):
		d = lb[lb.pos == pos].sort_values("dS")
		tb.append(pd.concat([d.head(3).assign(end="bottom"), d.tail(3).assign(end="top")]))
	tb = pd.concat(tb)[["season", "pos", "name", "outs", "pos_adj", "dS", "end"]].round(2)
	tb.to_csv(RES / "k5_top_bottom_2025.csv", index=False)
	out["2025 extremes (SS=6, CF=8), runs"] = tb.to_dict("records")
	ps.to_parquet(SCR / "k5_player_season.parquet")
	(RES / "k5.json").write_text(json.dumps(out, indent=1, default=str))
	print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
	main()
