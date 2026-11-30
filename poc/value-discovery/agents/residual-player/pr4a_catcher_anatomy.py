"""P-R4a: what is the catcher's share of the count battle made of? (Savant 2024 and 2025)

Run from the worktree root:
    nice -n 19 python3 poc/value-discovery/agents/residual-player/pr4a_catcher_anatomy.py

r2-drift found the catcher's same-pitcher battle share is 20% calls (framing) and 72% "location of takes".
Theory tested here: the 72% is not where the catcher had pitches thrown; it is the batter's take decision
leaking in, because "location of takes" is the league value of a TAKE at that spot, so it mixes the
location of the pitch with the batter's choice to take it.
Every battle pitch (not the last of its PA) splits exactly:
    sw = L + dec + out
    L   = league value of any pitch at that location, count and batter side (fit on the other day parity)
    dec = league value given the batter's decision (take or swing) there, minus L
    out = sw minus the league value given location, count, side and decision: the call on a take (framing),
          the foul/whiff result on a swing
r2-drift's "location of takes" = (L + dec) on takes; "calls" = out on takes; "rest" = everything on swings.
Run value sw = count value after minus before (count-ledger's per-season count values); battle only, so no
event weights are needed. Catcher effect per piece: same-pitcher design, y = pitcher-season + batter-season
+ catcher-season, alternating shrunk means with r2-drift's penalties (1, 150, 600 PA). Catchers with 1,500+
PA caught. Reliability: fitted separately on odd and even game dates. Year to year 2024 -> 2025.
Defence-side sign: a positive catcher number = runs saved.
Also P-R1 (coaching): pitch-mix change 2024 -> 2025 for pitchers who changed teams vs stayed.
"""
from pathlib import Path
import numpy as np
import pandas as pd

LAB = Path("poc/value-discovery")
HERE = LAB / "agents/residual-player"
RNG = np.random.default_rng(5)
CV = pd.read_csv(LAB / "agents/count-ledger/results/count_values.csv")
COLS = ["game_pk", "game_date", "at_bat_number", "pitch_number", "batter", "pitcher", "fielder_2", "stand", "balls", "strikes", "description",
		"plate_x", "plate_z", "sz_top", "sz_bot", "game_type", "inning_topbot", "home_team", "away_team", "pitch_type", "events"]
TAKE = {"ball", "called_strike", "blocked_ball", "pitchout", "automatic_ball", "automatic_strike", "intent_ball", "hit_by_pitch"}
PIECES = ["L_take", "dec_take", "call", "L_swing", "dec_swing", "swres"]


