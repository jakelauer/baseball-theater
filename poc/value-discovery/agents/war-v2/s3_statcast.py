"""WAR v2, stage 3: the Statcast-era pieces (2024 and 2025, the seasons with complete Savant pitch data).

(1) Ball-in-play rule. Uses play-validate-bip's cross-fitted stage table, built by its own
    code into this folder's scratch by s3a_stages.py (run that first). For every tracked ball that
    stayed in the park:
        fielder play  RF = (out made - chance of an out) x (value of a hit - value of an out)
    Fielders get RF, allocated by play-validate-bip's variant B (`fielder_long` in its
    04_analysis.py, copied here: the fielder who makes the out gets the whole (1 - p); on a ball
    that falls each fielder is debited his own chance p_j). The pitcher on the mound gives up
    exactly RF on that ball, so he is left with what the contact was worth plus placement and
    hit detail (play-validate-bip's "physics-2"). Following adv-bip, the park part of RF is
    taken out of the fielders first (rate per ball measured on VISITING defences only, shrunk);
    it stays with the pitcher, whose run-park term already covers the park, so the park is
    still booked once. Park rates are per season (one season of visitors each).
    Conserving per ball: fielders' credit + pitcher's give-up = 0.

(2) Framing (each season zone-model has fitted: 2025, and 2024 once its refit landed). Uses zone-model's joint model output (agents/zone-model/scratch/
    catcher_2025.parquet, taken.parquet): each catcher's runs from called strikes, with umpire,
    pitcher and batter effects already separated. The catcher gets his rate on every taken pitch
    he received; the pitcher who threw that pitch gives up the same amount. Zero-sum per pitch.
    The umpire part is not booked (zone-model's team net is 0.3 runs SD).

Run from the worktree root:  python3 -I poc/value-discovery/agents/war-v2/s3_statcast.py
Writes scratch/sc_fld_<season>.parquet, sc_pit_<season>.parquet, fr_cat_<season>.parquet, fr_pit_<season>.parquet.
"""
from __future__ import annotations

import glob
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SCR = HERE / "scratch"
YEARS = (2024, 2025)
FR_YEARS = (2024, 2025)  # seasons zone-model has fitted


def bip(year: int) -> None:
	f = SCR / f"stages_{year}.parquet"
	if not f.exists():
		f = AG / "play-validate-bip" / "scratch" / f"stages_{year}.parquet"
	d = pd.read_parquet(f)
	d = d[d.inpark].reset_index(drop=True)
	delta = (d.vh - d.vo).to_numpy()
	made = d.made.to_numpy().astype(float)
	p = d.p.to_numpy()
	rf = (made - p) * delta
	pj = d[[f"p{j}" for j in range(1, 10)]].to_numpy()
	firstf = d.firstf.fillna(0).astype(int).to_numpy()
	# variant B per fielder; an out with no first fielder recorded is spread by chance
	madej = np.zeros_like(pj)
	for j in range(1, 10):
		madej[:, j - 1] = (made == 1) & (firstf == j)
	no_ff = (made == 1) & (madej.sum(axis=1) == 0)
	share = pj / np.where(pj.sum(axis=1) > 0, pj.sum(axis=1), 1.0)[:, None]
	flat = np.full_like(pj, 1 / 9.0)
	share = np.where((pj.sum(axis=1) > 0)[:, None], share, flat)
	madej[no_ff] = share[no_ff]
	credB = (madej * (1 - p)[:, None] - (1 - made)[:, None] * pj) * delta[:, None]
	fix = rf - credB.sum(axis=1)  # rounding of p vs sum p_j
	credB += fix[:, None] * share
	assert np.abs(credB.sum(axis=1) - rf).max() < 1e-9

	# park part of fielder play: visiting defences only, shrunk toward the league (adv-bip's method)
	home = d.gid.str[:3].to_numpy()
	vis = d.pitteam.to_numpy() != home
	g = pd.DataFrame({"home": home[vis], "rf": rf[vis]}).groupby("home").rf.agg(["mean", "size"])
	s2 = float(np.var(rf[vis]))
	grand = float(rf[vis].mean())
	tau2 = max(float(np.var(g["mean"])) - float((s2 / g["size"]).mean()), 0.0)
	rate = grand + (g["mean"] - grand) * tau2 / (tau2 + s2 / g["size"])
	print(year, "park part of fielder play, per ball: true SD %.4f runs (chance alone %.4f); most hurt %s, most helped %s" % (tau2 ** 0.5, float((s2 / g["size"]).mean()) ** 0.5, rate.idxmin(), rate.idxmax()))
	park = pd.Series(home).map(rate).fillna(grand).to_numpy()
	adj = rf - park
	adj -= adj.mean()  # league-centred, so fielders sum to zero over the season
	credB += (adj - rf)[:, None] * share
	assert np.abs(credB.sum(axis=1) - adj).max() < 1e-9
	print("fielder play per team-season SD: raw %.1f runs, park-adjusted %.1f" % (pd.Series(rf).groupby(d.pitteam).sum().std(), pd.Series(adj).groupby(d.pitteam).sum().std()))

	parts = []
	for j in range(1, 10):
		who = d.pitcher if j == 1 else d[f"f{j}"]
		parts.append(pd.DataFrame({"gid": d.gid, "team": d.pitteam, "player": who, "pos": j, "sc_fld": credB[:, j - 1]}))
	fl = pd.concat(parts).groupby(["gid", "team", "player", "pos"], sort=False).sc_fld.sum().reset_index()
	fl.to_parquet(SCR / f"sc_fld_{year}.parquet", index=False)
	pt = pd.DataFrame({"gid": d.gid, "team": d.pitteam, "player": d.pitcher, "sc_give": adj, "sc_n": 1}).groupby(["gid", "team", "player"], sort=False).sum().reset_index()
	pt.to_parquet(SCR / f"sc_pit_{year}.parquet", index=False)
	print("balls %d; fielders' total %.3f; pitchers' give-up total %.3f" % (len(d), fl.sc_fld.sum(), pt.sc_give.sum()))


