"""Pitch drain, steps 4-7: the conserving credit ledger for bullpen load, with checks.

Run from the worktree root (after fatigue.py and hitters.py):
    python3 poc/value-discovery/agents/pitch-drain/credit.py

THE RULE (all amounts in runs; + is good for the player's team)
  A pitching team's "player-made bullpen load" on a day, in pitches above average:
     starter : (league-season mean starter outs - his outs) x league pitches per reliever out
     reliever: his pitches - his outs x league pitches per reliever out
  (game length, e.g. extra innings, is nobody's and is left out.)
  A game's fatigue shift  D = k1 x load(yesterday) + k23 x (load(2 days ago) + load(3 days ago)),
  k1, k23 = runs allowed per bullpen pitch, estimated on 1998-2014 (fatigue.py, model A2).
  Four ledger lines per game with shift D, pitching team B, batting team C:
   1. B's pitchers in that game are excused +D (split by batters faced): judged against the tired baseline.
   2. C's batters in that game give back -D (split by PA): part of what they did was a gift.
   3. B's pitchers who made the load are charged -D in total (each by his share of the load).
      A starter who went deep has negative load, so this line PAYS him: the mirror credit.
   4. The hitters who drained those pitches (the earlier opponents, team A) get +k x the bullpen
      pitches their PAs caused (hitters.py: pitches above average x the measured share that lands
      on the bullpen).  What is left of line 2 (the part of the load B's own pitchers and manager
      made) goes to a "context" line: C faced a weakened opponent, a schedule effect, nobody's credit.
  Lines 1+3 cancel inside team B.  Lines 2+4+context cancel across the league, and inside the team
  whenever the drainers and the later batters are the same club (the usual case inside a series).
"""
from __future__ import annotations

import zipfile

import numpy as np
import pandas as pd

from common import RES, SCR, WARDATA, ids

pd.set_option("display.width", 220)


