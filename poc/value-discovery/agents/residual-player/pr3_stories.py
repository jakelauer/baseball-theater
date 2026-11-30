"""P-R3: which ledger line carries the change in three known stories, and what no line explains.

Run from the worktree root (after build_ledger.py):
    nice -n 19 python3 poc/value-discovery/agents/residual-player/pr3_stories.py

Stories: Jake Arrieta 2015 (first half to second half, split at the All-Star break, 2015-07-13);
Manny Ramirez 2008 (Boston stint to Los Angeles stint); CC Sabathia 2008 (Cleveland to Milwaukee).
Lines, runs per 600 PA (batters) or 600 batters faced (pitchers), from the player's side (positive = good for him):
  battle   : count battle (every pitch before the last)
  last_nb  : last pitch of strikeout / walk / HBP / homer PAs
  last_type: batted-ball type mix on balls in play
  last_res : ball-in-play result beyond its type, split into
      park     : site-season park effect on that part (home/road, 3 seasons, shrunk)
      opponents: the opponents' own leave-one-out season level on that part (shrunk)
      defence  : (pitchers) the same team's other pitchers' level on that part x pooled slope
      catcher  : (pitchers) catcher-season effect measured on other pitchers, shrunk
      unexplained: what is left
Every line comes with its sampling SE for the change between stretches (PA-level variance, two stretches).
Nothing here is fitted to the stories; the context pieces are the same estimators as pr1_movers.py, run on
2006-2016 only.
"""
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path("poc/value-discovery/agents/residual-player")
COMP = ["battle", "last_nb", "last_type", "last_res"]
d = pd.read_parquet(HERE / "scratch/pa.parquet", columns=["season", "gid", "date", "site", "top_bot", "batteam", "pitteam", "batter",
	"pitcher", "f2", "battle", "last_nb", "last_type", "last_res"], filters=[("season", ">=", 2006), ("season", "<=", 2016)])
for c in ["gid", "site", "batteam", "pitteam", "batter", "pitcher", "f2"]:
	d[c] = d[c].astype(str)
d = d.reset_index(drop=True)
home = d.top_bot.astype(int) == 1
d["hteam"] = np.where(home, d.batteam, d.pitteam)


def shrunk_loo(x, key, excl=None):
	g = pd.DataFrame({"x": x, "k": key}).groupby("k").x
	m = g.agg(["mean", "var", "size"]); m = m[m["size"] >= 100]
	s2 = np.average(m["var"], weights=m["size"])
	t2 = max(np.average((m["mean"] - x.mean()) ** 2, weights=m["size"]) - s2 / m["size"].mean(), 1e-9)
	k = s2 / t2
	S = g.transform("sum").to_numpy(); n = g.transform("size").to_numpy()
	return (S - x - (n - 1) * x.mean()) / (n - 1 + k)


def park(x):
	t = pd.DataFrame({"x": x, "season": d.season, "site": d.site, "bt": d.batteam, "pt": d.pitteam, "home": home})
	hs = t[t.home].groupby(["season", "site"]).bt.agg(lambda s: s.value_counts().index[0]).rename("ht")
	t = t.join(hs, on=["season", "site"])
	isH = (t.bt == t.ht) | (t.pt == t.ht)
	# home team's PAs (both sides) at home vs that team's PAs on the road
	t["team"] = np.where(t.bt == t.ht, t.bt, np.where(t.pt == t.ht, t.pt, None))
	hm = t[isH].groupby(["season", "site"]).x.agg(["sum", "size"])
	allteam = pd.concat([t[["season", "bt", "x"]].rename(columns={"bt": "tm"}), t[["season", "pt", "x"]].rename(columns={"pt": "tm"})])
	tot = allteam.groupby(["season", "tm"]).x.agg(["sum", "size"])
	hsx = hs.reset_index()
	H = hm.reindex(pd.MultiIndex.from_frame(hsx[["season", "site"]])).to_numpy()
	T = tot.reindex(pd.MultiIndex.from_frame(hsx[["season", "ht"]])).to_numpy()
	e = hsx.assign(hs=H[:, 0], hn=H[:, 1], rs=T[:, 0] - H[:, 0], rn=T[:, 1] - H[:, 1]).dropna()
	w = []
	for s in e.season.unique():
		q = e[e.season.between(s - 1, s + 1)].groupby("site")[["hs", "hn", "rs", "rn"]].sum(); q["season"] = s; w.append(q.reset_index())
	e = pd.concat(w)
	e["raw"] = e.hs / e.hn - e.rs / e.rn
	s2 = x.var(); e["se2"] = s2 / e.hn + s2 / e.rn
	sig = max(e.raw.var() - e.se2.mean(), 0)
	e["pf"] = e.raw * sig / (sig + e.se2)
	return d[["season", "site"]].merge(e[["season", "site", "pf"]], on=["season", "site"], how="left").pf.fillna(0).to_numpy()


