"""Independent re-check of deadline-ledger Q2 (team ledger), its placebo slope and its trend correction.

Run from the worktree root:  python3 -I poc/value-discovery/agents/adv-roster/deadline_check.py

Written from deadline-ledger's RESULT.md description, not by executing its code. Inputs (read-only):
  deadline-ledger/scratch/events.parquet   the 491 concentrated deadline team-seasons (pivot D, window)
  deadline-ledger/scratch/pg.parquet       player-game playing time with dates
  deadline-ledger/scratch/tg.parquet       team-game batting lines for and against, park and schedule terms
  roster-change/scratch/ps_pre.parquet     each player's schedule-adjusted credit in games up to the
                                           deadline day (July 31; Aug 1 2016/2023, Aug 2 2022)
Because the rates come from a fixed deadline-day cut rather than each event's D - 3, only events with
D >= cut - 3 are used (no game after D + 3 can enter a rate), which keeps 400-odd of 491.

What is computed:
  pred   sum over players of pre-deadline rate x (actual post share - counterfactual post share) x post PT
         per 162 (arrivals 0 in the counterfactual, departures keep their pre share, everyone else
         pro rata): deadline-ledger's formula, re-implemented; arrivals/departures defined by my own rule
         (post PT on T and none before / pre PT on T and none after, with PT for another club that season)
  obs    neutral BaseRuns PythagenPat wins per 162, post (> D+3) minus pre (< D-3)
  then:  their spec (obs - (b-1)(T_pre-81), b fitted on <=2014, WLS by min(npre, npost)); a free
         T_pre coefficient instead; a pre-trend covariate; and placebo pivots (pre segment and post
         segment separately), each with the fixed-b correction and with a free coefficient.
"""
from __future__ import annotations

import json
import os
import pathlib

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = pathlib.Path.cwd()
DL = ROOT / "poc/value-discovery/agents/deadline-ledger/scratch"
RC = ROOT / "poc/value-discovery/agents/roster-change/scratch"
HERE = ROOT / "poc/value-discovery/agents/adv-roster"
CUT = {2016: 801, 2022: 802, 2023: 801}
GAP, KP, KQ, NB = 3, 200, 50, 2000
TEST = [y for y in range(2015, 2026) if y != 2020]
C6 = ["ab", "h", "tb", "hr", "walk", "hbp"]


def w162(o: np.ndarray, d: np.ndarray, adj_b: float, adj_p: float, g: int, m: float) -> float:
	"""o, d: summed [ab, h, tb, hr, walk, hbp] for and against; adj_*: park/schedule run terms to subtract."""
	def br(x):
		ab, h, tb, hr, bb, hbp = x
		a = h + bb + hbp - hr
		b = m * (1.4 * tb - 0.6 * h - 3 * hr + 0.1 * (bb + hbp))
		return a * b / (b + ab - h) + hr
	rs, ra = br(o) - adj_b, br(d) - adj_p
	e = ((rs + ra) / g) ** 0.287
	return 162 * rs ** e / (rs ** e + ra ** e)


class TeamSeason:
	"""Cumulative sums of one team-season's games so any date split costs O(1)."""

	def __init__(self, x: pd.DataFrame):
		x = x.sort_values("date")
		self.dates = x.date.to_numpy()
		self.o = np.vstack([np.zeros(6), np.cumsum(x[[f"o_{c}" for c in C6]].to_numpy(), 0)])
		self.d = np.vstack([np.zeros(6), np.cumsum(x[[f"d_{c}" for c in C6]].to_numpy(), 0)])
		self.ab = np.r_[0, np.cumsum((x.park_b - x.sb).to_numpy())]
		self.ap = np.r_[0, np.cumsum((x.park_p + x.sp).to_numpy())]
		self.m = float(x.m.iloc[0])

	def w(self, i: int, j: int) -> float:
		"""Games with index in [i, j)."""
		return w162(self.o[j] - self.o[i], self.d[j] - self.d[i], self.ab[j] - self.ab[i], self.ap[j] - self.ap[i], j - i, self.m)

	def idx(self, date) -> int:
		return int(np.searchsorted(self.dates, np.datetime64(date), side="left"))

	def idx_after(self, date) -> int:
		return int(np.searchsorted(self.dates, np.datetime64(date), side="right"))


