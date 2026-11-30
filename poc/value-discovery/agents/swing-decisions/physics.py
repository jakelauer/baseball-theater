"""P11 contact physics: how much of exit velocity is the batter's bat speed and square contact vs the pitch's speed.

Run from the worktree root after build.py:  python3 poc/value-discovery/agents/swing-decisions/physics.py 2025

Collision physics [memory: Alan Nathan's ball-bat model]: EV = q * v_pitch + (1 + q) * v_bat for a perfectly
square hit, q ~ 0.2. Savant's squared-up metric uses max EV = 1.23 * bat speed + 0.23 * pitch speed [memory].
We estimate the envelope ourselves: the 99th percentile EV in bat-speed x pitch-speed cells, regressed linearly.
Squared-up fraction sq = EV / Emax(bat, pitch). Then per batted ball
    EV = Emax(bs, ps) * sq,  Emax = c0 + b * bs + a * ps
and 'borrowed energy' = a * (ps - league mean ps): the exit velocity the pitcher handed the batter by throwing
harder than average. Its run value uses the league contact-value surface E[LW | EV, LA, spray] (bins, no player
data beyond league fits).
"""
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import names, boot_r, sb  # noqa: E402
import build  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.join(HERE, "scratch")
RES = os.path.join(HERE, "results")


