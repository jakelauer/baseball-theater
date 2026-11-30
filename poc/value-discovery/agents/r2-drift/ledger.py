"""N13 double-count audit and N10 catcher-share anatomy on 2025 Savant pitches.

Run from the worktree root:  python3 -I poc/value-discovery/agents/r2-drift/ledger.py
Reads data/savant_pitch/2025.parquet and scratch/zm_catcher_2025.parquet (a copy of the zone-model agent's
per-catcher joint framing runs for 2025, taken at 01:36 on 30 Nov; its top and bottom ten are in its out/ folder).
The strike-zone map used here is my own simple one (binned by location and batter side, fitted on the other
day-parity), because the zone-model agent's per-pitch file was being rebuilt while this ran. Writes results/ledger.json
and small tables. Hold-out rule (data exist for one season): reliability by odd/even calendar day, declared here.
All values are runs from the hitter's side unless a line says 'defence'.
"""
import json
import pathlib
import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RNG = np.random.default_rng(3)
C = ["game_pk", "game_date", "game_type", "at_bat_number", "pitch_number", "balls", "strikes", "events", "description", "type", "delta_run_exp", "batter", "pitcher", "fielder_2", "launch_speed", "launch_angle", "inning_topbot", "plate_x", "plate_z", "sz_top", "sz_bot", "stand"]
d = pd.read_parquet(ROOT / "data" / "savant_pitch" / "2025.parquet", columns=C)
d = d[d.game_type == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
d["pa"] = d.groupby(["game_pk", "at_bat_number"], sort=False).ngroup()
last = d.groupby("pa").tail(1)
ev = last.set_index("pa").events
bad = {"truncated_pa", "intent_walk", "catcher_interf"}
ok = ev[ev.notna() & ~ev.isin(bad) & (ev != "")].index
d = d[d.pa.isin(ok) & (d.balls <= 3) & (d.strikes <= 2)].copy()
n_pa_all, n_pa = len(ev), d.pa.nunique()
d["final"] = ~d.pa.duplicated(keep="last")
cls = d.loc[d.final].set_index("pa").events.replace({"strikeout_double_play": "strikeout"})
tot = d.groupby("pa").delta_run_exp.sum()
lw_c = tot.groupby(cls).mean()  # linear weight per event class: mean run-expectancy change of the whole PA
d["lw"] = d.pa.map(cls.map(lw_c))
d["cnt"] = d.balls.astype(int) * 3 + d.strikes.astype(int)
# count value V(c): mean linear weight of PAs that passed through count c
pc = d.drop_duplicates(["pa", "cnt"])
V = pc.groupby("cnt").lw.mean()
V00 = V[0]
d["Vc"] = d.cnt.map(V)
d["Vnext"] = np.where(d.final, d.lw, d.groupby("pa").Vc.shift(-1))
d["swing"] = d.Vnext - d.Vc
pa = d.groupby("pa").agg(swing=("swing", "sum"), lw=("lw", "first"))
ident1 = float((pa.swing - (pa.lw - V00)).abs().max())
print(f"PAs: {n_pa} usable of {n_pa_all}; identity battle+last = lw - V(0-0): max abs error {ident1:.2e}")

# ---- contact pieces on the last pitch
f = d[d.final].copy()
f["bip"] = f.type == "X"
b = f[f.bip & f.launch_speed.notna() & f.launch_angle.notna()].copy()
b["evb"] = (b.launch_speed.clip(40, 118) // 3).astype(int)
b["lab"] = (b.launch_angle.clip(-60, 80) // 5).astype(int)
g = b.groupby(["evb", "lab"]).lw.agg(["sum", "count"])
g2 = b.groupby("lab").lw.mean()
b = b.join(g, on=["evb", "lab"])
# expected value of the ball from exit velocity and launch angle: leave-one-out bin mean, shrunk toward the launch-angle mean (10 pseudo-balls)
b["x"] = ((b["sum"] - b.lw) + 10 * b.lab.map(g2)) / (b["count"] - 1 + 10)
b["x"] += b.lw.mean() - b.x.mean()
f["x"] = b.x.reindex(f.index)
xbar_c = f[f.bip & f.x.notna()].groupby("cnt").x.mean()
xbar = float(f.x.mean())
f["x"] = np.where(f.bip & f.x.isna(), f.cnt.map(xbar_c), f.x)  # untracked ball: contact piece set to zero
f["xbar_c"] = f.cnt.map(xbar_c)
f["battle"] = f.Vc - V00
f["inplay_c"] = np.where(f.bip, f.xbar_c - f.Vc, 0.0)  # getting a ball in play at this count, against the count's value
f["contact_c"] = np.where(f.bip, f.x - f.xbar_c, 0.0)  # contact quality given the count
f["field"] = np.where(f.bip, f.lw - f.x, 0.0)  # placement, fielder play, hit detail (not split here)
f["nobip"] = np.where(f.bip, 0.0, f.lw - f.Vc)  # strikeout, walk, hit batter on the last pitch
f["naive_contact"] = np.where(f.bip, f.x - xbar, 0.0)  # contact against the all-counts average
f["count_in_contact"] = np.where(f.bip, f.xbar_c - xbar, 0.0)
f["dup"] = np.where(f.bip, f.Vc - xbar, 0.0)  # (battle + naive contact) minus the correct (battle + inplay_c + contact_c), per ball
ident2 = float((f.battle + f.inplay_c + f.contact_c + f.field + f.nobip - (f.lw - V00)).abs().max())
print(f"identity battle + in-play|count + contact|count + fielding/placement + non-contact last pitch = lw - V(0-0): max abs error {ident2:.2e}")
tab = pd.DataFrame({"V_count": V, "bip_mean_x": xbar_c, "n_bip": f[f.bip].groupby("cnt").size()})
tab.index = [f"{c // 3}-{c % 3}" for c in tab.index]
tab["count_in_contact"] = tab.bip_mean_x - xbar
print("\nCount value and mean expected value of balls in play hit in that count (hitter's side):\n", tab.round(4).to_string())
print(f"all-counts mean ball-in-play value {xbar:.4f}; V(0-0) {V00:.4f}")
res = {"n_pa": int(n_pa), "identity_err": [ident1, ident2], "count_table": tab.round(4).reset_index().to_dict(orient="records"), "xbar": xbar}
f["odd"] = pd.to_datetime(f.game_date).dt.day % 2
PIECES = ["battle", "inplay_c", "contact_c", "field", "nobip", "naive_contact", "count_in_contact", "dup"]


def player_table(key, minpa, label):
	t = f.groupby(key)[PIECES].sum()
	t["pa"] = f.groupby(key).size()
	t["nbip"] = f.groupby(key).bip.sum()
	t = t[t.pa >= minpa]
	# centre the per-ball constants so an average player is zero: dup against the league mean per ball in play
	mu = f.loc[f.bip, "dup"].mean()
	t["dup_c"] = t.dup - mu * t.nbip
	out = {"n": int(len(t)), "sd": t[PIECES + ["dup_c"]].std().round(2).to_dict(), "league_sum": f[PIECES].sum().round(1).to_dict(),
		"r_dup_battle": round(float(np.corrcoef(t.dup_c, t.battle)[0, 1]), 3), "r_countincontact_battle": round(float(np.corrcoef(t.count_in_contact, t.battle)[0, 1]), 3),
		"share_var_naive_from_count": round(float(np.cov(t.count_in_contact, t.naive_contact)[0, 1] / t.naive_contact.var()), 3),
		"max_abs_dup": round(float(t.dup_c.abs().max()), 1), "p95_abs_dup": round(float(t.dup_c.abs().quantile(0.95)), 1)}
	# odd/even reliability per ball in play (rates), players with enough balls in each half
	h = f[f.bip].groupby([key, "odd"])[["naive_contact", "contact_c", "count_in_contact"]].mean().unstack()
	nb = f[f.bip].groupby([key, "odd"]).size().unstack()
	keep = nb.index[(nb.min(axis=1) >= 100)]
	rel = {}
	for c in ["naive_contact", "contact_c", "count_in_contact"]:
		a, bb = h.loc[keep, (c, 0)].to_numpy(), h.loc[keep, (c, 1)].to_numpy()
		r = np.corrcoef(a, bb)[0, 1]
		bs = []
		for _ in range(2000):
			i = RNG.integers(0, len(a), len(a))
			bs.append(np.corrcoef(a[i], bb[i])[0, 1])
		rel[c] = [round(float(r), 3)] + [round(float(q), 3) for q in np.percentile(bs, [2.5, 97.5])]
	out["odd_even_r_per_ball"] = rel
	out["n_rel"] = int(len(keep))
	print(f"\n{label} (n={len(t)}, min {minpa} PA): SD of season totals, runs:", out["sd"])
	print("  double count if battle is ADDED to all-counts contact credit: SD", out["sd"]["dup_c"], "p95 |.|", out["p95_abs_dup"], "max", out["max_abs_dup"], "; r with battle", out["r_dup_battle"])
	print("  share of all-counts contact credit variance that is the count:", out["share_var_naive_from_count"], "; odd/even r per ball (n=%d):" % len(keep), rel)
	return out


res["pitchers"] = player_table("pitcher", 300, "Pitchers")
res["batters"] = player_table("batter", 300, "Batters")

# ---- framing seam: each taken, umpire-judged pitch = location part + call part
jm = d.description.isin(["called_strike", "ball", "blocked_ball"]) & d.plate_x.notna() & d.plate_z.notna() & d.sz_top.notna() & d.sz_bot.notna() & (d.sz_top > d.sz_bot)
d["y"] = np.where(jm, (d.description == "called_strike").astype(float), np.nan)
zn = (d.plate_z - d.sz_bot) / (d.sz_top - d.sz_bot)
d["xb"] = np.where(jm, np.clip(((d.plate_x + 2) * 6).fillna(0), 0, 23).astype(int), -1)  # 2-inch columns
d["zb"] = np.where(jm, np.clip(((zn + 0.8) * 10).fillna(0), 0, 25).astype(int), -1)  # tenths of the batter's zone height
d["par"] = pd.to_datetime(d.game_date).dt.day % 2
m = d[jm].groupby(["stand", "xb", "zb", "par"]).y.agg(["sum", "count"]).reset_index()
m["par"] = 1 - m.par  # each pitch is scored by the map from the other day-parity
m["p"] = (m["sum"] + 0.5) / (m["count"] + 1.0)
d = d.merge(m[["stand", "xb", "zb", "par", "p"]], on=["stand", "xb", "zb", "par"], how="left")
d["p"] = np.where(jm.to_numpy(), d.p.fillna(0.5), np.nan)
j = d.y.notna()
nxt_s = np.where(d.strikes == 2, lw_c["strikeout"], (d.cnt + 1).map(V))
nxt_b = np.where(d.balls == 3, lw_c["walk"], (d.cnt + 3).map(V))
d["price"] = nxt_b - nxt_s  # runs to the hitter of a ball instead of a strike at this count
d["call"] = np.where(j, -(d.y - d.p) * d.price, 0.0)  # hitter's side: an extra strike costs him the price
d["loc"] = np.where(j, d.p * nxt_s + (1 - d.p) * nxt_b - d.Vc, 0.0)
seam = (d.loc[j, "call"] + d.loc[j, "loc"] - d.loc[j, "swing"]).abs()
print(f"\nframing seam: {int(j.sum())} judged takes joined; location part + call part = the pitch's count swing: max abs error {seam.max():.2e}, share over 1e-6: {(seam > 1e-6).mean():.4%}")
print(f"  price of a strike at 3-2: {d.price[(d.balls == 3) & (d.strikes == 2)].iloc[0]:.3f}; at 0-0: {d.price[(d.cnt == 0)].iloc[0]:.3f}  (zone-model quotes 0.58 and 0.07)")
res["framing_seam"] = dict(n=int(j.sum()), max_err=float(seam.max()), share_bad=float((seam > 1e-6).mean()), price_32=float(d.price[(d.balls == 3) & (d.strikes == 2)].iloc[0]), price_00=float(d.price[d.cnt == 0].iloc[0]))
# share of the battle and of the last pitch that is umpire-judged takes
nf = ~d.final
res["shares"] = dict(battle_var_call=float(d.loc[nf, "call"].var() * nf.sum()), n_take_nonfinal=int((j & nf).sum()), n_take_final=int((j & d.final).sum()),
	call_abs_nonfinal=float(d.loc[nf, "call"].abs().sum()), call_abs_final=float(d.loc[d.final, "call"].abs().sum()))

# ---- N10: catcher's share of the battle, cut into call / location-of-takes / everything else
d["call_nf"] = np.where(nf, d.call, 0.0)
d["loc_nf"] = np.where(nf, d["loc"], 0.0)
d["swing_nf"] = np.where(nf, d.swing, 0.0)
d["call_f"] = np.where(d.final, d.call, 0.0)
P = d.groupby("pa").agg(battle=("swing_nf", "sum"), call_nf=("call_nf", "sum"), loc_nf=("loc_nf", "sum"), call_f=("call_f", "sum"),
	pitcher=("pitcher", "last"), batter=("batter", "last"), catcher=("fielder_2", "last"), top=("inning_topbot", "last"), game_date=("game_date", "last"))
P["rest"] = P.battle - P.call_nf - P.loc_nf  # swings, fouls, automatic calls, takes not in the zone table
P = P[P.catcher.notna()]
P["home_def"] = (P.top == "Top").astype(float)
OUT = ["battle", "call_nf", "loc_nf", "rest", "call_f"]


def ridge(P, pen_p, pen_b=150.0, pen_c=600.0):
	"""Defence-side runs per PA = pitcher + batter + catcher + home, ridge with 'prior PA' penalties (count-ledger's design, no umpire term)."""
	ip, up = pd.factorize(P.pitcher)
	ib, ub = pd.factorize(P.batter)
	ic, uc = pd.factorize(P.catcher)
	n, k1, k2, k3 = len(P), len(up), len(ub), len(uc)
	k = k1 + k2 + k3 + 2
	import scipy.sparse as sp
	rows = np.arange(n)
	X = sp.csr_matrix((np.ones(n * 3), (np.r_[rows, rows, rows], np.r_[ip, k1 + ib, k1 + k2 + ic])), shape=(n, k)).tolil()
	X[:, k - 2] = P.home_def.to_numpy()[:, None]
	X[:, k - 1] = 1.0
	X = X.tocsr()
	pen = np.r_[np.full(k1, pen_p), np.full(k2, pen_b), np.full(k3, pen_c), 0.0, 0.0]
	A = (X.T @ X).toarray() + np.diag(pen)
	Y = -P[OUT].to_numpy()  # defence side
	beta = np.linalg.solve(A, X.T @ Y)
	npa = np.bincount(ic, minlength=k3)
	t = pd.DataFrame(beta[k1 + k2:k1 + k2 + k3] * npa[:, None], index=uc, columns=OUT)
	t["pa"] = npa
	return t


zc = pd.read_parquet(HERE / "scratch" / "zm_catcher_2025.parquet")
zc = zc.set_index("fielder_2") if "fielder_2" in zc.columns else zc
cat = {}
for lab, pen_p in [("same_pitcher", 1.0), ("joint", 150.0)]:
	t = ridge(P, pen_p)
	t["zm_framing"] = zc.catcher.reindex(t.index)
	t["zm_naive"] = zc.naive.reindex(t.index)
	t["name"] = zc.name.reindex(t.index)
	r = t[(t.pa >= 1500) & t.zm_framing.notna()].copy()
	x, y = r.zm_framing.to_numpy(), r.battle.to_numpy()

	def stats(x, y):
		c = np.corrcoef(x, y)[0, 1]
		s = np.cov(x, y)[0, 1] / x.var(ddof=1)
		return c, s

	c0, s0 = stats(x, y)
	bs = np.array([stats(x[i], y[i]) for i in (RNG.integers(0, len(x), len(x)) for _ in range(2000))])
	vb = r.battle.var()
	o = dict(n=int(len(r)), sd={c: round(float(r[c].std()), 2) for c in OUT + ["zm_framing"]},
		r_battle_zm=[round(float(c0), 3)] + [round(float(q), 3) for q in np.percentile(bs[:, 0], [2.5, 97.5])],
		slope_battle_on_zm=[round(float(s0), 3)] + [round(float(q), 3) for q in np.percentile(bs[:, 1], [2.5, 97.5])],
		var_share_of_battle={c: round(float(np.cov(r[c], r.battle)[0, 1] / vb), 3) for c in ["call_nf", "loc_nf", "rest"]},
		r_call_nf_zm=round(float(np.corrcoef(r.call_nf, x)[0, 1]), 3), r_call_all_zm=round(float(np.corrcoef(r.call_nf + r.call_f, x)[0, 1]), 3),
		slope_call_all_on_zm=round(float(stats(x, (r.call_nf + r.call_f).to_numpy())[1]), 3),
		r_rest_zm=round(float(np.corrcoef(r.rest, x)[0, 1]), 3), r_loc_zm=round(float(np.corrcoef(r.loc_nf, x)[0, 1]), 3),
		r_battle_minus_call_zm=round(float(np.corrcoef(r.battle - r.call_nf, x)[0, 1]), 3))
	cat[lab] = o
	print(f"\nCatchers, {lab} ridge (n={o['n']}, 1,500+ PA caught):")
	for kk, vv in o.items():
		print("  ", kk, vv)
	if lab == "same_pitcher":
		show = r.sort_values("battle")[["name", "pa", "battle", "call_nf", "loc_nf", "rest", "call_f", "zm_framing"]].round(1)
		print(pd.concat([show.head(6), show.tail(6)]).to_string())
		pd.concat([show.head(10), show.tail(10)]).to_csv(HERE / "results" / "catcher_battle_anatomy_2025.csv", index=False)
		# odd/even-day reliability of each piece (descriptive only)
		odd = pd.to_datetime(P.game_date).dt.day % 2 == 1
		a, bb = ridge(P[odd], pen_p), ridge(P[~odd], pen_p)
		kq = a.index.intersection(bb.index)
		kq = kq[(a.pa.reindex(kq) >= 700) & (bb.pa.reindex(kq) >= 700)]
		o["odd_even_r"] = {c: round(float(np.corrcoef(a.loc[kq, c] / a.loc[kq, "pa"], bb.loc[kq, c] / bb.loc[kq, "pa"])[0, 1]), 3) for c in ["battle", "call_nf", "loc_nf", "rest"]}
		o["n_odd_even"] = int(len(kq))
		print("  odd/even-day r (n=%d):" % len(kq), o["odd_even_r"])
res["catchers"] = cat
json.dump(res, open(HERE / "results" / "ledger.json", "w"), indent=1, default=float)