def wls(X: np.ndarray, y: np.ndarray, w: np.ndarray) -> np.ndarray:
	A = np.column_stack([np.ones(len(y)), X])
	sw = np.sqrt(w)
	return np.linalg.lstsq(A * sw[:, None], y * sw, rcond=None)[0]


def boot(X, y, w, j, seed=2026):
	rng = np.random.default_rng(seed)
	n = len(y)
	b = wls(X, y, w)[j + 1]
	bs = np.array([wls(X[i], y[i], w[i])[j + 1] for i in rng.integers(0, n, (NB, n))])
	return [round(float(b), 3)] + list(np.percentile(bs, [2.5, 97.5]).round(3))


def main() -> None:
	ev = pd.read_parquet(DL / "events.parquet")
	pg = pd.read_parquet(DL / "pg.parquet")
	tg = pd.read_parquet(DL / "tg.parquet")
	pre = pd.read_parquet(RC / "ps_pre.parquet", columns=["season", "team", "player", "pa", "outs", "war_pos_seq", "war_pit_seq"])
	cut = pd.to_datetime([f"{s}{CUT.get(s, 731):04d}" for s in ev.season], format="%Y%m%d")
	ev = ev[(ev.D >= cut - pd.Timedelta(days=GAP)).to_numpy()].reset_index(drop=True)
	rate = pre.groupby(["season", "player"])[["pa", "outs", "war_pos_seq", "war_pit_seq"]].sum()
	rate = pd.DataFrame({"rp": rate.war_pos_seq / (rate.pa + KP), "rq": rate.war_pit_seq / (rate.outs + KQ)})
	tm = pre.groupby(["season", "team"])[["pa", "outs", "war_pos_seq", "war_pit_seq"]].sum()
	lg = pre.groupby("season")[["pa", "outs", "war_pos_seq", "war_pit_seq"]].sum()
	lg_rate = pd.DataFrame({"rp": lg.war_pos_seq / lg.pa, "rq": lg.war_pit_seq / lg.outs})  # unshrunk league mean, as deadline-ledger's control
	tm_rate = pd.DataFrame({"rp": tm.war_pos_seq / tm.pa, "rq": tm.war_pit_seq / tm.outs.clip(1)})
	ts = {k: TeamSeason(v) for k, v in tg.groupby(["season", "team"])}
	pgs = {k: v for k, v in pg.groupby("season")}
	rows = []
	for e in ev.itertuples():
		s, T, D = e.season, e.team, e.D
		lo, hi = D - pd.Timedelta(days=GAP), D + pd.Timedelta(days=GAP)
		P = pgs[s]
		mine = P[P.team == T]
		a, b = mine[mine.date < lo], mine[mine.date > hi]
		sa, sb = a.groupby("player")[["pa", "outs"]].sum(), b.groupby("player")[["pa", "outs"]].sum()
		sa, sb = sa / sa.sum(), sb / sb.sum()
		other = P[P.team != T]
		other_pre = set(other.player[other.date < lo])
		other_post = set(other.player[other.date > hi])
		arr = [p for p in sb.index if p not in sa.index and p in other_pre]
		dep = [p for p in sa.index if p not in sb.index and p in other_post]
		stay = [p for p in sb.index if p not in arr]
		pl = pd.Index(stay + arr + dep)
		act = sb.reindex(pl).fillna(0.0)
		cf = act.copy()
		cf.loc[arr] = 0.0
		for c in ("pa", "outs"):
			cf.loc[stay, c] = act.loc[stay, c] * (1 - sa.loc[dep, c].sum()) / max(1 - sb.loc[arr, c].sum(), 1e-9)
			cf.loc[dep, c] = sa.loc[dep, c]
		dsh = act - cf
		pt = (b.pa.sum() / b.gid.nunique() * 162, b.outs.sum() / b.gid.nunique() * 162)
		r = rate.reindex(pd.MultiIndex.from_arrays([[s] * len(pl), pl])).fillna(0.0).set_index(pl)
		pred = float((r.rp * dsh.pa).sum() * pt[0] + (r.rq * dsh.outs).sum() * pt[1])
		# smear: each mover gets the pre-deadline average of the team he left (arrivals) or of T (departures)
		rs_ = r.copy()
		for p in arr:
			old = a_team = other[(other.player == p) & (other.date < lo)].groupby("team").pa.size().idxmax()
			rs_.loc[p] = tm_rate.loc[(s, a_team)].to_numpy() if (s, a_team) in tm_rate.index else 0.0
		for p in dep:
			rs_.loc[p] = tm_rate.loc[(s, T)].to_numpy()
		pred_sm = float((rs_.rp * dsh.pa).sum() * pt[0] + (rs_.rq * dsh.outs).sum() * pt[1])
		# league-average control: movers at the league's pre-deadline mean rate (only stayers' displacement left)
		rl = r.copy()
		rl.loc[arr + dep] = lg_rate.loc[s].to_numpy()
		pred_lg = float((rl.rp * dsh.pa).sum() * pt[0] + (rl.rq * dsh.outs).sum() * pt[1])
		# team quality proxy from the same rates: the pre-deadline roster's credit per 162 (shares x rates)
		ra_ = rate.reindex(pd.MultiIndex.from_arrays([[s] * len(sa), sa.index])).fillna(0.0).set_index(sa.index)
		q_pre = float((ra_.rp * sa.pa).sum() * pt[0] + (ra_.rq * sa.outs).sum() * pt[1])
		t = ts[(s, T)]
		i_lo, i_hi = t.idx(lo), t.idx_after(hi)
		n = len(t.dates)
		Tpre, Tpost = t.w(0, i_lo), t.w(i_hi, n)
		half = i_lo // 2
		pre_trend = t.w(half, i_lo) - t.w(0, half)
		rows.append({"season": s, "team": T, "D": D, "npre": i_lo, "npost": n - i_hi, "n_arr": len(arr), "n_dep": len(dep), "pred": pred, "pred_smear": pred_sm, "pred_lg": pred_lg, "q_pre": q_pre,
			"Tpre": Tpre, "Tpost": Tpost, "pre_trend": pre_trend, "i_lo": i_lo, "i_hi": i_hi})
	L = pd.DataFrame(rows)
	# team-only regression to the mean on <=2014, all team-seasons, split at each season's median D
	xs, ys, ws = [], [], []
	for (s, T), t in ts.items():
		if s > 2014:
			continue
		Ds = ev.D[ev.season == s]
		if not len(Ds):
			continue
		Dm = Ds.sort_values().iloc[len(Ds) // 2]
		i, j = t.idx(Dm - pd.Timedelta(days=GAP)), t.idx_after(Dm + pd.Timedelta(days=GAP))
		if i >= 20 and len(t.dates) - j >= 20:
			xs.append(t.w(0, i) - 81); ys.append(t.w(j, len(t.dates)) - 81); ws.append(min(i, len(t.dates) - j))
	xs, ys, ws = map(np.array, (xs, ys, ws))
	bb = float((ws * xs * ys).sum() / (ws * xs * xs).sum())
	L["obs"] = L.Tpost - L.Tpre
	prev = pd.read_parquet(RC / "tg_full.parquet", columns=["season", "team", "w_neutral"])
	prev = prev.assign(season=prev.season + 1).set_index(["season", "team"]).w_neutral
	L["prev_w"] = prev.reindex(pd.MultiIndex.from_frame(L[["season", "team"]])).to_numpy()
	L["prev_w"] = L.prev_w.fillna(81.0)
	L["mover_part"] = L.pred - L.pred_lg
	L["obs_adj"] = L.obs - (bb - 1) * (L.Tpre - 81)
	L["w"] = np.minimum(L.npre, L.npost).astype(float)
	prim = (L.pred.abs() >= 0.5).to_numpy()
	test = L.season.isin(TEST).to_numpy()
	out = {"events_used": int(len(L)), "primary": int(prim.sum()), "primary_test": int((prim & test).sum()), "rtm_b": round(bb, 4),
		"sd_pred": round(float(L.pred[prim].std()), 3), "corr(pred, Tpre-81)": round(float(np.corrcoef(L.pred[prim], L.Tpre[prim])[0, 1]), 3),
		"corr(pred, pre_trend)": round(float(np.corrcoef(L.pred[prim], L.pre_trend[prim])[0, 1]), 3)}
	for lab, sel in (("all", prim), ("test", prim & test)):
		d = L[sel]
		y, w = d.obs_adj.to_numpy(), d.w.to_numpy()
		out[f"{lab}: their spec beta"] = boot(d[["pred"]].to_numpy(), y, w, 0)
		out[f"{lab}: smear beta"] = boot(d[["pred_smear"]].to_numpy(), y, w, 0)
		out[f"{lab}: raw obs, no RTM correction"] = boot(d[["pred"]].to_numpy(), d.obs.to_numpy(), w, 0)
		out[f"{lab}: obs ~ pred + Tpre (free)"] = boot(d[["pred", "Tpre"]].to_numpy(), d.obs.to_numpy(), w, 0)
		out[f"{lab}: obs ~ pred + Tpre + pre_trend"] = boot(d[["pred", "Tpre", "pre_trend"]].to_numpy(), d.obs.to_numpy(), w, 0)
		out[f"{lab}: obs ~ pred + Tpre + prev_w + q_pre"] = boot(d[["pred", "Tpre", "prev_w", "q_pre"]].to_numpy(), d.obs.to_numpy(), w, 0)
		out[f"{lab}: league-average control beta (their spec)"] = boot(d[["pred_lg"]].to_numpy(), y, w, 0)
		out[f"{lab}: movers-only part (pred - pred_lg), with pred_lg + Tpre + prev_w + q_pre"] = boot(d[["mover_part", "pred_lg", "Tpre", "prev_w", "q_pre"]].to_numpy(), d.obs.to_numpy(), w, 0)
		out[f"{lab}: smear movers part, same controls"] = boot(np.column_stack([d.pred_smear - d.pred_lg, d[["pred_lg", "Tpre", "prev_w", "q_pre"]].to_numpy()]), d.obs.to_numpy(), w, 0)
		out[f"{lab}: corr(pred, pred_lg)"] = round(float(np.corrcoef(d.pred, d.pred_lg)[0, 1]), 3)
	# placebo: every eligible fake pivot F in one segment (pre: games before D-3; post: after D+3), F >= 30 days
	# from any counted move (weight >= 1%, deadline-ledger's moves table), >= 20 games each side
	mv = pd.read_parquet(DL / "moves.parquet")
	mv = mv[mv.w >= 0.01]
	mvd = {k: v.date.to_numpy() for k, v in mv.groupby(["season", "team"])}
	pl = []
	for r_ in L[prim].itertuples():
		t = ts[(r_.season, r_.team)]
		md = mvd.get((r_.season, r_.team), np.array([], dtype="datetime64[ns]"))
		for seg, (i0, i1) in (("pre", (0, r_.i_lo)), ("post", (r_.i_hi, len(t.dates)))):
			for F in np.unique(t.dates[i0:i1]):
				if len(md) and np.abs((md - F) / np.timedelta64(1, "D")).min() < 30:
					continue
				ia = t.idx(F - np.timedelta64(GAP, "D"))
				ib = t.idx_after(F + np.timedelta64(GAP, "D"))
				ia, ib = max(ia, i0), min(max(ib, i0), i1)
				if ia - i0 >= 20 and i1 - ib >= 20:
					ta, tb = t.w(i0, ia), t.w(ib, i1)
					pl.append({"season": r_.season, "team": r_.team, "seg": seg, "pred": r_.pred, "ta": ta, "tb": tb, "w": min(ia - i0, i1 - ib), "na": ia - i0, "nb": i1 - ib})
	pl = pd.DataFrame(pl)
	pl["obs_adj"] = (pl.tb - pl.ta) - (bb - 1) * (pl.ta - 81)
	pl["test"] = pl.season.isin(TEST)
	rng = np.random.default_rng(1)
	res = {}
	for seed in range(1, 21):
		rng = np.random.default_rng(seed)
		one = pl.groupby(["season", "team"], group_keys=False).apply(lambda g: g.iloc[[rng.integers(len(g))]])
		for lab, sub in (("all", one), ("pre-segment only", one[one.seg == "pre"]), ("post-segment only", one[one.seg == "post"])):
			b1 = wls(sub[["pred"]].to_numpy(), sub.obs_adj.to_numpy(), sub.w.to_numpy().astype(float))[1]
			b2 = wls(sub[["pred", "ta"]].to_numpy(), (sub.tb - sub.ta).to_numpy(), sub.w.to_numpy().astype(float))[1]
			b3 = wls(sub[["pred"]].to_numpy(), (sub.tb - sub.ta).to_numpy(), sub.w.to_numpy().astype(float))[1]
			res.setdefault(lab, []).append((b1, b2, b3, len(sub)))
	for lab, v in res.items():
		v = np.array(v)
		out[f"placebo {lab}: fixed-b beta mean (sd) over 20 seeds"] = [round(float(v[:, 0].mean()), 3), round(float(v[:, 0].std()), 3)]
		out[f"placebo {lab}: free-ta beta"] = [round(float(v[:, 1].mean()), 3), round(float(v[:, 1].std()), 3)]
		out[f"placebo {lab}: no RTM correction"] = [round(float(v[:, 2].mean()), 3), round(float(v[:, 2].std()), 3)]
		out[f"placebo {lab}: n"] = float(v[:, 3].mean())
	# all-candidates version (no seed noise): every eligible fake pivot, weight 1/candidates per event
	pl["cw"] = pl.w / pl.groupby(["season", "team"]).pred.transform("size")
	for lab, sub in (("all", pl), ("pre", pl[pl.seg == "pre"]), ("post", pl[pl.seg == "post"])):
		out[f"placebo all-candidates {lab}: fixed-b beta"] = round(float(wls(sub[["pred"]].to_numpy(), sub.obs_adj.to_numpy(), sub.cw.to_numpy())[1]), 3)
		out[f"placebo all-candidates {lab}: free-ta beta"] = round(float(wls(sub[["pred", "ta"]].to_numpy(), (sub.tb - sub.ta).to_numpy(), sub.cw.to_numpy())[1]), 3)
		out[f"placebo all-candidates {lab}: mean games per side"] = [round(float(sub.na.mean()), 1), round(float(sub.nb.mean()), 1)]
	# implied RTM slope for placebo-length blocks (from the placebo candidates of training seasons)
	tr = pl[pl.season <= 2014]
	bpl = float((tr.cw * (tr.ta - 81) * (tr.tb - 81)).sum() / (tr.cw * (tr.ta - 81) ** 2).sum())
	out["RTM slope implied for placebo blocks (<=2014)"] = round(bpl, 4)
	(HERE / "results/deadline_check.json").write_text(json.dumps(out, indent="\t", default=float) + "\n")
	print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
	main()