def main():
	season = int(sys.argv[1]) if len(sys.argv) > 1 else 2025
	d = pd.read_parquet(os.path.join(SCR, f"ledger_{season}.parquet"))
	nm = names()
	log = []
	def say(*a):
		s = " ".join(str(t) for t in a)
		print(s)
		log.append(s)
	b = d[d.description.eq("hit_into_play") & d.launch_speed.notna() & d.launch_angle.notna() & d.v.notna()].copy()
	say(f"balls in play {len(b)}; with bat speed {b.bat_speed.notna().sum()} ({b.bat_speed.notna().mean():.1%})")
	b = b[b.bat_speed.notna() & b.release_speed.notna() & (b.bat_speed > 40)].copy()
	# envelope fit
	b["bsb"] = np.floor(b.bat_speed)
	b["psb"] = np.floor(b.release_speed / 2) * 2
	env = b.groupby(["bsb", "psb"]).launch_speed.agg(q=lambda s: s.quantile(0.99), n="size").reset_index()
	env = env[env.n >= 40]
	A = np.column_stack([np.ones(len(env)), env.bsb + 0.5, env.psb + 1.0])
	coef, *_ = np.linalg.lstsq(A, env.q.to_numpy(), rcond=None)
	c0, cb, ca = coef
	say(f"envelope (99th pct EV) = {c0:.1f} + {cb:.3f} * bat speed + {ca:.3f} * pitch speed  (cells n={len(env)}); Savant's memory formula 1.23 / 0.23")
	b["emax"] = c0 + cb * b.bat_speed + ca * b.release_speed
	b["sq"] = b.launch_speed / b.emax
	ps0, bs0, sq0 = b.release_speed.mean(), b.bat_speed.mean(), b.sq.mean()
	em0 = b.emax.mean()
	# per-ball variance decomposition of EV (first order around league means)
	b["t_ps"] = ca * (b.release_speed - ps0) * sq0
	b["t_bs"] = cb * (b.bat_speed - bs0) * sq0
	b["t_sq"] = em0 * (b.sq - sq0)
	ev_dev = b.launch_speed - b.launch_speed.mean()
	for t in ["t_ps", "t_bs", "t_sq"]:
		say(f"per ball: share of EV variance, {t}: cov(term, EV)/var(EV) = {np.cov(b[t], ev_dev)[0, 1] / ev_dev.var():.3f}")
	say(f"per ball: linearisation residual share = {1 - sum(np.cov(b[t], ev_dev)[0, 1] for t in ['t_ps', 't_bs', 't_sq']) / ev_dev.var():.3f}")
	# per player decomposition of mean EV
	for role in ["batter", "pitcher"]:
		g = b.groupby(role)[["launch_speed", "t_ps", "t_bs", "t_sq"]].mean().assign(n=b.groupby(role).size())
		g = g[g.n >= 150]
		dev = g.launch_speed - g.launch_speed.mean()
		parts = {t: np.cov(g[t], dev)[0, 1] / dev.var() for t in ["t_ps", "t_bs", "t_sq"]}
		say(f"{role}s (>=150 BIP, n={len(g)}): share of between-player variance in mean EV from pitch speed {parts['t_ps']:.3f}, bat speed {parts['t_bs']:.3f}, squared-up {parts['t_sq']:.3f}")
		# reliability of each piece, split-half
		h = b.assign(nn=1).groupby([role, "fold"])[["t_ps", "t_bs", "t_sq", "nn"]].sum()
		h0 = h.xs(0, level="fold")
		h1 = h.xs(1, level="fold")
		j = h0.index.intersection(h1.index)
		h0, h1 = h0.loc[j], h1.loc[j]
		ok = (h0.nn >= 100) & (h1.nn >= 100)
		for t in ["t_ps", "t_bs", "t_sq"]:
			r, lo, hi, n = boot_r((h0[t] / h0.nn)[ok], (h1[t] / h1.nn)[ok])
			say(f"  split-half {role} {t}: r={r:.3f} [{lo:.3f},{hi:.3f}] n={n}")
	# run value of borrowed energy: league surface of LW on (EV bin, LA bin, spray), evaluated at the actual EV and
	# at EV minus the borrowed part; bins are 3 mph so interpolate linearly along EV.
	fit = b.assign(spr=b.spr.fillna(1) if "spr" in b else 1)
	sa = np.degrees(np.arctan2(0, 1))  # placeholder to keep numpy import used
	lab = np.clip(np.floor((b.launch_angle + 60) / 5), -1, 27)
	grid_ev = np.arange(40, 125, 1.0)
	tab = b.assign(lab=lab, evi=np.clip(np.round(b.launch_speed), 40, 124)).groupby(["lab", "evi"]).lw_pa.agg(["sum", "size"])
	# smooth along EV within each LA bin (+-3 mph box) to get a dense surface
	surf = {}
	for la, t in tab.groupby(level="lab"):
		t = t.droplevel("lab").reindex(grid_ev, fill_value=0)
		S = np.convolve(t["sum"].to_numpy(), np.ones(7), mode="same")
		N = np.convolve(t["size"].to_numpy(), np.ones(7), mode="same")
		surf[la] = np.where(N > 0, S / np.maximum(N, 1), np.nan)
	def val(la_bins, ev):
		out = np.full(len(ev), np.nan)
		for la in np.unique(la_bins):
			m = la_bins == la
			if la in surf:
				out[m] = np.interp(ev[m], grid_ev, pd.Series(surf[la]).interpolate(limit_direction="both").to_numpy())
		return out
	borrowed_ev = ca * (b.release_speed - ps0) * b.sq
	b["borrowed_runs"] = val(lab.to_numpy(), b.launch_speed.to_numpy()) - val(lab.to_numpy(), (b.launch_speed - borrowed_ev).to_numpy())
	say(f"borrowed-energy runs: league total {b.borrowed_runs.sum():.1f}; SD per ball {b.borrowed_runs.std():.4f}; borrowed EV SD {borrowed_ev.std():.2f} mph")
	g = b.groupby("pitcher").agg(br=("borrowed_runs", "sum"), n=("borrowed_runs", "size"), velo=("release_speed", "mean"))
	g = g[g.n >= 300]
	say(f"pitchers >=300 BIP n={len(g)}: SD of borrowed runs given up {g.br.std():.2f} runs (per season); corr with mean velo of BIP pitches {g.br.corr(g.velo):.3f}")
	# compare with the pitcher's full contact-suppression share (owners.py) and with whiff value of velocity
	sh_path = os.path.join(SCR, f"shares_{season}.parquet")
	if os.path.exists(sh_path):
		sh = pd.read_parquet(sh_path)
		sup = sh.groupby("pitcher").xs_pitcher.sum()
		gg = g.join(sup, how="inner")
		say(f"pitchers: corr(borrowed runs given up, pitcher contact-suppression share [batting-team sign]) {gg.br.corr(gg.xs_pitcher):.3f} n={len(gg)}; "
			f"borrowed runs are {gg.br.std() / gg.xs_pitcher.std():.2f} of the suppression share's SD")
	h = b.assign(nn=1).groupby(["pitcher", "fold"])[["borrowed_runs", "nn"]].sum()
	h0 = h.xs(0, level="fold")
	h1 = h.xs(1, level="fold")
	j = h0.index.intersection(h1.index)
	ok = (h0.loc[j].nn >= 100) & (h1.loc[j].nn >= 100)
	r, lo, hi, n = boot_r((h0.loc[j].borrowed_runs / h0.loc[j].nn)[ok], (h1.loc[j].borrowed_runs / h1.loc[j].nn)[ok])
	say(f"split-half pitcher borrowed runs per BIP r={r:.3f} [{lo:.3f},{hi:.3f}] n={n}")
	# leaderboards: batters by mean squared-up and by bat-speed term; pitchers by borrowed runs given up
	rows = []
	gb = b.groupby("batter").agg(sq=("sq", "mean"), bs=("bat_speed", "mean"), recv=("borrowed_runs", "sum"), n=("sq", "size"))
	gb = gb[gb.n >= 250]
	for col, lab_ in [("sq", "batter mean squared-up fraction"), ("recv", "batter borrowed-energy runs received")]:
		s = gb.sort_values(col, ascending=False)
		for end, part in [("top", s.head(10)), ("bottom", s.tail(10).iloc[::-1])]:
			for rank, (k_, rr) in enumerate(part.iterrows(), 1):
				rows.append(dict(board=lab_, end=end, rank=rank, player=nm.get(k_, str(k_)), mlbam=k_, value=rr[col], bip=int(rr.n)))
	s = g.sort_values("br", ascending=False)
	for end, part in [("most given up", s.head(10)), ("least given up", s.tail(10).iloc[::-1])]:
		for rank, (k_, rr) in enumerate(part.iterrows(), 1):
			rows.append(dict(board="pitcher borrowed-energy runs given up", end=end, rank=rank, player=nm.get(k_, str(k_)), mlbam=k_, value=rr.br, bip=int(rr.n)))
	pd.DataFrame(rows).to_csv(os.path.join(RES, f"physics_leaders_{season}.csv"), index=False, float_format="%.3f")
	open(os.path.join(RES, "physics.log"), "w").write("\n".join(log) + "\n")


if __name__ == "__main__":
	main()