ctx = {}
for c in COMP:
	x = d[c].to_numpy().astype(float)
	pf = park(x); xp = x - pf
	opp_p = shrunk_loo(xp, (d.season.astype(str) + d.batter).to_numpy())   # batters' level, faced by a pitcher
	opp_b = shrunk_loo(xp, (d.season.astype(str) + d.pitcher).to_numpy())  # pitchers' level, faced by a batter
	x2 = xp - opp_p
	ts = (d.season.astype(str) + d.pitteam).to_numpy(); pts = ts + d.pitcher.to_numpy()
	St = pd.Series(x2).groupby(ts).transform("sum").to_numpy(); nt = pd.Series(x2).groupby(ts).transform("size").to_numpy()
	Sp = pd.Series(x2).groupby(pts).transform("sum").to_numpy(); npp = pd.Series(x2).groupby(pts).transform("size").to_numpy()
	D = (St - Sp) / np.maximum(nt - npp, 1)
	g = pd.DataFrame({"x": x2, "D": D, "k": pts}).groupby("k").agg(x=("x", "mean"), D=("D", "mean"), n=("x", "size")); g = g[g.n >= 300]
	b = np.cov(g.x, g.D, aweights=g.n)[0, 1] / np.cov(g.D, aweights=g.n)
	x3 = x2 - b * D
	ps = (d.season.astype(str) + d.pitcher).to_numpy()
	res = x3 - pd.Series(x3).groupby(ps).transform("mean").to_numpy()
	cs = (d.season.astype(str) + d.f2).to_numpy(); cp = cs + "|" + d.pitcher.to_numpy()
	mm = pd.DataFrame({"r": res, "k": cs}).groupby("k").r.agg(["mean", "var", "size"]); mm = mm[mm["size"] >= 200]
	s2 = np.average(mm["var"], weights=mm["size"]); t2 = max(np.average(mm["mean"] ** 2, weights=mm["size"]) - s2 / mm["size"].mean(), 1e-9)
	k = s2 / t2
	Sc = pd.Series(res).groupby(cs).transform("sum").to_numpy(); nc = pd.Series(res).groupby(cs).transform("size").to_numpy()
	Scp = pd.Series(res).groupby(cp).transform("sum").to_numpy(); ncp = pd.Series(res).groupby(cp).transform("size").to_numpy()
	cat = (Sc - Scp) / (nc - ncp + k)
	ctx[c] = dict(park=pf, opp_p=opp_p, opp_b=opp_b, defence=b * D, catcher=cat)
	print(c, "defence slope %.2f catcher k %.0f" % (b, k), flush=True)

STORIES = [("Arrieta 2015", "pitcher", "arrij001", 2015, lambda q: np.where(q.date < 20150713, "1st half", "2nd half")),
		   ("Sabathia 2008", "pitcher", "sabac001", 2008, lambda q: np.where(q.pitteam == "CLE", "CLE", "MIL")),
		   ("Ramirez 2008", "batter", "ramim002", 2008, lambda q: np.where(q.batteam == "BOS", "BOS", "LAN"))]
rows = []
for name, who, pid, yr, split in STORIES:
	m = ((d[who] == pid) & (d.season == yr)).to_numpy()
	q = d[m].copy()
	q["part"] = split(q)
	sgn = -1.0 if who == "pitcher" else 1.0   # pitcher's credit is runs saved
	lines = {}
	for c in COMP:
		x = q[c].to_numpy()
		if c == "last_res":
			cx = ctx[c]
			pieces = {"res:park": cx["park"][m], "res:opponents": (cx["opp_p"] if who == "pitcher" else cx["opp_b"])[m]}
			if who == "pitcher":
				pieces["res:defence"] = cx["defence"][m]; pieces["res:catcher"] = cx["catcher"][m]
			lines.update(pieces)
			lines["res:unexplained"] = x - sum(pieces.values())
		else:
			cx = ctx[c]
			lines[c + ":context"] = cx["park"][m] + (cx["opp_p"] if who == "pitcher" else cx["opp_b"])[m]
			lines[c + ":own"] = x - lines[c + ":context"]
	parts = sorted(q.part.unique())
	for ln, v in lines.items():
		a = v[q.part.to_numpy() == parts[0]]; b = v[q.part.to_numpy() == parts[1]]
		raw = (q[ln.split(":")[0].replace("res", "last_res")].to_numpy())
		ra = raw[q.part.to_numpy() == parts[0]]; rb = raw[q.part.to_numpy() == parts[1]]
		se = np.sqrt(ra.var() / len(ra) + rb.var() / len(rb)) * 600 if ln.endswith("own") or ln.endswith("unexplained") else 0.0
		rows.append(dict(story=name, line=ln, part1=parts[0], n1=len(a), part2=parts[1], n2=len(b), per600_1=sgn * a.mean() * 600,
						 per600_2=sgn * b.mean() * 600, change=sgn * (b.mean() - a.mean()) * 600, se_change=se))
t = pd.DataFrame(rows)
tot = t.groupby("story")[["per600_1", "per600_2", "change"]].sum().assign(line="TOTAL")
t.round(2).to_csv(HERE / "results/pr3_stories.csv", index=False)
pd.set_option("display.width", 220)
print(t.round(2).to_string()); print(tot.round(2).to_string())
