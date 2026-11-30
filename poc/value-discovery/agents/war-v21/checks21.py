"""WAR v2.1: two threat checks.

  1  Park inside the mirror. The advancement a defence allows depends on the outfield it plays
     in (big outfields, walls). For each park, the mirror per plate appearance of VISITING
     defences (adv-bip's method), shrunk; its true spread across parks and the size of that park
     part per team-season, by piece. v2.1 does NOT remove it (see RESULT.md); this sizes the threat.
  2  The per-play runner rule's speed part (2024-25): the slope of the leftover beyond the
     measured ball on the batter's sprint speed, by season and fold, and its per-hitter size.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/war-v21/checks21.py -> results/checks.json
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import p1_plays as p1  # noqa: E402
import p2_perplay as p2  # noqa: E402


def park_part() -> dict:
	mt = pd.read_parquet(p1.SCR / "m_team.parquet")
	mt["home"] = mt.gid.str[:3]
	pa = pd.read_parquet(p1.AG / "war-v2" / "scratch" / "rows_pit.parquet", columns=["season", "gid", "team", "bf"]).groupby(["season", "gid", "team"]).bf.sum().reset_index()
	mt = mt.merge(pa, on=["season", "gid", "team"])
	out = {}
	for piece in ("v_of", "v_err", "v_pot", "v_dp", "M"):
		sds, tsd = [], []
		for y, d in mt.groupby("season"):
			if y == 2020:
				continue
			d = d.copy()
			d["rate"] = d[piece] / d.bf
			vis = d[d.team != d.home]
			g = vis.groupby("home").agg(v=(piece, "sum"), n=("bf", "sum"))
			grand = g.v.sum() / g.n.sum()
			# per-PA variance from game-level rates
			s2 = float(((vis[piece] - grand * vis.bf) ** 2).sum() / vis.bf.sum())
			m = g.v / g.n
			tau2 = max(float(np.var(m)) - float((s2 / g.n).mean()), 0.0)
			rate = grand + (m - grand) * tau2 / (tau2 + s2 / g.n)
			sds.append(tau2 ** 0.5)
			d["park"] = d.home.map(rate - grand) * d.bf
			tsd.append(float(d.groupby("team").park.sum().std()))
		out[piece] = {"true park SD per PA (runs), median over seasons": round(float(np.median(sds)), 5), "park part per team-season, SD (runs), median over seasons": round(float(np.median(tsd)), 2)}
	return out


def speed_slope() -> dict:
	t = p1.credit.pooled_tables(p1.YEARS)
	dpt = p1.s1_extras.dp_table()
	reg = p2.register()
	out = {}
	for y in p1.SC_YEARS:
		d = p1.plays(y, t, dpt)
		d["row"] = np.arange(len(d))
		pp = pd.read_parquet(p1.SCR / f"pp_{y}.parquet")
		x = d.loc[pp.row, ["row", "batter", "adv", "br1_pre", "br2_pre", "br3_pre", "w1", "w2", "w3"]].merge(pp, on="row")
		s = pd.read_csv(p1.WAR / "savant" / f"sprint_{y}.csv", encoding="utf-8-sig")
		sp = pd.Series(pd.to_numeric(s.sprint_speed, errors="coerce").to_numpy(), index=s.player_id.map(reg)).dropna()
		sp = sp[~sp.index.duplicated()]
		x["sprint"] = x.batter.map(sp)
		# mean sprint speed of the runners on base on that play (equal weights, as the leftover is shared)
		rs = np.column_stack([x[f"br{b}_pre"].map(sp).to_numpy() for b in (1, 2, 3)])
		rw = np.column_stack([x[f"w{b}"].to_numpy() for b in (1, 2, 3)]) * np.isfinite(rs)
		x["run_sprint"] = np.where(rw.sum(axis=1) > 0, np.nansum(np.nan_to_num(rs) * rw, axis=1) / np.maximum(rw.sum(axis=1), 1e-9), np.nan)
		st = pd.read_parquet(p1.AG / "war-v2" / "scratch" / f"stages_{y}.parquet", columns=["row", "fold"])
		x = x.merge(st, on="row")
		ok = x.sprint.notna()
		# the speed part is bat_pp minus a ball part that does not depend on speed; its slope on speed per fold
		sl = {}
		for f, g in x[ok].groupby("fold"):
			z = g.sprint - g.sprint.mean()
			sl[int(f)] = round(float((z * g.bat_pp).sum() / (z * z).sum()), 5)
		r = x[ok]
		z = r.sprint - r.sprint.mean()
		raw = float((z * r.adv).sum() / (z * z).sum())
		per = r.groupby("batter").agg(n=("adv", "size"), s=("sprint", "first"))
		j = x[ok & x.run_sprint.notna()]
		Z = np.column_stack([j.sprint - j.sprint.mean(), j.run_sprint - j.run_sprint.mean(), np.ones(len(j))])
		co = np.linalg.lstsq(Z, j.adv.to_numpy(), rcond=None)[0]
		cor = float(np.corrcoef(j.sprint, j.run_sprint)[0, 1])
		out[str(y) + " lineup check"] = {"correlation of the batter's sprint speed with his runners' sprint speed, per play": round(cor, 3),
			"raw leftover on batter speed AND runners' speed jointly: slopes (runs per ft/s per ball)": [round(float(co[0]), 5), round(float(co[1]), 5)], "plays": int(len(j))}
		out[str(y)] = {"slope of the batter part on sprint speed, by fold (runs per ft/s per ball)": sl, "slope of the raw leftover on sprint speed (runs per ft/s per ball)": round(raw, 5),
			"balls with runners on per regular (100+): median": int(per.n[per.n >= 100].median()) if (per.n >= 100).any() else None}
	return out


def main() -> None:
	out = {"1. park part inside the mirror (visiting defences, shrunk)": park_part(), "2. per-play rule speed part": speed_slope()}
	(HERE / "results" / "checks.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
