"""Does the measured per-play rule (pitcher charged the contact-expected pot from exit velocity, launch
angle, spray and distance; fielders the rest) clear the defence behind the pitcher, where no fixed phi can?
2024-2025, Retrosheet balls in play joined to Statcast (same join as adv_a_statcast.py).
Instruments: team OAA per BIP (Statcast) and staff-mates' pot rate (D_other). Bootstrap over team-seasons.
Run from the worktree root: python3 -I poc/value-discovery/agents/adv-follow/adv_c_measured.py"""
import glob
import json
import sys
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, "poc/value-discovery/agents/adv-follow")
import adv_common as C  # noqa: E402
from adv_c import NAMES  # noqa: E402  (adv_c runs its own analysis on import; cheap)

RNG = np.random.default_rng(17)
SC = "poc/value-discovery/data/savant_pitch/"
SCOLS = ["game_date", "game_type", "batter", "pitcher", "inning", "inning_topbot", "at_bat_number", "events", "launch_speed", "launch_angle", "hc_x", "hc_y", "hit_distance_sc", "stand", "game_pk"]
reg = C.register()
tabsrc = []
for y in range(1998, 2015):
	e = pd.read_parquet(C.WAR / "events" / f"{y}.parquet", columns=["bip", "bat_f", "bbt", "s_pre", "dre"])
	tabsrc.append(e[(e.bip == 1) & (e.bat_f != 1)])
tab = pd.concat(tabsrc).groupby(["bbt", "s_pre"]).dre.mean().rename("e")
rows = []
for season in (2024, 2025):
	r = pd.read_parquet(C.WAR / "events" / f"{season}.parquet", columns=["season", "gid", "date", "inning", "top_bot", "batter", "pitcher", "pitteam", "pa", "bip", "bat_f", "bbt", "s_pre", "dre"])
	r = r[r.pa == 1].copy()
	g = sorted(r.gid.unique())
	r["gpar"] = r.gid.map({k: i % 2 for i, k in enumerate(g)})
	r["k"] = r.groupby(["gid", "inning", "top_bot", "batter", "pitcher"]).cumcount()
	if season == 2025:
		s = pd.read_parquet(SC + "2025.parquet", columns=SCOLS)
	else:
		s = pd.concat([pd.read_parquet(f, columns=SCOLS) for f in sorted(glob.glob(SC + f"raw/{season}-*.parquet"))], ignore_index=True)
	s = s[(s.game_type == "R") & s.events.notna()].copy()
	for c in ["batter", "pitcher", "inning", "at_bat_number"]:
		s[c] = pd.to_numeric(s[c]).astype(np.int64)
	for c in ["launch_speed", "launch_angle", "hc_x", "hc_y", "hit_distance_sc"]:
		s[c] = pd.to_numeric(s[c], errors="coerce").astype(float)
	s["date"] = pd.to_datetime(s.game_date).dt.strftime("%Y%m%d").astype(np.int64)
	s["half"] = (s.inning_topbot.astype(str) == "Bot").astype(int)
	s = s.drop_duplicates(["game_pk", "at_bat_number"]).sort_values(["game_pk", "at_bat_number"])
	s["k"] = s.groupby(["game_pk", "inning", "half", "batter", "pitcher"]).cumcount()
	s["batter_r"], s["pitcher_r"] = s.batter.map(reg), s.pitcher.map(reg)
	key = ["date", "inning", "half", "batter_r", "pitcher_r", "k"]
	r = r.rename(columns={"top_bot": "half", "batter": "batter_r", "pitcher": "pitcher_r"})
	r, s = r[~r.duplicated(key, keep=False)], s[~s.duplicated(key, keep=False)]
	m = r.merge(s[key + ["launch_speed", "launch_angle", "hc_x", "hc_y", "hit_distance_sc", "stand"]], on=key, how="left")
	rows.append(m[(m.bip == 1) & (m.bat_f != 1)])
