"""leverage-weight, stage 1: per-season pass over the plays that writes, for every v2.1 row, the weighted
sums the variants need. Nothing here is fitted to wins.

Per play (pre-play state only, never the outcome):
  d      = win expectancy of the side that leads before the play (max(we, 1 - we)); a tie is 0.5
  one    = 1                                                  (v2.1 itself)
  s90..  = step taper: 1 while d <= tau, else 0               (W1, tau = .90 / .95 / .98)
  l90..  = linear taper: 1 while d <= tau, then falls to 0 at d = 1   (W1)
  li     = pre-play leverage index                            (W2; W6 per player-season is built from it)
  lit    = leverage / that team-season's mean leverage        (W6, team-normalised: batting-team mean for
           the offence's rows, fielding-team mean for the defence's rows)
  r90..  = representative-play flag: d <= tau and the pitcher is not a position player   (W5 filter)
W1 and W2 weights are rescaled to mean 1 over each league-season's plate appearances (league of the home
team), so a typical play keeps its price and runs-to-wins is v2.1's.

W3-full opponent quality (chosen on 1998-2014 by w3_choose.py: odds-ratio model, six event classes,
platoon cell relative to the player's own hand group, k = 200 PA of shrinkage toward the player's group, rates from the player's OTHER
games of the season): per plate appearance
  adjB = -(E[batter, pitcher, hands] - E[batter vs an average pitcher])   added to the batter
  adjP = +(E[batter, pitcher, hands] - E[his group's average batter vs pitcher])   added to the pitcher
         (group = pitchers batting / everyone else, because v2.1's pitcher baseline already prices that)
  A2   = the same without the platoon cell (one weight only, for sizing the platoon part)
  gpp  = the season's mean run value against position players pitching (plays against them only), for
         the position-player-only variant W3pp, booked -gpp on the batter and +gpp on the pitcher (zero-sum
         inside the play).

Rows written (float32 sums):
  bat  (gid, team, player): pa, pa_p; for each weight w: S_w = sum w over his PAs, X_w = sum w*lw,
       A_w = sum w*adjB, Q_w = sum w*gpp, Rw_w = sum w over his batter AND runner plays, nrole.
  pit  (gid, team, player): bf, bf_vp; S_w, X_w, V_w (sum w over PAs against pitchers batting), A_w
       (sum w*adjP), Q_w, Rw_w over every play he pitched, nall.
  fld  (gid, team, player, pos 2-9): Rw_w over every play he was on the field, nall.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/leverage-weight/ledger.py
Writes scratch/led_{bat,pit,fld}.parquet (all seasons).
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import common as C  # noqa: E402

TAUS = (90, 95, 98)
W = ["one"] + [f"s{t}" for t in TAUS] + [f"l{t}" for t in TAUS] + ["li", "lit"] + [f"r{t}" for t in TAUS]
AL = {"ANA", "BAL", "BOS", "CHA", "CLE", "DET", "KCA", "MIN", "NYA", "OAK", "SEA", "TBA", "TEX", "TOR", "ATH"}
K_SHRINK = 200


def home_league(gid: pd.Series, season: pd.Series) -> np.ndarray:
	h = gid.str[:3]
	al = h.isin(AL) | ((h == "HOU") & (season >= 2013))
	return np.where(al, "AL", "NL")


def season_ledger(y: int) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
	d = C.add_lw(C.load_season(y))
	pp_set = C.position_pitchers(y, d)
	is_pa = (d.pa == 1).to_numpy()
	vs_pp = d.pitcher.isin(pp_set).to_numpy()
	we = d.we_pre_bat.to_numpy()
	dd = np.maximum(we, 1 - we)
	lg = home_league(d.gid, d.season)
	wt = {"one": np.ones(len(d))}
	for t in TAUS:
		tau = t / 100
		wt[f"s{t}"] = (dd <= tau).astype(float)
		wt[f"l{t}"] = np.clip(1 - (dd - tau) / (1 - tau), 0, 1)
		wt[f"r{t}"] = ((dd <= tau) & ~vs_pp).astype(float)
	wt["li"] = d.li.to_numpy().astype(float)
	# league-season rescale to mean 1 over plate appearances (W1, W2)
	for c in [f"s{t}" for t in TAUS] + [f"l{t}" for t in TAUS] + ["li"]:
		m = pd.Series(wt[c][is_pa]).groupby(lg[is_pa]).mean()
		wt[c] = wt[c] / pd.Series(lg).map(m).to_numpy()
	# team-season mean leverage over the plate appearances of the team's games
	pa = d[is_pa]
	tl = pd.concat([pa[["batteam", "li"]].rename(columns={"batteam": "t"}), pa[["pitteam", "li"]].rename(columns={"pitteam": "t"})]).groupby("t").li.mean()
	lit_b = d.li.to_numpy() / d.batteam.map(tl).to_numpy()
	lit_p = d.li.to_numpy() / d.pitteam.map(tl).to_numpy()

	# ---- W3-full opponent quality, per plate appearance
	pa = d[is_pa].reset_index()
	cls = C.ev_class(pa)
	oh = np.column_stack([(cls == c).astype(float) for c in C.CLASSES])
	plg = oh.mean(axis=0)
	val = np.array([pa.lw[cls == c].mean() for c in C.CLASSES])
	gb = np.where(pa.bat_f == 1, "P", "H")
	gp = np.where(pa.pitcher.isin(pp_set), "PP", "P")
	bh = np.where(pa.bathand == "B", np.where(pa.pithand == "R", "L", "R"), pa.bathand)
	cell = pd.Series(bh + pa.pithand.to_numpy())
	cell_rate = pd.DataFrame(oh).groupby(cell).mean().reindex(cell).to_numpy()
	pb = C.logo_rates(pa, "batter", oh, gb, K_SHRINK)
	ppr = C.logo_rates(pa, "pitcher", oh, gp, K_SHRINK)
	# platoon: the matchup cell relative to the player's OWN hand group (a left-handed hitter is not docked
	# for being left-handed in a right-handed league, and a switch hitter's built-in edge stays his; only
	# facing more or fewer same-side opponents than his hand group usually does is context)
	hb = pd.Series(pa.bathand.to_numpy())
	hp = pd.Series(pa.pithand.to_numpy())
	gh_b = pd.DataFrame(oh).groupby(hb).mean().reindex(hb).to_numpy()
	gh_p = pd.DataFrame(oh).groupby(hp).mean().reindex(hp).to_numpy()
	# cells by the batter's listed hand (L, R, switch) x the pitcher's hand, so each ratio compares the same
	# population of hitters (a switch hitter is compared with switch hitters, not with left-handed batters)
	cell6 = pd.Series(pa.bathand.to_numpy() + pa.pithand.to_numpy())
	cr6 = pd.DataFrame(oh).groupby(cell6).mean().reindex(cell6).to_numpy()
	e_b_side = C.log5(pb * cr6 / gh_b, ppr, plg) @ val  # expectation used for the batter's adjustment
	e_p_side = C.log5(pb, ppr * cr6 / gh_p, plg) @ val  # expectation used for the pitcher's adjustment
	e_np = C.log5(pb, ppr, plg) @ val  # no platoon cell
	# the batter's group (pitchers batting / others) is already in v2.1's pitcher baseline (`e` by faced-a-
	# pitcher), so the pitcher's adjustment is measured against the batter's GROUP average, not the league's
	grp_rate = pd.DataFrame(oh).groupby(gb).mean().reindex(gb).to_numpy()
	e_gp = C.log5(grp_rate, ppr, plg) @ val
	ii = pa["index"].to_numpy()
	adjB, adjP, adjB2, adjP2 = (np.zeros(len(d)) for _ in range(4))
	adjB[ii] = -(e_b_side - pb @ val)
	adjP[ii] = e_p_side - e_gp
	adjB2[ii] = -(e_np - pb @ val)
	adjP2[ii] = e_np - e_gp
	ymean = pa.lw.mean()
	g_pp = float((pa.lw[gp == "PP"] - ymean).mean()) if (gp == "PP").any() else 0.0
	gpp = np.where(is_pa & vs_pp, g_pp, 0.0)
	lw = d.lw.to_numpy()

	def sums(mask: np.ndarray, keys: dict, lit: np.ndarray, extra: dict) -> pd.DataFrame:
		cols = dict(keys)
		for c in W:
			w = (lit if c == "lit" else wt[c])[mask]
			for nm, v in extra.items():
				if nm == "A2" and c != "one":
					continue
				cols[f"{nm}_{c}"] = w * v[mask] if v is not None else w
		return pd.DataFrame(cols)

	# batter rows: plate appearances
	m = is_pa
	b1 = sums(m, {"gid": d.gid[m].to_numpy(), "team": d.batteam[m].to_numpy(), "player": d.batter[m].to_numpy(), "pa": 1.0, "pa_p": (d.bat_f[m] == 1).astype(float).to_numpy()},
		lit_b, {"S": None, "X": lw, "A": adjB, "A2": adjB2, "Q": gpp})
	bat = b1.groupby(["gid", "team", "player"], sort=False).sum().reset_index()
	# batter rows: every play as batter (PA) or runner
	parts = [pd.DataFrame({"gid": d.gid[m].to_numpy(), "team": d.batteam[m].to_numpy(), "player": d.batter[m].to_numpy(), "i": np.flatnonzero(m)})]
	for b in (1, 2, 3):
		mm = d[f"br{b}_pre"].notna().to_numpy()
		parts.append(pd.DataFrame({"gid": d.gid[mm].to_numpy(), "team": d.batteam[mm].to_numpy(), "player": d[f"br{b}_pre"][mm].to_numpy(), "i": np.flatnonzero(mm)}))
	r = pd.concat(parts, ignore_index=True)
	ii = r.i.to_numpy()
	rr = {"gid": r.gid, "team": r.team, "player": r.player, "nrole": 1.0}
	for c in W:
		rr[f"Rw_{c}"] = (lit_b if c == "lit" else wt[c])[ii]
	rr = pd.DataFrame(rr).groupby(["gid", "team", "player"], sort=False).sum().reset_index()
	bat = bat.merge(rr, on=["gid", "team", "player"], how="outer").fillna(0.0)

	# pitcher rows
	p1 = sums(m, {"gid": d.gid[m].to_numpy(), "team": d.pitteam[m].to_numpy(), "player": d.pitcher[m].to_numpy(), "bf": 1.0, "bf_vp": (d.bat_f[m] == 1).astype(float).to_numpy()},
		lit_p, {"S": None, "X": lw, "V": (d.bat_f == 1).astype(float).to_numpy(), "A": adjP, "A2": adjP2, "Q": gpp})
	pit = p1.groupby(["gid", "team", "player"], sort=False).sum().reset_index()
	allm = np.ones(len(d), dtype=bool)
	p2 = sums(allm, {"gid": d.gid.to_numpy(), "team": d.pitteam.to_numpy(), "player": d.pitcher.to_numpy(), "nall": 1.0}, lit_p, {"Rw": None})
	pit = pit.merge(p2.groupby(["gid", "team", "player"], sort=False).sum().reset_index(), on=["gid", "team", "player"], how="outer").fillna(0.0)

	# fielder rows
	fl = []
	for pos in range(2, 10):
		f = sums(allm, {"gid": d.gid.to_numpy(), "team": d.pitteam.to_numpy(), "player": d[f"f{pos}"].to_numpy(), "nall": 1.0}, lit_p, {"Rw": None})
		f = f.groupby(["gid", "team", "player"], sort=False).sum().reset_index()
		f["pos"] = pos
		fl.append(f)
	fld = pd.concat(fl, ignore_index=True)
	for t in (bat, pit, fld):
		t["season"] = y
		for c in t.columns:
			if t[c].dtype == np.float64:
				t[c] = t[c].astype(np.float32)
	print(y, "plays", len(d), "PP", len(pp_set), "g_pp %.3f" % g_pp, "sd adjB %.4f adjP %.4f" % (adjB[is_pa].std(), adjP[is_pa].std()), flush=True)
	return bat, pit, fld


def main() -> None:
	B, P, F = [], [], []
	for y in C.YEARS:
		b, p, f = season_ledger(y)
		B.append(b), P.append(p), F.append(f)
	C.SCR.mkdir(exist_ok=True)
	pd.concat(B, ignore_index=True).to_parquet(C.SCR / "led_bat.parquet", index=False)
	pd.concat(P, ignore_index=True).to_parquet(C.SCR / "led_pit.parquet", index=False)
	pd.concat(F, ignore_index=True).to_parquet(C.SCR / "led_fld.parquet", index=False)


if __name__ == "__main__":
	main()