def framing(year: int) -> None:
	zm = AG / "zone-model" / "scratch"
	if not (zm / f"catcher_{year}.parquet").exists():
		print(year, "zone-model output missing: no framing rows written")
		return
	cat = pd.read_parquet(zm / f"catcher_{year}.parquet")
	rate = (cat.catcher / cat.takes).rename("rate")
	t = pd.read_parquet(zm / "taken.parquet", columns=["season", "gid", "inning_topbot", "pitcher", "fielder_2"])
	t = t[t.season == year]
	t = t.join(rate, on="fielder_2")
	t["rate"] = t.rate.fillna(0.0)
	games = pd.read_parquet(SCR / "games.parquet").set_index("gid")
	t = t[t.gid.isin(games.index)]
	t["team"] = np.where(t.inning_topbot == "Top", t.gid.map(games.hometeam), t.gid.map(games.visteam))
	reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(WAR / "register" / "people-*.csv")))])
	reg = reg.dropna().drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro
	t["cat"] = t.fielder_2.map(reg)
	t["pit"] = t.pitcher.map(reg)
	miss = t.cat.isna() | t.pit.isna()
	print("%d framing: taken pitches %d, without a Retrosheet id %d (dropped, both sides)" % (year, len(t), int(miss.sum())))
	t = t[~miss]
	# zone-model's game id is occasionally the wrong half of a doubleheader: a pitch counts only where
	# both its catcher and its pitcher have a row in that game for that team; otherwise try the other
	# game of the day, and if that fails too drop the pitch on both sides (so the move stays zero-sum).
	fk = pd.read_parquet(SCR / "rows_fld.parquet", columns=["gid", "team", "player", "pos", "season"])
	fk = fk[(fk.season == year) & (fk.pos == 2)]
	pk = pd.read_parquet(SCR / "rows_pit.parquet", columns=["gid", "team", "player", "season"])
	pk = pk[pk.season == year]
	fset = set(zip(fk.gid, fk.team, fk.player))
	pset = set(zip(pk.gid, pk.team, pk.player))
	ok = lambda gid: np.array([(g, tm, c) in fset and (g, tm, p) in pset for g, tm, c, p in zip(gid, t.team, t.cat, t.pit)])
	good = ok(t.gid)
	alt = t.gid.str[:-1] + t.gid.str[-1].map({"1": "2", "2": "1", "0": "0"})
	good_alt = ~good & ok(alt)
	t["gid"] = np.where(good_alt, alt, t.gid)
	print("  pitches moved to the other game of a doubleheader %d, dropped %d" % (int(good_alt.sum()), int((~good & ~good_alt).sum())))
	t = t[good | good_alt].copy()
	t["rate"] -= t.rate.mean()  # league-centred over the pitches actually booked: the average catcher is zero
	c = t.groupby(["gid", "team", "cat"]).rate.agg(fr_cat="sum", fr_takes="size").reset_index().rename(columns={"cat": "player"})
	p = t.groupby(["gid", "team", "pit"]).rate.sum().rename("fr_give").reset_index().rename(columns={"pit": "player"})
	c.to_parquet(SCR / f"fr_cat_{year}.parquet", index=False)
	p.to_parquet(SCR / f"fr_pit_{year}.parquet", index=False)
	cs = c.groupby("player")[["fr_cat", "fr_takes"]].sum()
	print("  catchers' total %.2f runs, pitchers' give-up %.2f; catcher-season SD %.2f runs all, %.2f for the %d with 4,000+ takes" % (c.fr_cat.sum(), p.fr_give.sum(), cs.fr_cat.std(), cs.fr_cat[cs.fr_takes >= 4000].std(), int((cs.fr_takes >= 4000).sum())))


if __name__ == "__main__":
	for y in YEARS:
		bip(y)
	for y in FR_YEARS:
		framing(y)
