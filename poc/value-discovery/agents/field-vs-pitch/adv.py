"""field-vs-pitch: adversarial re-derivation of the headline numbers with different code and different inputs.

None of this imports fvp, v21, v2, the stage tables or the Retrosheet plays.

A. Run-prevention split from the raw Savant pitch files alone (2023-2025): one row per plate appearance (last
   pitch), event run values = the season mean of Savant's delta_run_exp by event (not the prior study's
   linear weights), contact and fielder-play expectations from plain cells (exit velocity 3 mph x launch
   angle 4 degrees; adding spray 8 degrees x batter side for the out chance), leave-one-out. No park step:
   instead the road-only split is the park check. Teams and pitchers: spread, odd/even repeatable SD, year
   to year. (a) strikeouts/walks/hit batters/homers, (b) contact, (c) outs against the cell's out chance.
B. Savant's own fielding runs prevented (leaderboard, tracking with start positions): player and team
   spread and year to year, movers included, as an outside reference for (c).
C. The phi movers test, re-coded from war-v2's raw row tables with pandas set logic (own slack, own mover
   detection), Retrosheet rule.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/field-vs-pitch/adv.py
Writes results/adv.json.
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SAV = ROOT / "poc/value-discovery/data/savant_pitch"
WD = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
V2S = HERE.parent / "war-v2" / "scratch"
RNG = np.random.default_rng(7)
COLS = ["game_pk", "game_date", "game_type", "at_bat_number", "pitch_number", "inning_topbot", "home_team", "away_team", "pitcher", "events", "stand",
	"launch_speed", "launch_angle", "hc_x", "hc_y", "delta_run_exp"]
TTO = {"strikeout", "strikeout_double_play", "walk", "intent_walk", "hit_by_pitch", "home_run"}
SKIP = {"truncated_pa", "catcher_interf"}
OUTS = {"field_out", "force_out", "grounded_into_double_play", "double_play", "sac_fly", "sac_bunt", "fielders_choice_out", "fielders_choice", "sac_fly_double_play", "triple_play", "sac_bunt_double_play"}


def loo_cell_mean(key: pd.Series, y: np.ndarray, prior: float, k: float = 5.0) -> np.ndarray:
	g = pd.DataFrame({"k": key.to_numpy(), "y": y}).groupby("k").y.agg(["sum", "size"])
	s = key.map(g["sum"]).to_numpy() - y
	n = key.map(g["size"]).to_numpy() - 1
	return (s + k * prior) / (n + k)


def season(y: int) -> pd.DataFrame:
	d = pd.read_parquet(SAV / f"{y}.parquet", columns=COLS)
	d = d[(d.game_type == "R") & d.events.notna() & (d.events != "")]
	d = d.sort_values(["game_pk", "at_bat_number", "pitch_number"]).drop_duplicates(["game_pk", "at_bat_number"], keep="last")
	d = d[~d.events.isin(SKIP)].copy()
	d["season"] = y
	d["team"] = np.where(d.inning_topbot == "Top", d.home_team, d.away_team)
	ev_rv = d.groupby("events").delta_run_exp.mean()
	ev_rv = ev_rv.fillna({"intent_walk": ev_rv["walk"]})  # intentional walks carry no pitch run value in the file
	d["rv"] = d.events.map(ev_rv).astype(float)
	assert d.rv.notna().all(), d.events[d.rv.isna()].unique()
	tto = d.events.isin(TTO).to_numpy()
	bip = ~tto
	trk = bip & d.launch_speed.notna().to_numpy() & d.launch_angle.notna().to_numpy() & d.hc_x.notna().to_numpy()
	rv = d.rv.to_numpy()
	mu = rv[trk].mean()
	a = np.where(tto, -(rv - mu), 0.0)
	d["tto"] = a - a.mean()
	ev = (d.launch_speed // 3).astype("Int64").astype(str)
	la = (d.launch_angle // 4).astype("Int64").astype(str)
	spray = np.degrees(np.arctan2(d.hc_x - 125.42, 198.27 - d.hc_y))
	sp = (spray // 8).astype("Int64").astype(str)
	c1 = ev + "|" + la
	c2 = c1 + "|" + sp + "|" + d.stand.astype(str)
	t = d[trk]
	xv = loo_cell_mean(c1[trk], t.rv.to_numpy(), mu)
	made = t.events.isin(OUTS).to_numpy().astype(float)
	p = loo_cell_mean(c2[trk], made, made.mean())
	vo = loo_cell_mean(c2[trk], np.where(made == 1, t.rv, 0.0), 0.0) / np.maximum(p, 1e-6)
	vh = loo_cell_mean(c2[trk], np.where(made == 0, t.rv, 0.0), 0.0) / np.maximum(1 - p, 1e-6)
	vo = np.where((p > 0.01), vo, t.rv[made == 1].mean())
	vh = np.where((p < 0.99), vh, t.rv[made == 0].mean())
	for c in ("contact", "fielders", "rest"):
		d[c] = 0.0
	d.loc[trk, "contact"] = -(xv - mu)
	rf = (made - p) * (vh - vo)
	d.loc[trk, "fielders"] = rf
	d.loc[trk, "rest"] = -(t.rv.to_numpy() - xv) - rf
	u = np.where(bip & ~trk, -(rv - mu), 0.0)
	d["rest"] = d.rest + u - u.mean()
	return d[["season", "game_pk", "game_date", "team", "home_team", "pitcher", "tto", "contact", "fielders", "rest"]]


def rep(df: pd.DataFrame, unit: list[str], cols: list[str]) -> dict:
	h = df.groupby(unit + ["odd"])[cols].sum().unstack("odd", fill_value=0.0)
	out = {}
	for c in cols:
		o, e = h[(c, 1)].to_numpy(), h[(c, 0)].to_numpy()
		f = o + e
		t = lambda i: float(np.sqrt(max(4 * np.cov(o[i], e[i])[0, 1], 0.0)))
		bs = [t(RNG.integers(0, len(o), len(o))) for _ in range(1000)]
		out[c] = {"n": int(len(o)), "SD": round(float(f.std()), 2), "repeatable SD": round(t(np.arange(len(o))), 2), "95%": [round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2)]}
	return out


def yty(full: pd.DataFrame, key: str, cols: list[str]) -> dict:
	x = full.reset_index()
	n = x.copy()
	n["season"] -= 1
	m = x.merge(n, on=["season", key], suffixes=("", "_n"))
	return {c: {"n": int(len(m)), "r": round(float(np.corrcoef(m[c], m[c + "_n"])[0, 1]), 3)} for c in cols}


def part_a() -> dict:
	D = pd.concat([season(y) for y in (2023, 2024, 2025)], ignore_index=True)
	g = D[["season", "team", "game_pk", "game_date"]].drop_duplicates().sort_values(["season", "team", "game_date", "game_pk"])
	g["odd"] = g.groupby(["season", "team"]).cumcount() % 2
	D = D.merge(g[["season", "team", "game_pk", "odd"]], on=["season", "team", "game_pk"])
	cols = ["tto", "contact", "fielders", "rest"]
	out = {"teams, all games": rep(D, ["season", "team"], cols)}
	road = D[D.team != D.home_team]
	out["teams, road games"] = rep(road, ["season", "team"], cols)
	out["teams, home games"] = rep(D[D.team == D.home_team], ["season", "team"], cols)
	out["teams, year to year"] = yty(D.groupby(["season", "team"])[cols].sum(), "team", cols)
	bf = D.groupby(["season", "pitcher"]).size()
	P = D.set_index(["season", "pitcher"]).loc[lambda x: x.index.isin(bf[bf >= 400].index)].reset_index()
	out["pitchers 400+ BF"] = rep(P, ["season", "pitcher"], ["tto", "contact", "fielders"])
	out["pitchers 400+ BF, year to year"] = yty(P.groupby(["season", "pitcher"])[["tto", "contact", "fielders"]].sum(), "pitcher", ["tto", "contact", "fielders"])
	return out


def part_b() -> dict:
	rows = []
	for y in range(2016, 2026):
		x = pd.read_csv(WD / "savant" / f"oaa_{y}.csv", encoding="utf-8-sig")
		x["season"] = y
		rows.append(x[["season", "player_id", "display_team_name", "fielding_runs_prevented"]])
	X = pd.concat(rows, ignore_index=True)
	X = X[X.season != 2020]
	P = X.groupby(["season", "player_id"]).agg(frp=("fielding_runs_prevented", "sum"), team=("display_team_name", "first"))
	a = P.reset_index()
	b = a.copy()
	b["season"] -= 1
	m = a.merge(b, on=["season", "player_id"], suffixes=("", "_n"))
	m = m[(m.team != "---") & (m.team_n != "---")]
	mv = m.team != m.team_n
	out = {"players, SD per season (all listed)": round(float(P.frp.std()), 2),
		"players, year to year r (stayers)": [int((~mv).sum()), round(float(np.corrcoef(m.frp[~mv], m.frp_n[~mv])[0, 1]), 3)],
		"players, year to year r (changed teams)": [int(mv.sum()), round(float(np.corrcoef(m.frp[mv], m.frp_n[mv])[0, 1]), 3)]}
	T = X[X.display_team_name != "---"].groupby(["season", "display_team_name"]).fielding_runs_prevented.sum()
	t = T.reset_index()
	u = t.copy()
	u["season"] -= 1
	tm = t.merge(u, on=["season", "display_team_name"], suffixes=("", "_n"))
	out["teams (traded players' rows missing), SD per season"] = round(float(T.std()), 2)
	out["teams, year to year r"] = [int(len(tm)), round(float(np.corrcoef(tm.fielding_runs_prevented, tm.fielding_runs_prevented_n)[0, 1]), 3)]
	return out


def part_c() -> dict:
	pit = pd.read_parquet(V2S / "rows_pit.parquet", columns=["season", "team", "player", "bip", "bipres_lw_raa"])
	fld = pd.read_parquet(V2S / "rows_fld.parquet", columns=["season", "team", "player", "pos", "tz_adj", "bip_on_range"])
	fld = fld[fld.pos.between(3, 9)]
	tt = pit.groupby(["season", "team"]).agg(A=("bipres_lw_raa", "sum"), N=("bip", "sum"))
	ft = fld.groupby(["season", "team"]).agg(TZ=("tz_adj", "sum"), BR=("bip_on_range", "sum"))
	fld = fld.join(tt.join(ft), on=["season", "team"])
	fld["r"] = fld.tz_adj + (fld.A - fld.TZ) * fld.bip_on_range / fld.BR
	ps = pit.groupby(["season", "team", "player"])[["bipres_lw_raa", "bip"]].sum().reset_index().rename(columns={"bipres_lw_raa": "v", "bip": "n"})
	fs = fld.groupby(["season", "team", "player"])[["r", "bip_on_range"]].sum().reset_index().rename(columns={"r": "v", "bip_on_range": "n"})

	def side(st: pd.DataFrame) -> pd.DataFrame:
		# for every stint (season s, team T): this player's rate with OTHER teams in season s
		tot = st.groupby(["season", "player"])[["v", "n"]].sum()
		st = st.join(tot, on=["season", "player"], rsuffix="_all")
		st["rate_else"] = (st.v_all - st.v) / (st.n_all - st.n)
		st.loc[st.n_all - st.n <= 0, "rate_else"] = np.nan
		key = st.set_index(["season", "team", "player"])
		res = []
		for (s, tm), cur in st.groupby(["season", "team"]):
			if (s - 1, tm) not in tt.index or s in (2020, 2021):
				continue
			prev = st[(st.season == s - 1) & (st.team == tm)]
			arr = cur[~cur.player.isin(prev.player)]
			dep = prev[~prev.player.isin(cur.player)]
			# arrival rate: his season s-1 rate with teams other than tm; departure rate: his season s rate elsewhere
			ra = st[(st.season == s - 1) & st.player.isin(arr.player) & (st.team != tm)].groupby("player")[["v", "n"]].sum()
			rd = st[(st.season == s) & st.player.isin(dep.player) & (st.team != tm)].groupby("player")[["v", "n"]].sum()
			ina = (arr.set_index("player").n * (ra.v / ra.n).reindex(arr.player).to_numpy()).sum()
			ind = (dep.set_index("player").n * (rd.v / rd.n).reindex(dep.player).to_numpy()).sum()
			res.append((s, tm, 4000 * (ina / tt.N[(s, tm)] - ind / tt.N[(s - 1, tm)])))
		return pd.DataFrame(res, columns=["season", "team", "M"]).set_index(["season", "team"])
	MP, MF = side(ps).M.rename("MP"), side(fs).M.rename("MF")
	J = pd.concat([MP, MF], axis=1).dropna()
	rate = tt.A / tt.N
	prev = rate.copy()
	prev.index = pd.MultiIndex.from_arrays([prev.index.get_level_values(0) + 1, prev.index.get_level_values(1)])
	J["dA"] = 4000 * (rate - prev).reindex(J.index)
	J = J.dropna()
	out = {}
	for lab, m in (("pairs <= 2014", J.index.get_level_values(0) <= 2014), ("pairs >= 2015", J.index.get_level_values(0) >= 2015)):
		x = J[m]
		cs = {}
		for phi in (0.0, 0.25, 0.465, 0.75, 0.9, 1.0):
			pr = phi * x.MF + (1 - phi) * x.MP
			cs[str(phi)] = round(float(np.corrcoef(pr, x.dA)[0, 1]), 3)
		X = np.column_stack([np.ones(len(x)), x.MF, x.MP])
		b = np.linalg.lstsq(X, x.dA.to_numpy(), rcond=None)[0]
		out[lab] = {"n": int(len(x)), "corr by phi": cs, "free regression: fielders, pitchers": [round(float(b[1]), 3), round(float(b[2]), 3)]}
	return out


def main() -> None:
	info = {"A. split from raw Savant pitches (cells, Savant run values)": part_a()}
	print(json.dumps(info, indent=1)[:3000])
	info["B. Savant fielding runs prevented (outside reference)"] = part_b()
	info["C. phi movers test re-coded from war-v2's raw rows"] = part_c()
	(HERE / "results" / "adv.json").write_text(json.dumps(info, indent="\t") + "\n")
	print(json.dumps({k: v for k, v in info.items() if not k.startswith("A")}, indent=1))


if __name__ == "__main__":
	main()