b = pd.concat(rows, ignore_index=True)
b["pot"] = -(b.dre - b.join(tab, on=["bbt", "s_pre"]).e)
b = b.dropna(subset=["pot"])
b["pot"] -= b.groupby("season").pot.transform("mean")
ok = b.launch_speed.notna() & b.launch_angle.notna() & b.hc_x.notna()
print("BIP", len(b), "with measured contact", round(ok.mean(), 4))
sp = np.degrees(np.arctan2(b.hc_x - 125.42, 198.27 - b.hc_y))
b["spray"] = np.where(b.stand == "L", -sp, sp)
b["dist"] = b.hit_distance_sc.fillna(b.hit_distance_sc.median())
X = np.column_stack([b.launch_speed / 8.0, b.launch_angle / 8.0, b.spray / 10.0, b.dist / 30.0])
b["phat"] = 0.0
for f in (0, 1):
	fit = np.flatnonzero(ok.to_numpy() & (b.gpar.to_numpy() != f))
	app = np.flatnonzero(ok.to_numpy() & (b.gpar.to_numpy() == f))
	t = cKDTree(X[fit])
	_, nn = t.query(X[app], k=40)
	b.iloc[app, b.columns.get_loc("phat")] = b.pot.to_numpy()[fit][nn].mean(axis=1)
print("out-of-fold share of pot variance explained by measured contact:", round(1 - ((b.pot - b.phat)[ok] ** 2).mean() / (b.pot[ok] ** 2).mean(), 3))
p = b.groupby(["season", "pitteam", "pitcher_r"]).agg(raw=("pot", "sum"), con=("phat", "sum"), n=("pot", "size")).reset_index()
t = p.groupby(["season", "pitteam"]).agg(T=("raw", "sum"), N=("n", "sum"))
p = p.join(t, on=["season", "pitteam"])
p["D_other"] = (p["T"] - p.raw) / (p.N - p.n)
oaa = []
for y in (2024, 2025):
	o = pd.read_csv(C.WAR / "savant" / f"oaa_{y}.csv", encoding="utf-8-sig")
	o = o[o.display_team_name != "---"]
	for name, val in o.groupby("display_team_name").outs_above_average.sum().items():
		code = NAMES[name]
		for cd in (code if isinstance(code, tuple) else (code,)):
			oaa.append({"season": y, "pitteam": cd, "oaa": val})
p = p.merge(pd.DataFrame(oaa), on=["season", "pitteam"], how="left")
p["oaa_rate"] = p.oaa / p.N
p = p[(p.n >= 100) & p.oaa_rate.notna()]
print("pitcher-team-seasons", len(p), "team-seasons", p[["season", "pitteam"]].drop_duplicates().shape[0])


def slope(x, ycol, inst):
	w = x.n.to_numpy(float)
	z = x[inst].to_numpy()
	z = z - np.average(z, weights=w)
	yv = (x[ycol] / x.n).to_numpy() if ycol in ("raw", "con") else x[ycol].to_numpy()
	return float(np.average(z * yv, weights=w) / np.average(z * z, weights=w))


p["asc1"] = p.raw / p.n - p["T"] / p.N   # as coded, phi = 1
p["asc465"] = p.raw / p.n - 0.465 * p["T"] / p.N
keys = (p.season.astype(str) + p.pitteam).to_numpy()
u, inv = np.unique(keys, return_inverse=True)
grp = [np.flatnonzero(inv == i) for i in range(len(u))]
out = {}
for inst in ("oaa_rate", "D_other"):
	for col, lab in (("raw", "no split (phi=0)"), ("asc465", "as coded, phi=0.465"), ("asc1", "as coded, phi=1"), ("con", "measured contact only")):
		est = slope(p, col, inst)
		bs = [slope(p.iloc[np.concatenate([grp[i] for i in RNG.integers(0, len(u), len(u))])], col, inst) for _ in range(500)]
		out[f"{inst}|{lab}"] = {"slope": est, "ci90": [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))]}
		print(inst, lab, round(est, 3), [round(v, 3) for v in out[f"{inst}|{lab}"]["ci90"]])
json.dump(out, open(C.HERE / "results" / "c_measured.json", "w"), indent=1)
