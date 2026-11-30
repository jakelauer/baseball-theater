"""Question 2 (player level): does a hitter's mix of out types leave a residual between the
event-average credit v2 gives him and the state-aware value of the outs he actually made?

Per non-hit plate appearance (strikeout or non-hit ball in play; bunts apart) four prices:
  c_flat   v2's price: the season mean run value of the event class `ev0` (K, OUT, SF, FC, ROE ...)
  c_type   the season mean by `ev` (OUT split into grounder / fly / liner / bunt outs)
  c_state  the usual value of that `ev` in that base-out state (prior study's `bat_exp`)
  dre      what happened
so   dre - c_flat = [c_type - c_flat] + [c_state - c_type] + [dre - c_state]
                     "type gap"          "situation"         "leftover" (v2 books it: double-play
                                         (v2: nobody)         part batter, rest batter/runners)
The situation term is split, with family tables E(fam, state), into
  opp   the states he made outs in, priced at the average out (exposure; nobody's doing)
  mix   his season out mix (K / G / F / P / L shares) applied to those states
  beh   how his out mix changed with the state (strikes out less with a man on third ...)

Fan stats per player-season:
  k_tax    sum over his strikeouts of E(contact non-hit, state) - E(K, state)
  por      productive-out runs: sum over his non-hit balls in play of `extra` (value beyond a plain out)
  outq     out quality: sum over all his non-hit PAs of dre - E(any out, state)

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/k-contact/q2_player.py
Writes scratch/ps.parquet, results/q2_player.json, results/q2_2025_*.csv
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from lib import RES, SCR, SEED, WAR, ci, corr, load_pa  # noqa: E402

OUTF = ["K", "G", "F", "P", "L"]
rng = np.random.default_rng(SEED)


def build() -> pd.DataFrame:
	d = load_pa(cols=["season", "gid", "date", "batteam", "batter", "bat_f", "s_pre", "outs_pre", "fam", "ev0", "ev", "dre", "plain", "extra", "piece", "nump", "firstf", "single", "gdp", "roe"])
	d["lw"] = d.groupby(["season", "ev0"]).dre.transform("mean")
	d["lwt"] = d.groupby(["season", "ev"]).dre.transform("mean")
	e_ev = d.groupby(["ev", "s_pre"]).dre.transform("mean")
	off = (d.dre - e_ev).groupby([d.season, d.ev]).transform("mean")
	d["cst"] = e_ev + off
	o = d.fam.isin(OUTF)
	# family tables: pooled state detail + season offset, like the prior study's tables
	ef = d[o].groupby(["fam", "s_pre"]).dre.mean().rename("ef")
	d = d.join(ef, on=["fam", "s_pre"])
	d["ef"] = d.ef + (d.dre - d.ef).groupby([d.season, d.fam]).transform("mean")
	d["flatf"] = d.groupby(["season", "fam"]).dre.transform("mean")
	eo = d[o].groupby("s_pre").dre.mean().rename("eo")
	d = d.join(eo, on="s_pre")
	d.loc[~o, "eo"] = np.nan
	d["eo"] = d.eo + (d.dre - d.eo).where(o).groupby(d.season).transform("mean")
	d["flato"] = d.dre.where(o).groupby(d.season).transform("mean")
	con = d.fam.isin(["G", "F", "P", "L"])
	ec = d[con].groupby("s_pre").dre.mean().rename("ec")
	d = d.join(ec, on="s_pre")
	d["ec"] = d.ec + (d.dre - d.ec).where(con).groupby(d.season).transform("mean")
	ek = d[d.fam == "K"].groupby("s_pre").dre.mean().rename("ek")
	d = d.join(ek, on="s_pre")
	d["ek"] = d.ek + (d.dre - d.ek).where(d.fam == "K").groupby(d.season).transform("mean")
	# odd / even by the player's own game sequence within the season
	gseq = d.groupby(["season", "batter"]).gid.transform(lambda s: pd.factorize(s)[0])
	d["odd"] = (gseq % 2).astype(int)
	nonhit = d.fam.isin(OUTF + ["B", "U"])
	bases = d.s_pre // 3
	r3 = ((bases & 4) > 0) & (d.outs_pre < 2)
	dpo = ((bases & 1) > 0) & (d.outs_pre < 2) & ~r3
	v = pd.DataFrame({
		"season": d.season, "batter": d.batter, "team": d.batteam, "odd": d.odd, "pa": 1.0, "pa_np": (d.bat_f != 1).astype(float),
		"nonhit": nonhit.astype(float), "outs5": o.astype(float), "nump": d.nump.fillna(d.nump.mean()),
		"n_k": (d.fam == "K").astype(float), "n_g": (d.fam == "G").astype(float), "n_f": (d.fam == "F").astype(float), "n_p": (d.fam == "P").astype(float), "n_l": (d.fam == "L").astype(float),
		"typegap": np.where(nonhit, d.lwt - d.lw, 0.0), "sit": np.where(nonhit, d.cst - d.lwt, 0.0), "left": np.where(nonhit, d.dre - d.cst, 0.0),
		"re_minus_flat": np.where(nonhit, d.dre - d.lw, 0.0),
		"R": np.where(o, d.ef - d.flatf, 0.0), "opp": np.where(o, d.eo - d.flato, 0.0),
		"k_tax": np.where(d.fam == "K", d.ec - d.ek, 0.0), "por": np.where(con, d.extra, 0.0), "outq": np.where(o, d.dre - d.eo, 0.0),
		"por_adv": np.where(con & d.piece.isin(["adv_score", "adv_move", "fcout"]), d.extra, 0.0), "por_dp": np.where(con & (d.piece == "dp"), d.extra, 0.0),
		"por_roe": np.where(con & d.piece.isin(["roe", "fc0"]), d.extra, 0.0),
		"n_roe": (d.ev0 == "ROE").astype(float), "roe_runs": np.where(d.ev0 == "ROE", d.lw - d.flato, 0.0),
		"n_ifh": ((d.single == 1) & d.firstf.between(1, 6)).astype(float), "ifh_runs": np.where((d.single == 1) & d.firstf.between(1, 6), d.lw - d.flato, 0.0),
		"n_gdp": d.gdp.astype(float), "n_r3": r3.astype(float), "n_dpo": dpo.astype(float),
		"sty_r3": 0.0, "sty_dpo": 0.0, "sty_oth": 0.0,
	})
	sty = np.where(o, (d.ef - d.eo) - (d.flatf - d.flato), 0.0)
	v["style"] = sty
	v["sty_r3"], v["sty_dpo"], v["sty_oth"] = np.where(r3, sty, 0.0), np.where(dpo, sty, 0.0), np.where(~r3 & ~dpo, sty, 0.0)
	# mix: his season out mix applied to the states he made outs in
	key = [d.season, d.batter]
	tot = pd.Series(o.astype(float)).groupby(key).transform("sum").to_numpy()
	mix = np.zeros(len(d))
	for f in OUTF:
		p = pd.Series((d.fam == f).astype(float)).groupby(key).transform("sum").to_numpy() / np.maximum(tot, 1)
		tf = ef.xs(f).reindex(range(24))
		offf = (d.dre - d.s_pre.map(tf)).where(d.fam == f).groupby(d.season).mean()
		flat_f = d.dre.where(d.fam == f).groupby(d.season).mean()
		mix += p * ((d.s_pre.map(tf).to_numpy() + d.season.map(offf).to_numpy() - d.eo.to_numpy()) - (d.season.map(flat_f).to_numpy() - d.flato.to_numpy()))
	v["mix"] = np.where(o, mix, 0.0)
	v["beh"] = v["style"] - v["mix"]
	ps = v.groupby(["season", "batter", "team", "odd"], sort=False).sum().reset_index()
	ps.to_parquet(SCR / "ps.parquet", index=False)
	lg = d[nonhit & (d.ev0 == "OUT")].groupby(["season", "ev"]).agg(n=("dre", "size"), lwt=("lwt", "first"), lw=("lw", "first"))
	lg["gap"] = lg.lwt - lg.lw
	lg.reset_index().to_csv(RES / "q2_out_type_price_by_season.csv", index=False)
	return ps


def per600(t: pd.DataFrame, c: str) -> pd.Series:
	return t[c] / t.pa * 600


def main() -> None:
	ps = build() if "--reuse" not in sys.argv else pd.read_parquet(SCR / "ps.parquet")
	num = [c for c in ps.columns if c not in ("season", "batter", "team", "odd")]
	S = ps.groupby(["season", "batter"])[num].sum().reset_index()
	nteam = ps.groupby(["season", "batter"]).team.nunique().rename("nteam").reset_index()
	tm = ps.groupby(["season", "batter"]).team.first().rename("team").reset_index()
	S = S.merge(nteam).merge(tm)
	S["k_share"] = S.n_k / S.outs5.clip(lower=1)
	S["k_rate"] = S.n_k / S.pa
	S["era"] = np.where(S.season <= 2014, "fit 1998-2014", "test 2015-2025")
	reg = S[(S.pa >= 400) & (S.season != 2020)].copy()
	H = ps.groupby(["season", "batter", "odd"])[num].sum().unstack("odd")
	out = {"n_regular_player_seasons": {k: int(v) for k, v in reg.era.value_counts().items()}, "n_2023_2025": int((reg.season >= 2023).sum())}
	comps = ["typegap", "sit", "left", "re_minus_flat", "R", "opp", "style", "mix", "beh", "k_tax", "por", "por_adv", "por_dp", "por_roe", "outq", "roe_runs", "ifh_runs"]
	# year to year and movers
	nxt = reg[["season", "batter", "team", "nteam", "pa"] + comps + ["k_share", "nump"]].copy()
	nxt["season"] -= 1
	yy = reg.merge(nxt, on=["season", "batter"], suffixes=("", "_n"))
	yy["moved"] = (yy.team != yy.team_n) & (yy.nteam == 1) & (yy.nteam_n == 1)
	yy["stayed"] = (yy.team == yy.team_n) & (yy.nteam == 1) & (yy.nteam_n == 1)
	tab = {}
	for c in comps + ["k_share"]:
		row = {}
		for era, sel in (("fit 1998-2014", reg.era == "fit 1998-2014"), ("test 2015-2025", reg.era == "test 2015-2025"), ("2023-2025", reg.season >= 2023)):
			x = reg[sel]
			val = per600(x, c) if c != "k_share" else x.k_share
			idx = pd.MultiIndex.from_frame(x[["season", "batter"]])
			if c != "k_share":
				a = (H[(c, 0)] / H[("pa", 0)]).reindex(idx).to_numpy()
				b = (H[(c, 1)] / H[("pa", 1)]).reindex(idx).to_numpy()
			else:
				a = (H[("n_k", 0)] / H[("outs5", 0)]).reindex(idx).to_numpy()
				b = (H[("n_k", 1)] / H[("outs5", 1)]).reindex(idx).to_numpy()
			r_half = corr(a, b)
			y = yy[yy.season.isin(x.season.unique())]
			f = (lambda t, suf: (t[c + suf] / t["pa" + suf] * 600) if c != "k_share" else t["k_share" + suf])
			bs = []
			mv = y[y.moved]
			for _ in range(300):
				k = rng.integers(0, len(mv), len(mv))
				bs.append(corr(f(mv, "").to_numpy()[k], f(mv, "_n").to_numpy()[k]))
			row[era] = {"mean": round(float(val.mean()), 3), "sd": round(float(val.std()), 3), "p05_p95": [round(float(val.quantile(0.05)), 2), round(float(val.quantile(0.95)), 2)],
				"odd_even_r": round(r_half, 3), "full_season_reliability": round(2 * r_half / (1 + r_half), 3) if np.isfinite(r_half) else None,
				"year_to_year_r": round(corr(f(y, ""), f(y, "_n")), 3), "n_pairs": int(len(y)),
				"stayed_r": round(corr(f(y[y.stayed], ""), f(y[y.stayed], "_n")), 3), "moved_r": round(corr(f(mv, ""), f(mv, "_n")), 3), "moved_ci": ci(bs), "n_moved": int(len(mv)),
				"slope_on_k_share_per_10pts": round(float(np.polyfit(x.k_share, val, 1)[0]) / 10, 3) if c != "k_share" else None, "r_with_k_share": round(corr(x.k_share, val), 3)}
		tab[c] = row
	out["components_runs_per_600PA"] = tab
	# by K-share quartile: style by state group, hidden incomes
	q = {}
	for era, sel in (("fit 1998-2014", reg.era == "fit 1998-2014"), ("test 2015-2025", reg.era == "test 2015-2025"), ("2023-2025", reg.season >= 2023)):
		x = reg[sel].copy()
		x["q"] = x.groupby("season").k_share.transform(lambda s: pd.qcut(s, 4, labels=False))
		rows = {}
		for qq, g in x.groupby("q"):
			r = {"n": int(len(g)), "k_share": round(float(g.k_share.mean()), 3), "k_per_600": round(float(per600(g, "n_k").mean()), 1), "pitches_per_pa": round(float((g.nump / g.pa).mean()), 3),
				"r3_lt2_pa_per_600": round(float(per600(g, "n_r3").mean()), 1), "dp_order_pa_per_600": round(float(per600(g, "n_dpo").mean()), 1), "gdp_per_600": round(float(per600(g, "n_gdp").mean()), 2),
				"roe_per_600": round(float(per600(g, "n_roe").mean()), 2), "infield_hits_per_600": round(float(per600(g, "n_ifh").mean()), 2)}
			for c in ["sty_r3", "sty_dpo", "sty_oth", "style", "mix", "beh", "opp", "typegap", "sit", "left", "k_tax", "por", "por_adv", "por_dp", "por_roe", "outq", "roe_runs", "ifh_runs"]:
				vals = per600(g, c).to_numpy()
				b = [vals[rng.integers(0, len(vals), len(vals))].mean() for _ in range(300)]
				r[c] = {"mean": round(float(vals.mean()), 3), "ci": ci(b)}
			rows[f"Q{int(qq) + 1}"] = r
		q[era] = rows
	out["by_k_share_quartile_per_600PA"] = q
	(RES / "q2_player.json").write_text(json.dumps(out, indent=1))
	# 2025 leaderboards of our own stats (names from the Chadwick register)
	reg25 = S[(S.season == 2025) & (S.pa >= 400)].copy()
	ppl = pd.concat([pd.read_csv(f, usecols=["key_retro", "name_first", "name_last"], low_memory=False) for f in sorted((WAR / "register").glob("people*.csv"))]).dropna(subset=["key_retro"]).drop_duplicates("key_retro")
	reg25 = reg25.merge(ppl, left_on="batter", right_on="key_retro", how="left")
	reg25["name"] = reg25.name_first.fillna("") + " " + reg25.name_last.fillna(reg25.batter)
	for c, label in (("k_tax", "strikeout_tax"), ("por", "productive_out_runs"), ("outq", "out_quality"), ("typegap", "out_type_gap")):
		t = reg25.sort_values(c, ascending=False)
		keep = ["name", "pa", "n_k", "k_tax", "por", "por_adv", "por_dp", "por_roe", "outq", "typegap", "n_gdp"]
		pd.concat([t.head(10), t.tail(10)])[keep].round(2).to_csv(RES / f"q2_2025_{label}_top_bottom10.csv", index=False)
	for c in ["typegap", "sit", "style", "mix", "beh", "opp", "left", "k_tax", "por", "outq"]:
		print(c, json.dumps(tab[c]["fit 1998-2014"]), "\n   TEST", json.dumps(tab[c]["test 2015-2025"]))
	print(json.dumps(q["fit 1998-2014"], indent=0)[:3000])


if __name__ == "__main__":
	main()
