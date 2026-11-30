"""Consequence for WAR: a wins-free, season-level 'shape' factor on the runs-to-wins step.

Run from the worktree root after drift.py:  python3 -I poc/value-discovery/agents/r2-drift/war_conv.py
Team totals are sums of per-stint rows of the prior study's player_season (WAR earned with that team only).
Predicted wins = G/2 + conversion x credited runs C (replacement wins fixed at REP x G, win-curve's M17),
except 'as built' which keeps per-PA replacement. Fit seasons 1998-2014, test 2015-2025 without 2020.
The shape factor f_s is, per season, the slope across the 30 teams of U (expected wins if a team's runs
scored and allowed per game were paired at random; uses no results) on PythagenPat from the same runs,
divided by its 1998-2014 mean. Nothing in it uses who won.
"""
import json
import pathlib
import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
RNG = np.random.default_rng(5)
REP = 1000 / 4860
T = pd.read_parquet(HERE / "scratch" / "team_season.parquet").set_index(["season", "team"])
ps = pd.read_parquet(W / "player_season.parquet", columns=["season", "team", "raa_pos_seq", "pit_seq", "rep_pos", "rep_pit"])
c = ps.groupby(["season", "team"]).sum()
d = T.join(c, how="inner")
d["C"] = d.raa_pos_seq + d.pit_seq
d["repx"] = d.rep_pos + d.rep_pit - REP * d.G
fs = pd.read_parquet(pathlib.Path(HERE).parent / "full-season" / "scratch" / "team.parquet", columns=["season", "team", "chk_neutral"]).set_index(["season", "team"])
d["nw"] = fs.chk_neutral.reindex(d.index) * d.G / 162 - d.G / 2  # neutral BaseRuns expected wins above .500 (full-season agent's table)
if d.nw.abs().max() < 2:
	d["nw"] = fs.chk_neutral.reindex(d.index) * d.G - d.G / 2
season = d.index.get_level_values("season")
lg = d.groupby(level="season")
rpg = lg.RS.sum() * 2 / lg.G.sum()
d["rpw"] = season.map(2 * rpg / rpg**0.287)
d["r_hi"] = season.map(rpg / 2 / 8.9)  # league runs per half inning (8.9 half innings batted per team-game, approximation)
B = 0.895  # win-curve's fitted extra half innings pitched over batted per win (<=2014)
d["wd"] = d.W - d.G / 2
d["x9"] = d.E0b - d.G / 2
d["u"] = d.U - d.G / 2
f = lg.apply(lambda t: (t.x9 * t.u).sum() / (t.x9**2).sum())
fbar = f[f.index <= 2014].mean()
f3 = f.rolling(3, min_periods=1).mean()  # this and the two previous seasons (2020 absent)
# pooled alternative: one factor per era would be tuning on the test seasons, so not used
d["f"] = season.map(f / fbar)
d["f3"] = season.map(f3 / fbar)
print("shape factor by season (1.0 = 1998-2014 mean):")
print((f / fbar).round(3).to_string())
pre = (season <= 2014)
post = ~pre
k3 = 1 / (d.rpw + d.r_hi * B)
conv = {
	"K0 as built (0.93/rpw, per-PA replacement)": (0.9299 / d.rpw, True),
	"K3 structural (win-curve), no shape factor": (k3, False),
	"K3 x shape factor (season)": (k3 * d.f, False),
	"K3 x shape factor (3-season mean)": (k3 * d.f3, False),
}
# level fitted on <=2014 real wins for the shape version (one constant)
p0 = (k3 * d.f3 * d.C)
lvl = float((p0[pre] * d.wd[pre]).sum() / (p0[pre] ** 2).sum())
conv["K3 x shape factor (3-season mean) x level fitted <=2014 on real wins"] = (k3 * d.f3 * lvl, False)
res = {"fbar": float(fbar), "level": lvl, "shape_factor": (f / fbar).round(4).to_dict()}


def sl(p, y):
	return float((p * y).sum() / (p * p).sum())


print(f"\n{'conversion':72s} slope98-14  slope15-25 (95% CI)      RMSE real  RMSE neutral  (held out, wins per team-season)")
for k, (cv, oldrep) in conv.items():
	p = (cv * d.C + (d.repx if oldrep else 0)).to_numpy()
	y, nw = d.wd.to_numpy(), d.nw.to_numpy()
	ip = np.where(post)[0]
	bs = [sl(p[i], y[i]) for i in (RNG.choice(ip, len(ip)) for _ in range(2000))]
	lo, hi = np.percentile(bs, [2.5, 97.5])
	r = dict(slope_pre=sl(p[pre], y[pre]), slope_post=sl(p[post], y[post]), ci=[lo, hi], rmse_real=float(np.sqrt(((p - y)[post] ** 2).mean())), rmse_neutral=float(np.sqrt(((p - nw)[post] ** 2).mean())),
		rmse_real_pre=float(np.sqrt(((p - y)[pre] ** 2).mean())), rmse_neutral_pre=float(np.sqrt(((p - nw)[pre] ** 2).mean())), slope_neutral_post=sl(p[post], nw[post]))
	res[k] = r
	print(f"{k:72s} {r['slope_pre']:.3f}       {r['slope_post']:.3f} ({lo:.3f}, {hi:.3f})   {r['rmse_real']:.2f}       {r['rmse_neutral']:.2f}    [pre: real {r['rmse_real_pre']:.2f} neutral {r['rmse_neutral_pre']:.2f}; neutral-on-pred slope post {r['slope_neutral_post']:.3f}]")
json.dump(res, open(HERE / "results" / "war_conv.json", "w"), indent=1, default=float)

# paired bootstrap (same resampled team-seasons) of the held-out slope gain from the shape factor
pa_ = (k3 * d.C).to_numpy()
pb_ = (k3 * d.f * d.C).to_numpy()
y = d.wd.to_numpy()
ip = np.where(post)[0]
gain = [sl(pb_[i], y[i]) - sl(pa_[i], y[i]) for i in (RNG.choice(ip, len(ip)) for _ in range(2000))]
# the factor has one value per season, so also resample whole seasons
ys = sorted(set(season[post]))
idx = {s: np.where(season == s)[0] for s in ys}
gain_s = []
for _ in range(2000):
	i = np.concatenate([idx[s] for s in RNG.choice(ys, len(ys))])
	gain_s.append(sl(pb_[i], y[i]) - sl(pa_[i], y[i]))
print("\nheld-out slope gain from the shape factor: %.3f; team-season bootstrap (%.3f, %.3f); whole-season bootstrap (%.3f, %.3f)" % (
	sl(pb_[post], y[post]) - sl(pa_[post], y[post]), *np.percentile(gain, [2.5, 97.5]), *np.percentile(gain_s, [2.5, 97.5])))
res["gain"] = dict(point=sl(pb_[post], y[post]) - sl(pa_[post], y[post]), ci_team=list(np.percentile(gain, [2.5, 97.5])), ci_season=list(np.percentile(gain_s, [2.5, 97.5])))
json.dump(res, open(HERE / "results" / "war_conv.json", "w"), indent=1, default=float)