def load(y):
	d = pd.read_parquet(LAB / f"data/savant_pitch/{y}.parquet", columns=COLS)
	d = d[d.game_type == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
	d["season"] = y
	return d


def ledger(d, y):
	cv = CV[CV.season == y].set_index(["balls", "strikes"]).V
	d = d[d.balls.between(0, 3) & d.strikes.between(0, 2)].copy()
	g = d.groupby(["game_pk", "at_bat_number"])
	d["last"] = g.pitch_number.transform("max") == d.pitch_number
	nb = g.balls.shift(-1); ns = g.strikes.shift(-1)
	b = d[~d["last"] & nb.notna()].copy()
	b["sw"] = cv.reindex(pd.MultiIndex.from_arrays([nb[b.index].astype(int), ns[b.index].astype(int)])).to_numpy() - \
		cv.reindex(pd.MultiIndex.from_arrays([b.balls.astype(int), b.strikes.astype(int)])).to_numpy()
	b = b[b.sw.notna() & b.plate_x.notna() & b.plate_z.notna() & (b.sz_top > b.sz_bot)]
	b["tk"] = b.description.isin(TAKE)
	b["xb"] = np.clip(np.floor(b.plate_x / (2 / 12)), -15, 14).astype(int)
	b["zb"] = np.clip(np.floor((b.plate_z - b.sz_bot) / (b.sz_top - b.sz_bot) / 0.1), -10, 19).astype(int)
	b["c"] = b.balls * 3 + b.strikes
	b["par"] = pd.to_datetime(b.game_date).dt.dayofyear % 2
	return b


def cellmean(fit, app, keys, k=20):
	"""Shrunk cell means fitted on `fit`, applied to `app`. Full cell (x, z, side, count[, decision]) is shrunk
	toward (location-only cell value + count offset); the location-only cell is shrunk toward the decision mean."""
	dk = ["tk"] if "tk" in keys else []
	l1k = ["xb", "zb", "stand"] + dk
	s1 = fit.groupby(l1k).sw.agg(["sum", "size"])
	gm = fit.groupby(dk).sw.mean() if dk else pd.Series([fit.sw.mean()])
	b1 = gm.reindex(app[dk[0]]).to_numpy() if dk else np.full(len(app), fit.sw.mean())
	m1 = s1.reindex(pd.MultiIndex.from_frame(app[l1k]))
	e1 = (m1["sum"].fillna(0).to_numpy() + k * b1) / (m1["size"].fillna(0).to_numpy() + k)
	cm = fit.groupby(["c"] + dk).sw.mean()
	off = cm.reindex(pd.MultiIndex.from_frame(app[["c"] + dk]) if dk else app.c).to_numpy() - b1
	off = np.nan_to_num(off)
	s2 = fit.groupby(keys).sw.agg(["sum", "size"])
	m2 = s2.reindex(pd.MultiIndex.from_frame(app[keys]))
	return (m2["sum"].fillna(0).to_numpy() + k * (e1 + off)) / (m2["size"].fillna(0).to_numpy() + k)


def pieces(b):
	for p in (0, 1):
		fit, app = b[b.par != p], b[b.par == p]
		L = cellmean(fit, app, ["xb", "zb", "stand", "c"])
		LD = cellmean(fit, app, ["xb", "zb", "stand", "c", "tk"])
		b.loc[app.index, "L"] = L; b.loc[app.index, "LD"] = LD
	b["dec"] = b.LD - b.L
	b["out"] = b.sw - b.LD
	t = b["tk"]
	for nm, val in (("L_take", b.L * t), ("dec_take", b.dec * t), ("call", b.out * t),
					("L_swing", b.L * ~t), ("dec_swing", b.dec * ~t), ("swres", b.out * ~t)):
		b[nm] = val
	assert (b[PIECES].sum(axis=1) - b.sw).abs().max() < 1e-9
	return b


def catcher_effects(pa, col):
	y = -pa[col].to_numpy()  # defence side
	keys = {"p": (pa.pitcher.to_numpy(), 1.0), "b": (pa.batter.to_numpy(), 150.0), "c": (pa.fielder_2.to_numpy(), 600.0)}
	eff = {k: np.zeros(len(pa)) for k in keys}
	for _ in range(15):
		for k, (key, pen) in keys.items():
			r = y - sum(v for k2, v in eff.items() if k2 != k)
			g = pd.Series(r).groupby(key)
			eff[k] = g.transform("sum").to_numpy() / (g.transform("size").to_numpy() + pen)
	s = pd.DataFrame({"c": pa.fielder_2.to_numpy(), "e": eff["c"]}).groupby("c").agg(e=("e", "first"), n=("e", "size"))
	s["runs"] = s.e * s.n
	return s


res = {}
seasons = {}
mixes = {}
for y in (2024, 2025):
	d = load(y)
	d["pteam"] = np.where(d.inning_topbot == "Top", d.home_team, d.away_team)
	# pitch mix per pitcher-season (all pitches), and his team(s)
	mx = d[d.pitch_type.notna()].groupby(["pitcher", "pitch_type"]).size().unstack(fill_value=0)
	tm = d.groupby("pitcher").pteam.agg(["nunique", "first"])
	mixes[y] = (mx, tm)
	b = pieces(ledger(d, y))
	pa = b.groupby(["game_pk", "at_bat_number"]).agg(pitcher=("pitcher", "first"), batter=("batter", "first"), fielder_2=("fielder_2", "first"),
		par=("par", "first"), **{p: (p, "sum") for p in PIECES}).reset_index()
	pa["battle"] = pa[PIECES].sum(axis=1)
	pa["loc_takes"] = pa.L_take + pa.dec_take
	pa["rest"] = pa.L_swing + pa.dec_swing + pa.swres
	pa["L_all"] = pa.L_take + pa.L_swing
	pa["dec_all"] = pa.dec_take + pa.dec_swing
	seasons[y] = pa
	print(y, "battle pitches", len(b), "PAs", len(pa), flush=True)
	del d, b
COMPS = ["battle", "call", "loc_takes", "rest", "L_all", "dec_all", "swres", "L_take", "dec_take", "L_swing", "dec_swing"]
rows, cats = [], {}
for y, pa in seasons.items():
	full = {c: catcher_effects(pa, c) for c in COMPS}
	half = {(c, h): catcher_effects(pa[pa.par == h].reset_index(drop=True), c) for c in COMPS for h in (0, 1)}
	reg = full["battle"].index[full["battle"].n >= 1500]
	tb = pd.DataFrame({c: full[c].runs.reindex(reg) for c in COMPS})
	cats[y] = tb
	vb = tb.battle.var()
	for c in COMPS:
		a = half[(c, 0)].reindex(reg); bb = half[(c, 1)].reindex(reg)
		ok = (a.n >= 600) & (bb.n >= 600)
		rel = np.corrcoef(a.e[ok], bb.e[ok])[0, 1]
		bs = []
		idx = np.where(ok)[0]
		for _ in range(1000):
			i = RNG.choice(idx, len(idx))
			bs.append(np.corrcoef(a.e.to_numpy()[i], bb.e.to_numpy()[i])[0, 1])
		rows.append(dict(season=y, piece=c, n_catchers=len(reg), sd_runs=tb[c].std(), share_of_battle_var=np.cov(tb[c], tb.battle)[0, 1] / vb,
						 r_with_call=np.corrcoef(tb[c], tb.call)[0, 1], odd_even_r=rel, oe_lo=np.percentile(bs, 2.5), oe_hi=np.percentile(bs, 97.5)))
t = pd.DataFrame(rows)
# year to year for catchers in both seasons
both = cats[2024].join(cats[2025], lsuffix="_24", rsuffix="_25", how="inner")
y2y = []
for c in COMPS:
	x, z = both[c + "_24"].to_numpy(), both[c + "_25"].to_numpy()
	bs = [np.corrcoef(x[i], z[i])[0, 1] for i in (RNG.integers(0, len(x), len(x)) for _ in range(1000))]
	y2y.append(dict(piece=c, n=len(x), r_2024_2025=np.corrcoef(x, z)[0, 1], lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
y2y = pd.DataFrame(y2y)
t = t.merge(y2y, on="piece")
t.round(3).to_csv(HERE / "results/pr4a_catcher_pieces.csv", index=False)
# share of "location of takes" that is the batter's take decision vs true location, bootstrap over catchers
sh = []
for y, tb in cats.items():
	v = tb.loc_takes.var()
	bsd, bsl = [], []
	for _ in range(2000):
		i = RNG.integers(0, len(tb), len(tb)); q = tb.iloc[i]
		bsd.append(np.cov(q.dec_take, q.loc_takes)[0, 1] / q.loc_takes.var()); bsl.append(np.cov(q.L_take, q.loc_takes)[0, 1] / q.loc_takes.var())
	sh.append(dict(season=y, dec_share=np.cov(tb.dec_take, tb.loc_takes)[0, 1] / v, dec_lo=np.percentile(bsd, 2.5), dec_hi=np.percentile(bsd, 97.5),
				   L_share=np.cov(tb.L_take, tb.loc_takes)[0, 1] / v, L_lo=np.percentile(bsl, 2.5), L_hi=np.percentile(bsl, 97.5),
				   r_dec_take_dec_swing=np.corrcoef(tb.dec_take, tb.dec_swing)[0, 1], r_L_take_L_swing=np.corrcoef(tb.L_take, tb.L_swing)[0, 1]))
sh = pd.DataFrame(sh)
sh.round(3).to_csv(HERE / "results/pr4a_loc_takes_split.csv", index=False)
pd.set_option("display.width", 250)
print(t.round(3).to_string()); print(sh.round(3).to_string())

# ---- pitch-mix change of movers (P-R1, coaching/usage) ----
(m4, t4), (m5, t5) = mixes[2024], mixes[2025]
cols = m4.columns.union(m5.columns)
m4 = m4.reindex(columns=cols, fill_value=0); m5 = m5.reindex(columns=cols, fill_value=0)
ids = m4.index.intersection(m5.index)
ids = [i for i in ids if m4.loc[i].sum() >= 500 and m5.loc[i].sum() >= 500 and t4.loc[i, "nunique"] == 1 and t5.loc[i, "nunique"] == 1]
s4 = m4.loc[ids].div(m4.loc[ids].sum(1), axis=0); s5 = m5.loc[ids].div(m5.loc[ids].sum(1), axis=0)
chg = 0.5 * (s4 - s5).abs().sum(1)
mover = pd.Series([t4.loc[i, "first"] != t5.loc[i, "first"] for i in ids], index=ids)
mix = pd.DataFrame({"mix_change": chg, "mover": mover})
mix.to_parquet(HERE / "scratch/mix_change.parquet")
dm = chg[mover].mean() - chg[~mover].mean()
bs = []
for _ in range(2000):
	a = RNG.choice(chg[mover].to_numpy(), mover.sum()); b2 = RNG.choice(chg[~mover].to_numpy(), (~mover).sum())
	bs.append(a.mean() - b2.mean())
print("pitch-mix change (share of pitches re-allocated) movers %.3f (n %d) stayers %.3f (n %d) diff %.3f (%.3f, %.3f)" % (
	chg[mover].mean(), mover.sum(), chg[~mover].mean(), (~mover).sum(), dm, np.percentile(bs, 2.5), np.percentile(bs, 97.5)))
pd.DataFrame([dict(movers=chg[mover].mean(), n_m=int(mover.sum()), stayers=chg[~mover].mean(), n_s=int((~mover).sum()), diff=dm,
				   lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5))]).round(4).to_csv(HERE / "results/pr1_mix_change.csv", index=False)
