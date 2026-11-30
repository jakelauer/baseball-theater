import json
from cases import *
rows = []
for player, season, kind in CASES:
	R = pd.read_csv(SCR / f"case_{player}_{season}.csv")
	H = halves_actual(player, season, kind)
	pit = H.loc[:, "waa_pit"].sum() != 0 and H.outs.sum() > H.pa.sum()
	for tag, z in (("chronological", R[R.tag == "chrono"]), ("random 20 seeds x 2 directions", R[R.tag == "random"])):
		for nv in (True, False):
			q = z[z.naive == nv]
			# sum over the player's team rows within one (seed, direction) so a mover counts once
			key = ["seed", "rates_from"]
			a = q.groupby(key, dropna=False).agg(proj=("proj", "sum"), actual=("actual", "sum"), miss=("miss", "sum"), team_effect=("team_effect", "sum")).reset_index()
			rows.append(dict(player=nm.name[player], season=season, split=tag, ballast=("none (raw rate)" if nv else "test's ballast"), n=len(a),
				proj_mean=a.proj.mean(), actual_mean=a.actual.mean(), miss_mean=a.miss.mean(), miss_sd=a.miss.std() if len(a) > 1 else np.nan, miss_abs_mean=a.miss.abs().mean(),
				miss_min=a.miss.min(), miss_max=a.miss.max(), team_effect_mean=a.team_effect.mean(), team_effect_abs_mean=a.team_effect.abs().mean(), team_effect_sd=a.team_effect.std() if len(a) > 1 else np.nan))
S = pd.DataFrame(rows); S.round(3).to_csv(RES / "case_summary.csv", index=False)
print(S.round(2).to_string())