def main():
	fat = pd.read_csv(RES / "fatigue_regressions.csv")
	a2 = fat[(fat.era == "fit") & fat.model.str.startswith("A2")].set_index("term")
	K1, K23 = a2.coef["x1"] / 10, a2.coef["x23"] / 10
	print(f"runs per bullpen pitch (fit era): next day {K1:.5f} ({a2.lo['x1'] / 10:.5f},{a2.hi['x1'] / 10:.5f}); each of days 2-3 {K23:.5f} ({a2.lo['x23'] / 10:.5f},{a2.hi['x23'] / 10:.5f})")
	pg = pd.read_parquet(SCR / "pg.parquet", columns=["g", "pt", "pitcher", "season", "day", "bf", "np", "outs", "is_st", "opp"])
	rel = pg[~pg.is_st]
	ppo = (rel.groupby("season").np.sum() / rel.groupby("season").outs.sum())
	avg_st = pg[pg.is_st].groupby("season").outs.mean()
	pg["load"] = np.where(pg.is_st, pg.season.map(ppo) * (pg.season.map(avg_st) - pg.outs), pg.np - pg.season.map(ppo) * pg.outs)
	print("pitches per reliever out:", ppo.round(2).iloc[[0, 16, 27]].to_dict(), " mean starter outs:", avg_st.round(2).iloc[[0, 16, 27]].to_dict())
	print("mean load per pitcher-game: starters %.3f, relievers %.3f (zero by construction)" % (pg.load[pg.is_st].mean(), pg.load[~pg.is_st].mean()))

	# team-day load and number of games
	td = pg.groupby(["season", "pt", "day"]).agg(E=("load", "sum")).join(pg[pg.is_st].groupby(["season", "pt", "day"]).agg(ng=("g", "size"), opp=("opp", "first")))

	def at(col, season, pt, day, fill=0.0):
		return td[col].reindex(pd.MultiIndex.from_arrays([season, pt, day])).fillna(fill).to_numpy()
	# --- the shift for each game (lines 1 and 2)
	gm = pg[pg.is_st][["g", "pt", "season", "day", "opp"]].copy()
	gm["D"] = K1 * at("E", gm.season, gm.pt, gm.day - 1) + K23 * (at("E", gm.season, gm.pt, gm.day - 2) + at("E", gm.season, gm.pt, gm.day - 3))
	# --- value multiplier of a load made on day s: how many later games it reaches (lines 3 and 4)
	tdi = td.reset_index()
	tdi["m"] = K1 * at("ng", tdi.season, tdi.pt, tdi.day + 1) + K23 * (at("ng", tdi.season, tdi.pt, tdi.day + 2) + at("ng", tdi.season, tdi.pt, tdi.day + 3))
	# the part of the multiplier whose later game is against the same opponent as on day s (same series)
	for k, kk in ((1, K1), (2, K23), (3, K23)):
		same = at("opp", tdi.season, tdi.pt, tdi.day + k, fill=-1) == tdi.opp.to_numpy()
		tdi[f"mo{k}"] = kk * at("ng", tdi.season, tdi.pt, tdi.day + k) * same
	tdi["m_own"] = tdi.mo1 + tdi.mo2 + tdi.mo3
	td = tdi.set_index(["season", "pt", "day"])
	print(f"\ngames: {len(gm)}; SD of the fatigue shift D per game: {gm.D.std():.4f} runs; 1st/99th percentile {gm.D.quantile(.01):+.3f} / {gm.D.quantile(.99):+.3f}")
	print(f"identity check, league: sum over games of D = {gm.D.sum():+.6f}; sum over team-days of multiplier x load = {(tdi.m * tdi.E).sum():+.6f}")
	print(f"share of the multiplier that lands in a game against the same opponent: {tdi.m_own.sum() / tdi.m.sum():.3f}")

	# --- pitchers: line 1 (excused) and line 3 (charged for load made)
	pg = pg.merge(gm[["g", "pt", "D"]], on=["g", "pt"])
	pg["excused"] = pg.D * pg.bf / pg.groupby(["g", "pt"]).bf.transform("sum")
	pg["m"] = td.m.reindex(pd.MultiIndex.from_arrays([pg.season, pg.pt, pg.day])).to_numpy()
	pg["charged"] = -pg.m * pg.load
	pit = pg.groupby(["season", "pt", "pitcher", "is_st"]).agg(g=("g", "size"), outs=("outs", "sum"), load=("load", "sum"), excused=("excused", "sum"), charged=("charged", "sum")).reset_index()
	pit["net"] = pit.excused + pit.charged
	tdef = pit.groupby(["season", "pt"])[["excused", "charged", "net"]].sum()
	print(f"\nDEFENCE, team-season sums: excused SD {tdef.excused.std():.3f}, charged SD {tdef.charged.std():.3f}; NET max |.| = {tdef.net.abs().max():.2e} (must be 0: lines 1 and 3 cancel inside the team)")

	# --- batters: line 2 (give back) and line 4 (credit for pitches drained)
	pa = pd.read_parquet(SCR / "pa_drain.parquet", columns=["season", "g", "bt", "pt", "batter", "pen_pit", "pen_pit_ob"])
	pa = pa.merge(gm[["g", "pt", "day", "D"]], on=["g", "pt"])
	pa["giveback"] = -pa.D / pa.groupby(["g", "pt"]).D.transform("size")
	key = pd.MultiIndex.from_arrays([pa.season, pa.pt, pa.day])
	pa["m"] = td.m.reindex(key).to_numpy()
	pa["m_own"] = td.m_own.reindex(key).to_numpy()
	pa["drain"] = pa.m * pa.pen_pit
	pa["drain_own"] = pa.m_own * pa.pen_pit
	pa["drain_ob"] = pa.m * pa.pen_pit_ob
	bat = pa.groupby(["season", "bt", "batter"]).agg(pa=("D", "size"), pen_pit=("pen_pit", "sum"), giveback=("giveback", "sum"), drain=("drain", "sum"),
													 drain_own=("drain_own", "sum"), drain_ob=("drain_ob", "sum")).reset_index()
	bat["net"] = bat.drain + bat.giveback
	toff = bat.groupby(["season", "bt"])[["giveback", "drain", "drain_own", "drain_ob", "net"]].sum()
	lg = toff.sum()
	ctx = -(lg.giveback + lg.drain)
	print(f"\nOFFENCE, league 1998-2025: give-back {lg.giveback:+.4f}, drain credit {lg.drain:+.4f}, context line {ctx:+.4f}  -> sum {lg.giveback + lg.drain + ctx:+.1e}")
	print(f"   league check against defence: give-back + excused = {lg.giveback + tdef.excused.sum():+.2e} (line 1 and line 2 are the same runs)")
	hsum = pa.groupby(["season", "pt", "day"]).pen_pit.sum()
	j = td.join(hsum.rename("H"))
	print(f"   of the day-to-day variance in player-made load, the share the hitters' part explains (R^2 of load on hitter-caused pitches): {np.corrcoef(j.E, j.H.fillna(0))[0, 1] ** 2:.3f}; SD load {j.E.std():.1f}, SD hitter part {j.H.std():.1f} pitches")
	t = toff[toff.index.get_level_values(0) != 2020]
	print(f"   team-season sums (runs): give-back SD {t.giveback.std():.3f}; drain credit SD {t.drain.std():.3f} (same-series part SD {t.drain_own.std():.3f}); on-base channel if also credited SD {t.drain_ob.std():.3f}")
	print(f"   NET change of a team's offence total = drain + give-back: SD {t.net.std():.3f}, max |.| {t.net.abs().max():.3f} runs per season")

	# --- sizes at player level
	pit["ip"] = pit.outs / 3
	for lab, q in (("starters 150+ IP", pit[pit.is_st & (pit.ip >= 150) & (pit.season != 2020)]), ("relievers 50+ IP", pit[~pit.is_st & (pit.ip >= 50) & (pit.season != 2020)])):
		print(f"\n{lab} (n={len(q)}): bullpen pitches saved per season SD {q.load.std():.0f}, min {(-q.load).min():.0f}, max {(-q.load).max():.0f}; "
			  f"mirror credit (runs) SD {q.charged.std():.3f}, max {q.charged.max():+.2f}, min {q.charged.min():+.2f}; excused SD {q.excused.std():.3f}, max |.| {q.excused.abs().max():.2f}")
	q = bat[(bat.pa >= 400) & (bat.season != 2020)]
	print(f"hitters 400+ PA (n={len(q)}): drain credit SD {q.drain.std():.3f}, max {q.drain.max():+.2f}, min {q.drain.min():+.2f}; give-back SD {q.giveback.std():.3f}, max |.| {q.giveback.abs().max():.2f}")
	top_ci = (a2.hi["x1"] + 2 * a2.hi["x23"]) / (a2.coef["x1"] + 2 * a2.coef["x23"])
	print(f"(all run figures scale with the coefficient; at the top of its interval they are x{top_ci:.1f}, at the bottom they change sign.)")

	# --- evidence (a): do full-season per-stint team sums line up better with the targets?
	ps = pd.read_parquet(WARDATA / "player_season.parquet", columns=["season", "team", "war_seq"])
	tt = pd.read_parquet(WARDATA / "team_targets.parquet")
	team = np.array(ids()["team"])
	sh = toff.net.reset_index()
	sh["team"] = team[sh.bt]
	tw = ps.groupby(["season", "team"]).war_seq.sum().rename("war").reset_index().merge(tt, on=["season", "team"]).merge(sh[["season", "team", "net"]], on=["season", "team"])
	tw = tw[tw.season != 2020]
	tw["war2"] = tw.war + tw.net / 10.0  # 10 runs per win
	print("\nEVIDENCE (a) team totals, 810 team-seasons (2020 left out).  WAR sum = prior study's war_seq per stint; + ledger = offence net / 10.")
	print("   (defence nets to zero inside every team, so only the cross-team offence part can move a team total.)")
	out = []
	for tgt in ("w_bsr", "w_pyth", "w_third", "w"):
		r = {}
		for c in ("war", "war2"):
			e = tw[tgt] - tw[c]
			e = e - e.groupby(tw.season).transform("mean")  # one constant per season = the replacement level
			r[c] = np.sqrt((e ** 2).mean())
		out.append(dict(target=tgt, rmse_before=r["war"], rmse_after=r["war2"], change=r["war2"] - r["war"]))
	print(pd.DataFrame(out).round(4).to_string(index=False))
	pd.DataFrame(out).round(5).to_csv(RES / "team_totals.csv", index=False)

	# --- leaders (our own stats)
	with zipfile.ZipFile(WARDATA / "retrosheet" / "allplayers.zip") as z:
		ap = pd.read_csv(z.open("allplayers.csv"), usecols=["id", "last", "first"], encoding="latin-1").drop_duplicates("id")
	nm = dict(zip(ap.id, ap["first"] + " " + ap["last"]))
	pid = np.array(ids()["player"])
	st = pit[pit.is_st].copy()
	st["name"] = [nm.get(pid[b], pid[b]) for b in st.pitcher]
	st["team"] = team[st.pt]
	st["pen_pitches_saved"] = -st.load
	st["mirror_runs"] = st.charged
	s25 = st[st.season == 2025].groupby("name").agg(team=("team", "last"), starts=("g", "sum"), ip=("ip", "sum"), pen_pitches_saved=("pen_pitches_saved", "sum"), mirror_runs=("mirror_runs", "sum")).reset_index()
	s25.nlargest(10, "pen_pitches_saved").round(2).to_csv(RES / "leaders_2025_starter_saved.csv", index=False)
	s25[s25.starts >= 15].nsmallest(10, "pen_pitches_saved").round(2).to_csv(RES / "leaders_2025_starter_cost.csv", index=False)
	print("\n== 2025 starters: bullpen pitches saved (outs beyond the average start x pitches per reliever out)")
	print(s25.nlargest(10, "pen_pitches_saved").round(2).to_string(index=False))
	print("== 2025 starters with 15+ starts who left the most to the bullpen")
	print(s25[s25.starts >= 15].nsmallest(10, "pen_pitches_saved").round(2).to_string(index=False))
	car = st.groupby("name").agg(first=("season", "min"), last=("season", "max"), starts=("g", "sum"), ip=("ip", "sum"), pen_pitches_saved=("pen_pitches_saved", "sum"), mirror_runs=("mirror_runs", "sum")).reset_index()
	car.nlargest(10, "pen_pitches_saved").round(2).to_csv(RES / "leaders_career_starter_saved.csv", index=False)
	print("== career 1998-2025 starters")
	print(car.nlargest(10, "pen_pitches_saved").round(2).to_string(index=False))
	bat["name"] = [nm.get(pid[b], pid[b]) for b in bat.batter]
	b25 = bat[bat.season == 2025].groupby("name")[["pa", "pen_pit", "drain", "giveback", "net"]].sum().reset_index()
	print("== 2025 hitters by ledger net (drain credit + give-back), runs")
	print(b25[b25.pa >= 400].nlargest(5, "net").round(3).to_string(index=False))
	print(b25[b25.pa >= 400].nsmallest(5, "net").round(3).to_string(index=False))
	bat.drop(columns="name").to_parquet(SCR / "ledger_bat.parquet", index=False)
	pit.to_parquet(SCR / "ledger_pit.parquet", index=False)


if __name__ == "__main__":
	main()
