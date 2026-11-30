from engine import *
d, g, comp = load()
print(len(d), len(g), len(comp))
rng = np.random.default_rng(71)
rows = []
for r in range(6):
	h = assign_random(g, rng); tg = targets(g, comp, h); tab = halves_tables(d, g, h)
	for dr in (0, 1):
		B = project(tab, tg, dr); s = team_error(B, tg, dr); s["split"] = r; rows.append(s.reset_index())
R = pd.concat(rows)
T = R[R.season.isin(TEST)]
ts = T.groupby(["season", "team"])[["err", "err_oracle"]].apply(lambda x: (x ** 2).mean())
print("team-seasons", len(ts), "RMSE test(random)", np.sqrt(ts.err.mean()), "oracle", np.sqrt(ts.err_oracle.mean()))
print("mean err", T.err.mean(), "mean oracle err", T.err_oracle.mean())
R.to_parquet(SCR / "t1_random.parquet")
