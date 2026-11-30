"""Adversarial check of follow-value's phi result, independent code.

pot (defence's view) on each ball in play (no HR, pitchers batting excluded) = -(dre - E[dre | batted-ball
type, base-out state]), the table pooled over 1998-2014, centred per season.
Two allocation forms, each conserving the team pot:
  as coded (prior study): pitcher keeps his own pot - phi x his BIP x the team's pot rate;
  per play: pitcher keeps (1 - phi) x his own pot (fielders get phi of each of his balls).
Instrument 1 (follow-value's): D_other = staff-mates' pot rate, same team-season.
Instrument 2 (independent of the staff's balls): Statcast team outs above average per ball in play
  (sum over single-team players; traded players' '---' rows cannot be placed and are left out), 2016-2025 excl. 2020.
phi0 = the phi where the pitcher's credited pot per BIP has zero slope on the instrument. Bootstrap over
team-seasons (the instrument is a team-level quantity), 500 draws, 90% intervals.
Run from the worktree root: python3 -I poc/value-discovery/agents/adv-follow/adv_c.py"""
import json
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "poc/value-discovery/agents/adv-follow")
import adv_common as C  # noqa: E402

RNG = np.random.default_rng(13)
NAMES = {"Angels": "ANA", "Astros": "HOU", "Athletics": ("OAK", "ATH"), "Blue Jays": "TOR", "Braves": "ATL", "Brewers": "MIL", "Cardinals": "SLN", "Cubs": "CHN",
	"D-backs": "ARI", "Dodgers": "LAN", "Giants": "SFN", "Guardians": "CLE", "Indians": "CLE", "Mariners": "SEA", "Marlins": "MIA", "Mets": "NYN", "Nationals": "WAS",
	"Orioles": "BAL", "Padres": "SDN", "Phillies": "PHI", "Pirates": "PIT", "Rangers": "TEX", "Rays": "TBA", "Red Sox": "BOS", "Reds": "CIN", "Rockies": "COL",
	"Royals": "KCA", "Tigers": "DET", "Twins": "MIN", "White Sox": "CHA", "Yankees": "NYA"}

parts = []
for y in range(1998, 2026):
	if y == 2020:
		continue
	d = pd.read_parquet(C.WAR / "events" / f"{y}.parquet", columns=["season", "pitteam", "pitcher", "bat_f", "bip", "bbt", "s_pre", "dre"])
	parts.append(d[(d.bip == 1) & (d.bat_f != 1)])
b = pd.concat(parts, ignore_index=True)
tab = b[b.season <= 2014].groupby(["bbt", "s_pre"]).dre.mean()
b["pot"] = -(b.dre - b.join(tab.rename("e"), on=["bbt", "s_pre"]).e.fillna(b.groupby(["bbt", "s_pre"]).dre.transform("mean")))
b["pot"] -= b.groupby("season").pot.transform("mean")
p = b.groupby(["season", "pitteam", "pitcher"]).agg(raw=("pot", "sum"), n=("pot", "size")).reset_index()
t = p.groupby(["season", "pitteam"]).agg(T=("raw", "sum"), N=("n", "sum"))
p = p.join(t, on=["season", "pitteam"])
p["D_other"] = (p["T"] - p.raw) / (p.N - p.n)
p = p[p.n >= 100]
print("BIP", len(b), "pitcher-team-seasons with 100+ BIP", len(p))

# team OAA per BIP
oaa = []
for y in range(2016, 2026):
	if y == 2020:
		continue
	o = pd.read_csv(C.WAR / "savant" / f"oaa_{y}.csv", encoding="utf-8-sig")
	o = o[o.display_team_name != "---"]
	g = o.groupby("display_team_name").outs_above_average.sum()
	for name, val in g.items():
		code = NAMES[name]
		for cd in (code if isinstance(code, tuple) else (code,)):
			oaa.append({"season": y, "pitteam": cd, "oaa": val})
oaa = pd.DataFrame(oaa)
p = p.merge(oaa, on=["season", "pitteam"], how="left")
p["oaa_rate"] = p.oaa / p.N
print("OAA matched pitcher-seasons 2016+:", int(p.oaa_rate.notna().sum()), "of", int(((p.season >= 2016)).sum()))


def slopes(x, inst, form):
	"""Return (a, b): credited rate slope on inst = a - phi*b, weighted by BIP."""
	w = x.n.to_numpy(float)
	z = x[inst].to_numpy()
	zc = z - np.average(z, weights=w)
	vz = np.average(zc * zc, weights=w)
	raw = (x.raw / x.n).to_numpy()
	ref = (x["T"] / x.N).to_numpy() if form == "as_coded" else raw
	a = np.average(zc * raw, weights=w) / vz
	bb = np.average(zc * ref, weights=w) / vz
	return a, bb


def phi0(x, inst, form, nboot=500):
	a, bb = slopes(x, inst, form)
	keys = (x.season.astype(str) + x.pitteam).to_numpy()
	u, inv = np.unique(keys, return_inverse=True)
	groups = [np.flatnonzero(inv == i) for i in range(len(u))]
	bs = []
	for _ in range(nboot):
		idx = np.concatenate([groups[i] for i in RNG.integers(0, len(u), len(u))])
		aa, bbb = slopes(x.iloc[idx], inst, form)
		bs.append(aa / bbb)
	return {"phi0": a / bb, "ci90": [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))], "slope_at_0": a, "slope_at_1": a - bb,
		"slope_at_0.465": a - 0.465 * bb, "pitcher_seasons": int(len(x))}


out = {}
for label, (lo, hi) in (("fit_1998_2014", (1998, 2014)), ("test_2015_2025", (2015, 2025))):
	x = p[(p.season >= lo) & (p.season <= hi)]
	for form in ("as_coded", "per_play"):
		out[f"{label}|D_other|{form}"] = phi0(x, "D_other", form)
x = p[p.oaa_rate.notna()]
for form in ("as_coded", "per_play"):
	out[f"2016_2025|team_OAA|{form}"] = phi0(x, "oaa_rate", form)
# how much of the D_other variance is the defence (as OAA sees it)? correlation between the two instruments, team level
tt = p.drop_duplicates(["season", "pitteam"])
tm = b.groupby(["season", "pitteam"]).pot.mean().rename("team_pot").reset_index().merge(oaa, on=["season", "pitteam"])
tm = tm.merge(b.groupby(["season", "pitteam"]).size().rename("N").reset_index(), on=["season", "pitteam"])
out["corr_team_pot_rate_vs_team_OAA_rate"] = float(np.corrcoef(tm.team_pot, tm.oaa / tm.N)[0, 1])
for k, v in out.items():
	print(k, {a: (round(c, 4) if isinstance(c, float) else c) for a, c in v.items()} if isinstance(v, dict) else round(v, 3))
json.dump(out, open(C.HERE / "results" / "c_phi.json", "w"), indent=1, default=float)
