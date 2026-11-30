"""Other-half test engine on per-game credit (our war_seq), 2015-2025.

Re-implements the prior study's A1 test (poc/war/attribution.py: project(), half_targets(), a1_score())
with the per-game decomposition of lib.py instead of re-running build() on each half.
Difference: team constants (ball-in-play slack, replacement shares) come from the full season, not
from each half. We check the resulting RMSE against the prior study's published number.
"""
import zipfile, json
from lib import *
from targets import components, baseruns

YEARS = list(range(2015, 2026))
TEST = [y for y in YEARS if y != 2020]
S = json.loads((ROOT / "poc/war/results/a1_settings.json").read_text())["bsr | ours: sequencing-neutral"]
K_PA, K_OUTS = S["ballast_pa"], S["ballast_outs"]
C0, B_POS, B_PIT = S["const_pos_pit"]


def games_frame():
	with zipfile.ZipFile(WARDATA / "retrosheet" / "gameinfo.zip") as z:
		g = pd.read_csv(z.open("gameinfo.csv"), usecols=["gid", "visteam", "hometeam", "date", "number", "gametype", "vruns", "hruns", "season"], low_memory=False, encoding="latin-1")
	g = g[(g.gametype == "regular") & g.season.isin(YEARS) & g.vruns.notna()].copy()
	return g.sort_values(["date", "number", "gid"]).reset_index(drop=True)


def load():
	d = pd.read_parquet(SCR / "pergame_2015_2025.parquet")
	g = games_frame()
	comp = components(range(2015, 2026))
	return d, g, comp


def assign_random(g, rng):
	return g.groupby("season").gid.transform(lambda s: pd.Series(rng.permutation(len(s)) % 2, index=s.index)).astype(int).to_numpy()


def assign_chrono(g):
	"""First half = the first half of the league's games in date order (a league-wide cut)."""
	pos = g.groupby("season").cumcount()
	n = g.groupby("season").gid.transform("size")
	return (pos >= n / 2).astype(int).to_numpy()


def targets(g, comp, half):
	"""Team results per (season, team, half), per 162: real, pyth, bsr (BaseRuns -> PythagenPat), plus games."""
	g = g.assign(half=half)
	h = pd.DataFrame({"season": g.season, "half": g.half, "team": g.hometeam, "w": (g.hruns > g.vruns).astype(int), "g": 1, "rs": g.hruns, "ra": g.vruns})
	v = pd.DataFrame({"season": g.season, "half": g.half, "team": g.visteam, "w": (g.vruns > g.hruns).astype(int), "g": 1, "rs": g.vruns, "ra": g.hruns})
	t = pd.concat([h, v]).groupby(["season", "half", "team"]).sum()
	c = comp.merge(g[["gid", "half"]], on="gid")
	cols = ["ab", "h", "tb", "hr", "walk", "hbp"]
	off, dfn = c.groupby(["season", "half", "batteam"])[cols].sum(), c.groupby(["season", "half", "pitteam"])[cols].sum()
	off.index.names = dfn.index.names = ["season", "half", "team"]
	t["bsr_rs"], t["bsr_ra"] = baseruns(off).reindex(t.index), baseruns(dfn).reindex(t.index)
	scale = t.rs.groupby(["season", "half"]).transform("sum") / t.bsr_rs.groupby(["season", "half"]).transform("sum")
	t["bsr_rs"] *= scale; t["bsr_ra"] *= scale
	x = ((t.bsr_rs + t.bsr_ra) / t.g) ** 0.287
	t["bsr"] = 162 * t.bsr_rs ** x / (t.bsr_rs ** x + t.bsr_ra ** x)
	t["real"] = 162 * t.w / t.g
	return t[["real", "bsr", "g"]]


def halves_tables(d, g, half):
	"""Per (half, season, team, player) sums, with the half label attached through the game id."""
	hm = pd.Series(half, index=g.gid)
	x = d.assign(half=d.gid.map(hm))
	return x.groupby(["half", "season", "team", "player"])[["pa", "outs", "war_pos", "war_pit", "war"]].sum()


def project(tab, tg, direction, k_pa=K_PA, k_outs=K_OUTS, naive=False):
	"""Half `direction` supplies rates; half 1-direction's playing time and actual credit.
	Returns a per-(season, team, player) frame with projected and actual half-B credit (raw half-season wins)."""
	A = tab.xs(direction, level="half").groupby(["season", "player"]).sum()
	B = tab.xs(1 - direction, level="half").reset_index()
	if naive:
		rp = (A.war_pos / A.pa.replace(0, np.nan)); ri = (A.war_pit / A.outs.replace(0, np.nan))
	else:
		rp = A.war_pos / (A.pa + k_pa); ri = A.war_pit / (A.outs + k_outs)
	B["rate_pos"] = pd.MultiIndex.from_arrays([B.season, B.player]).map(rp).to_numpy()
	B["rate_pit"] = pd.MultiIndex.from_arrays([B.season, B.player]).map(ri).to_numpy()
	B["proj_pos"] = B.pa * np.nan_to_num(B.rate_pos); B["proj_pit"] = B.outs * np.nan_to_num(B.rate_pit)
	B["noA"] = ~pd.MultiIndex.from_arrays([B.season, B.player]).isin(A.index[(A.pa > 0) | (A.outs > 0)])
	return B


def team_error(B, tg, direction):
	"""The test's team score: regression map of the projected pos / pit sums on to 162-game scale, minus BaseRuns expected wins in half B."""
	t = tg.xs(1 - direction, level="half")
	s = B.groupby(["season", "team"])[["proj_pos", "proj_pit", "war_pos", "war_pit"]].sum()
	s = s.join(t)
	sc = 162 / s.g
	s["pred"] = C0 + B_POS * s.proj_pos * sc + B_PIT * s.proj_pit * sc
	# "same-half accounting": every player credited with exactly what he earned in half B, no regression.
	# Expected wins = (0.5 - replacement share) x 162 + summed WAR (prior study's team ledger identity).
	s["pred_oracle"] = (0.5 - 1000 / 4860) * 162 + (s.war_pos + s.war_pit) * sc
	s["pred_noreg"] = (0.5 - 1000 / 4860) * 162 + (s.proj_pos + s.proj_pit) * sc  # projection used as is: no ballast, no fitted map
	s["err_noreg"] = s.pred_noreg - s.bsr
	s["err"] = s.pred - s.bsr
	s["err_oracle"] = s.pred_oracle - s.bsr
	s["dir"] = direction
	return s
