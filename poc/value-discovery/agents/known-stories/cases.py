"""Part 1, 2 and 4: story players. Writes results/cases_*.csv and results/cases.json."""
import json
from engine import *

d_all, g_all, comp_all = load()
nm = pd.read_csv(SCR / "names.csv").drop_duplicates("key_retro").set_index("key_retro")
nm["name"] = nm.name_first.fillna("") + " " + nm.name_last.fillna("")
RES = HERE / "results"
SEEDS = 20
CASES = [("arrij001", 2015, "ASB"), ("buxtb001", 2017, "chrono"), ("kersc001", 2016, "chrono"), ("solej001", 2021, "chrono")]


def season_frames(season):
	g = g_all[g_all.season == season].reset_index(drop=True)
	return d_all[d_all.season == season], g, comp_all[comp_all.gid.isin(g.gid)]


def half_for(g, kind):
	if kind == "ASB":  # 2015 All-Star Game was 14 July [memory]; first half = games up to and including 14 July
		return (g.date > 20150714).astype(int).to_numpy()
	return assign_chrono(g)


def miss_rows(d, g, comp, half, player, tag, seed=None):
	tg = targets(g, comp, half); tab = halves_tables(d, g, half)
	out = []
	for dr in (0, 1):
		for naive in (True, False):
			B = project(tab, tg, dr, naive=naive)
			s = team_error(B, tg, dr)
			P = B[B.player == player]
			sc = 162 / s.g
			for _, r in P.iterrows():
				t = (r.season, r.team)
				miss_pos, miss_pit = r.proj_pos - r.war_pos, r.proj_pit - r.war_pit
				sct = float(sc.loc[t])
				out.append(dict(tag=tag, seed=seed, rates_from=("first" if dr == 0 else "second"), naive=naive, team=r.team, pa_B=r.pa, outs_B=r.outs,
					proj=r.proj_pos + r.proj_pit, actual=r.war_pos + r.war_pit, miss=(r.proj_pos + r.proj_pit) - (r.war_pos + r.war_pit),
					team_effect=sct * (B_POS * miss_pos + B_PIT * miss_pit), team_pred=float(s.loc[t, "pred"]), team_bsr=float(s.loc[t, "bsr"]), team_err=float(s.loc[t, "err"]),
					team_err_without_player=float(s.loc[t, "err"] - sct * (B_POS * miss_pos + B_PIT * miss_pit)), oracle_err=float(s.loc[t, "err_oracle"]), g_B=float(s.loc[t, "g"]), noA=bool(r.noA)))
	return out


def run_case(player, season, kind):
	d, g, comp = season_frames(season)
	rows = miss_rows(d, g, comp, half_for(g, kind), player, "chrono")
	rng = np.random.default_rng(1000 + season)
	for sd in range(SEEDS):
		h = assign_random(g, rng)
		rows += miss_rows(d, g, comp, h, player, "random", sd)
	return pd.DataFrame(rows)


def monthly(player, season):
	x = d_all[(d_all.player == player) & (d_all.season == season)].copy()
	x["m"] = (x.date // 100 % 100).clip(upper=9)
	m = x.groupby("m")[["pa", "outs", "waa", "war"]].sum()
	m["cum_war"] = m.war.cumsum(); m["cum_waa"] = m.waa.cumsum()
	m.index = m.index.map({4: "Apr", 5: "May", 6: "Jun", 7: "Jul", 8: "Aug", 9: "Sep/Oct"})
	return m


def halves_actual(player, season, kind):
	d, g, comp = season_frames(season)
	h = pd.Series(half_for(g, kind), index=g.gid)
	x = d[d.player == player].assign(half=lambda t: t.gid.map(h))
	return x.groupby("half")[["pa", "outs", "waa_pos", "waa_pit", "waa", "war"]].sum()


if __name__ == "__main__":
	allm, allr, summ = {}, [], {}
	for player, season, kind in CASES:
		name = nm.name[player]
		key = f"{name} {season}"
		R = run_case(player, season, kind)
		R.to_csv(SCR / f"case_{player}_{season}.csv", index=False)
		M = monthly(player, season); M.round(3).to_csv(RES / f"monthly_{player}_{season}.csv")
		H = halves_actual(player, season, kind); H.round(3).to_csv(RES / f"halves_{player}_{season}.csv")
		print("\n=====", key); print(M.round(2).to_string()); print(H.round(2).to_string())
		c = R[R.tag == "chrono"]
		print(c[["rates_from", "naive", "team", "pa_B", "outs_B", "proj", "actual", "miss", "team_effect", "team_pred", "team_bsr", "team_err", "team_err_without_player", "oracle_err", "noA"]].round(2).to_string())
		rr = R[R.tag == "random"]
		for nv in (True, False):
			z = rr[rr.naive == nv]
			print("random naive" if nv else "random ballast", "n", len(z), "miss mean %.2f sd %.2f min %.2f max %.2f | |miss| mean %.2f | team_effect sd %.2f |team_effect| mean %.2f | team_err rmse %.2f vs without-player rmse %.2f" % (z.miss.mean(), z.miss.std(), z.miss.min(), z.miss.max(), z.miss.abs().mean(), z.team_effect.std(), z.team_effect.abs().mean(), np.sqrt((z.team_err ** 2).mean()), np.sqrt((z.team_err_without_player ** 2).mean())))
