"""Split C, T2 identification by period: the phi that makes a pitcher's credit blind to the
defence behind him.

A pitcher's credited pot is pot_i - phi * bip_i * T (T = his team's pot rate). Regress both
pieces on D_other (the pot rate of his staff-mates' balls in play, same team and season, so it
measures the fielders and park behind him without his own balls): the credited slope is
b0 - phi * bT, which is zero at phi0 = b0 / bT. Bootstrap over pitcher-seasons. Fit period
1998-2014 and test period 2015-2025 reported separately (2020 dropped). Also: each fielder's
plays-made rating per chance on his staff's ball-in-play quality measured in other seasons
(a rating that is purely his should not move with it), with an interval.
Run: python3 -I poc/value-discovery/agents/follow-value/c_extra.py
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lib  # noqa: E402
import split_c  # noqa: E402


def main() -> None:
	c = split_c.load()
	pb = split_c.pitcher_bbt(c)
	del c
	fl = split_c.fielders()
	base, _ = split_c.credits(pb, fl, {"G": 0.0, "F": 0.0, "L": 0.0})
	t = base.groupby(["season", "team"])[["raw", "n"]].sum().rename(columns={"raw": "TR", "n": "TN"})
	x = base.join(t, on=["season", "team"])
	x["D_other"] = (x.TR - x.raw) / (x.TN - x.n)
	x["trate"] = x.TR / x.TN
	x["y"] = x.raw / x.n
	x = x[(x.n >= 150) & (x.season != 2020)]
	out = {}
	for label, (a, b) in (("fit_1998_2014", lib.TRAIN), ("test_2015_2025", lib.TEST), ("all", (1998, 2025))):
		d = x[(x.season >= a) & (x.season <= b)]
		dv, yv, tv, w = d.D_other.to_numpy(), d.y.to_numpy(), d.trate.to_numpy(), d.n.to_numpy()

		def phi0(i):
			vx = lib.wcov(dv[i], dv[i], w[i])
			return (lib.wcov(dv[i], yv[i], w[i]) / vx) / (lib.wcov(dv[i], tv[i], w[i]) / vx)
		r = lib.rng(61)
		bs = [phi0(r.integers(0, len(d), len(d))) for _ in range(1000)]
		allidx = np.arange(len(d))
		out[label] = {"phi_zero_slope": phi0(allidx), "ci90": [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))], "pitcher_seasons": int(len(d))}
		print(label, out[label], flush=True)
	# fielder rating vs staff quality (other seasons), with bootstrap over fielder-seasons
	g = base.groupby(["season", "player"])[["raw", "n"]].sum()
	tot = g.groupby(level="player").transform("sum")
	q = ((tot.raw - g.raw) / (tot.n - g.n).where(tot.n - g.n >= 300)).rename("q").reset_index()
	st = base.merge(q, on=["season", "player"]).dropna(subset=["q"])
	sq = ((st.q * st.n).groupby([st.season, st.team]).sum() / st.n.groupby([st.season, st.team]).sum()).rename("SQ")
	f = fl.copy()
	f["team"] = f.team.astype(str)
	f = f.join(sq, on=["season", "team"]).dropna(subset=["SQ"])
	f = f[(f.chances >= 150) & (f.season != 2020)]
	xv, yv, w = f.SQ.to_numpy(), (f.tz / f.chances).to_numpy(), f.chances.to_numpy()
	r = lib.rng(62)
	bs = [lib.wcov(xv[i], yv[i], w[i]) / lib.wcov(xv[i], xv[i], w[i]) for i in (r.integers(0, len(f), len(f)) for _ in range(1000))]
	sd_sq = float(np.sqrt(lib.wcov(xv, xv, w)))
	out["fielder_tz_per_chance_on_staff_quality"] = {"slope": lib.wcov(xv, yv, w) / lib.wcov(xv, xv, w), "ci90": [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))],
		"fielder_seasons": int(len(f)), "sd_staff_quality_runs_per_bip": sd_sq, "mean_chances": float(f.chances.mean())}
	print(out["fielder_tz_per_chance_on_staff_quality"])
	lib.save("c_phi_zero_slope", out)


if __name__ == "__main__":
	main()
