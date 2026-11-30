"""Step 2: find large shifts in our credited value.
 (a) season over season: hitters runs per 600 PA (batting + running, `off`), pitchers runs per 180 IP (`pit`);
 (b) within a season: the single date split that maximises the standardised change in rate
     (a one-changepoint scan on cumulative credit by game date).
Persistence = the season after (or the rest of the season) keeps at least half the change.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/breakouts/s2_shifts.py
"""
import pathlib
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR, RES = HERE / "scratch", HERE / "results"
pg = pd.read_parquet(SCR / "pg.parquet")
names = pd.read_parquet(SCR / "names.parquet")


def season_table(kind: str) -> pd.DataFrame:
	"""One row per player-season: playing time, rate, and the rate's standard error from game-to-game scatter."""
	val, den, per = ("off", "pa", 600.0) if kind == "bat" else ("pit", "outs", 540.0)
	d = pg[pg[den] > 0]
	g = d.groupby(["player", "season"])
	t = g.agg(n=(den, "sum"), v=(val, "sum"), sp=("sp_outs", "sum"), teams=("team", lambda s: "/".join(pd.unique(s)))).reset_index()
	t["rate"] = per * t.v / t.n
	r = d.merge(t[["player", "season", "rate"]], on=["player", "season"])
	r["e2"] = (r[val] - r.rate / per * r[den]) ** 2
	t["se"] = per / t.n * np.sqrt(r.groupby(["player", "season"]).e2.sum().to_numpy())
	t["starter"] = (t.sp / t.n > 0.6) & (kind == "pit")
	return t


def yoy(kind: str) -> pd.DataFrame:
	t = season_table(kind)
	a = t.rename(columns={c: c + "0" for c in ["n", "v", "rate", "se", "teams", "starter", "sp"]})
	b = t.assign(season=t.season - 1).rename(columns={c: c + "1" for c in ["n", "v", "rate", "se", "teams", "starter", "sp"]})
	c = t.assign(season=t.season - 2)[["player", "season", "n", "rate"]].rename(columns={"n": "n2", "rate": "rate2"})
	m = a.merge(b, on=["player", "season"]).merge(c, on=["player", "season"], how="left")
	m["d"] = m.rate1 - m.rate0
	m["z"] = m.d / np.sqrt(m.se0**2 + m.se1**2)
	m["keep"] = (m.rate2 - m.rate0) / m.d  # share of the change still there the season after
	m["kind"] = kind
	m["to"] = m.season + 1
	return m


def changepoint(kind: str, seasons) -> pd.DataFrame:
	"""Best single split by date for each player-season with enough playing time."""
	val, den, per, minside, mintot = ("off", "pa", 600.0, 150, 450) if kind == "bat" else ("pit", "outs", 540.0, 150, 420)
	d = pg[(pg[den] > 0) & pg.season.isin(seasons)].sort_values(["player", "season", "date", "gid"])
	out = []
	for (p, s), x in d.groupby(["player", "season"], sort=False):
		n = x[den].to_numpy(float)
		if n.sum() < mintot:
			continue
		v = x[val].to_numpy(float)
		N, V = n.cumsum(), v.cumsum()
		r = V[-1] / N[-1]
		s2 = ((v - r * n) ** 2).sum() / N[-1]  # variance per unit of playing time
		k = np.arange(len(n) - 1)
		ok = (N[k] >= minside) & (N[-1] - N[k] >= minside)
		if not ok.any():
			continue
		r1, r2 = V[k] / N[k], (V[-1] - V[k]) / (N[-1] - N[k])
		z = (r2 - r1) / np.sqrt(s2 * (1 / N[k] + 1 / (N[-1] - N[k])))
		z = np.where(ok, z, 0.0)
		i = int(np.abs(z).argmax())
		out.append((p, s, int(x.date.iloc[i + 1]), N[i], N[-1] - N[i], per * r1[i], per * r2[i], z[i]))
	c = pd.DataFrame(out, columns=["player", "season", "date", "n_pre", "n_post", "rate_pre", "rate_post", "z"])
	c["d"] = c.rate_post - c.rate_pre
	nx = season_table(kind)
	nx = nx.assign(season=nx.season - 1)[["player", "season", "n", "rate"]].rename(columns={"n": "n_next", "rate": "rate_next"})
	c = c.merge(nx, on=["player", "season"], how="left")
	c["keep"] = (c.rate_next - c.rate_pre) / c.d
	c["kind"] = kind
	return c


if __name__ == "__main__":
	Y = pd.concat([yoy("bat"), yoy("pit")]).merge(names, on="player", how="left")
	Y["age1"] = Y.to - Y.byear
	Y.to_parquet(SCR / "yoy.parquet", index=False)
	C = pd.concat([changepoint("bat", range(1998, 2026)), changepoint("pit", range(1998, 2026))]).merge(names, on="player", how="left")
	C.to_parquet(SCR / "cp.parquet", index=False)
	pd.set_option("display.width", 250, "display.max_rows", 400)
	cols = ["name", "kind", "to", "teams0", "teams1", "n0", "n1", "rate0", "rate1", "d", "z", "n2", "rate2", "keep", "age1"]
	hb = Y[(Y.kind == "bat") & (Y.n0 >= 350) & (Y.n1 >= 350)]
	sp = Y[(Y.kind == "pit") & (Y.n0 >= 270) & (Y.n1 >= 300) & Y.starter1]
	rp = Y[(Y.kind == "pit") & (Y.n0 >= 135) & (Y.n1 >= 150) & ~Y.starter1]
	print("population sd of yoy change: bat", hb.d.std(), len(hb), "sp", sp.d.std(), len(sp), "rp", rp.d.std(), len(rp))
	print("yoy corr of rate: bat", hb.rate0.corr(hb.rate1), "sp", sp.rate0.corr(sp.rate1))
	for lab, x in (("HIT", hb), ("SP", sp), ("RP", rp)):
		r = x[x.to >= 2022].sort_values("d", ascending=False)
		print(lab, "gains to>=2022"); print(r.head(45)[cols].round(1).to_string(index=False))
		print(lab, "declines"); print(r.tail(20)[cols].round(1).to_string(index=False))
	ccols = ["name", "kind", "season", "date", "n_pre", "n_post", "rate_pre", "rate_post", "d", "z", "rate_next", "n_next", "keep"]
	print("null check: share |z|>3 among changepoints", (C.z.abs() > 3).mean(), (C.z.abs() > 3.5).mean(), len(C))
	x = C[C.season >= 2022].sort_values("z", ascending=False)
	print(x.head(40)[ccols].round(1).to_string(index=False)); print(x.tail(15)[ccols].round(1).to_string(index=False))
