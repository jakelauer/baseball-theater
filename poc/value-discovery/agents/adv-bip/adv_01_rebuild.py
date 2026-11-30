"""Adversarial rebuild of play-validate-bip's headline numbers, written independently of its code.

Differences from the target's pipeline, on purpose:
  * join key: date + pitcher + batter + inning + k-th PA of that batter against that pitcher in
    that inning (the target used date + home-side first pitcher + inning + half + batter + k);
  * out model: binned cell means (not k nearest neighbours), at several resolutions, with
    fall-back to a coarser cell when a training cell has < MINN balls; cross-fitted over 5
    game folds, and also fitted in-sample to show what cross-fitting changes;
  * luck: analytic chance variance (binomial / multinomial under "average fielders") instead of
    odd/even splits, so no split assumption is used.

Run from the worktree root:
  python3 poc/value-discovery/agents/adv-bip/adv_01_rebuild.py 2025
  python3 poc/value-discovery/agents/adv-bip/adv_01_rebuild.py 2024partial   (raw days so far)
Writes results/adv_<season>.json.
"""
from __future__ import annotations

import glob
import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SAV = ROOT / "poc/value-discovery/data/savant_pitch"
RES = HERE / "results"
SEED = 7
NFOLD = 5
MINN = 15
PHI = 0.465
OUT: dict = {}

SCOLS = ["game_date", "game_type", "game_pk", "at_bat_number", "pitch_number", "inning", "inning_topbot", "batter", "pitcher", "events", "stand",
	"launch_speed", "launch_angle", "hc_x", "hc_y", "hit_distance_sc", "home_team"]


def reg_map() -> pd.Series:
	parts = [pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(WARDATA / "register/people-*.csv")))]
	r = pd.concat(parts).dropna()
	r["key_mlbam"] = r.key_mlbam.astype(int)
	dup = r.key_mlbam.duplicated(keep=False) & ~r.duplicated(keep=False)
	OUT["register_mlbam_with_conflicting_retro_ids"] = int(r[dup].key_mlbam.nunique())
	return r.drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro


def load_savant(tag: str) -> pd.DataFrame:
	if tag == "2024partial":
		files = sorted(glob.glob(str(SAV / "raw/2024-*.parquet")))
		s = pd.concat([pd.read_parquet(f, columns=SCOLS) for f in files], ignore_index=True)
		OUT["savant_days"] = [pathlib.Path(files[0]).stem, pathlib.Path(files[-1]).stem, len(files)]
	else:
		s = pd.read_parquet(SAV / f"{tag}.parquet", columns=SCOLS)
	for c in ("game_pk", "at_bat_number", "pitch_number", "inning", "batter", "pitcher", "launch_speed", "launch_angle", "hc_x", "hc_y", "hit_distance_sc"):
		s[c] = pd.to_numeric(s[c], errors="coerce")  # raw day files can hold object columns
	return s


def join(tag: str) -> pd.DataFrame:
	season = 2024 if tag == "2024partial" else int(tag)
	reg = reg_map()
	s = load_savant(tag)
	s = s[(s.game_type == "R") & s.events.notna() & (s.events != "") & (s.events != "truncated_pa")]
	s = s.sort_values(["game_pk", "at_bat_number", "pitch_number"]).drop_duplicates(["game_pk", "at_bat_number"], keep="last").copy()
	s["date"] = s.game_date.astype(str).str.replace("-", "").astype(int)
	s["bat_r"] = s.batter.map(reg)
	s["pit_r"] = s.pitcher.map(reg)
	OUT["savant_pa"] = int(len(s))
	OUT["savant_pa_missing_id"] = int((s.bat_r.isna() | s.pit_r.isna()).sum())
	s = s.dropna(subset=["bat_r", "pit_r"])
	s["k"] = s.sort_values("at_bat_number").groupby(["date", "pit_r", "bat_r", "inning"]).cumcount()
	ecols = ["gid", "date", "inning", "batteam", "pitteam", "batter", "pitcher", "pa", "bip", "ev0", "bbt", "dre", "single", "double", "triple", "roe", "firstf", "site"] + [f"f{i}" for i in range(2, 10)]
	e = pd.read_parquet(WARDATA / f"events/{season}.parquet", columns=ecols)
	e = e[e.pa == 1].copy()
	e["row_in_pa"] = np.arange(len(e))
	lw = e.groupby("ev0").dre.mean()  # season linear weight of each event: the prior study's value scale
	e["v"] = e.ev0.map(lw)
	if tag == "2024partial":
		e = e[(e.date >= s.date.min()) & (e.date <= s.date.max())]
	e["k"] = e.groupby(["date", "pitcher", "batter", "inning"]).cumcount()
	key_e = ["date", "pitcher", "batter", "inning", "k"]
	sv = s.drop(columns=["batter", "pitcher"]).rename(columns={"pit_r": "pitcher", "bat_r": "batter"})
	dupe_s = int(sv.duplicated(key_e).sum())
	dupe_e = int(e.duplicated(key_e).sum())
	m = e.merge(sv, on=key_e, how="left", indicator=True, suffixes=("", "_sv"))
	ok = m._merge == "both"
	OUT["join"] = {"retro_pa": int(len(e)), "matched": int(ok.sum()), "rate": float(ok.mean()), "dup_keys_savant": dupe_s, "dup_keys_retro": dupe_e,
		"retro_rows_after_merge": int(len(m)), "savant_pa_used_twice": int(m[ok].duplicated(["game_pk", "at_bat_number"]).sum())}
	m = m[ok]
	gm = m.groupby("gid").game_pk.nunique()
	OUT["join"]["gids_with_two_game_pks"] = int((gm > 1).sum())
	# event agreement
	sv_hit = m.events.isin(["single", "double", "triple", "home_run"])
	rs_hit = m.ev0.isin(["1B", "2B", "3B", "HR"])
	OUT["join"]["hit_agreement"] = float((sv_hit == rs_hit).mean())
	b = m[(m.bip == 1) & (m.ev0 != "HR") & m.bbt.isin(["G", "F", "L", "B"])].copy()
	OUT["inpark_balls_matched"] = int(len(b))
	b = b[b.launch_speed.notna() & b.launch_angle.notna() & b.hc_x.notna()].copy()
	OUT["inpark_balls_full"] = int(len(b))
	b["spray"] = np.degrees(np.arctan2(b.hc_x - 125.42, 198.27 - b.hc_y))
	b["made"] = ((b.single + b.double + b.triple + b.roe) == 0).astype(float)
	b["D"] = -(b.v - b.v.mean())
	b["Tm"] = b.groupby("bbt").D.transform("mean")
	b["pot"] = b.D - b.Tm
	b["firstf"] = b.firstf.fillna(0).astype(int)
	b["season"] = season
	return b.reset_index(drop=True)


def cells(b: pd.DataFrame, level: str) -> list[np.ndarray]:
	"""Cell keys from fine to coarse (fall-back chain)."""
	ev, la, sp, st = b.launch_speed.to_numpy(), b.launch_angle.to_numpy(), b.spray.to_numpy(), (b.stand == "L").to_numpy().astype(int)
	bbt = b.bbt.map({"G": 0, "F": 1, "L": 2, "B": 3}).to_numpy()

	def key(*arrs):
		return pd.factorize(pd.Series(list(zip(*arrs))))[0]

	coarse = [key(bbt)]
	if level == "type":
		return coarse
	evla6 = key(np.floor(ev / 6), np.floor(la / 6))
	if level == "evla6":
		return [evla6] + coarse
	evla3 = key(np.floor(ev / 3), np.floor(la / 3))
	if level == "evla3":
		return [evla3, evla6] + coarse
	sp15 = key(np.floor(ev / 3), np.floor(la / 3), np.floor(sp / 15), st)
	sp15c = key(np.floor(ev / 6), np.floor(la / 6), np.floor(sp / 15), st)
	if level == "evla3_sp15":
		return [sp15, sp15c, evla6] + coarse
	sp5 = key(np.floor(ev / 2), np.floor(la / 2), np.floor(sp / 5), st)
	if level == "evla2_sp5":
		return [sp5, sp15, sp15c, evla6] + coarse
	dist = b.hit_distance_sc.fillna(-50).to_numpy()
	dd = key(np.floor(ev / 3), np.floor(la / 3), np.floor(sp / 10), np.floor(dist / 15), st)
	if level == "evla3_sp10_dist15_LEAKY":
		return [dd, sp15, sp15c, evla6] + coarse
	raise ValueError(level)


def cell_fit(keys: list[np.ndarray], Y: np.ndarray, fold: np.ndarray | None) -> np.ndarray:
	"""Cell means of each column of Y, from other folds (fold given) or in-sample (fold None), with fall-back."""
	out = np.full(Y.shape, np.nan)
	folds = [None] if fold is None else range(NFOLD)
	for f in folds:
		te = np.ones(len(Y), bool) if f is None else fold == f
		tr = np.ones(len(Y), bool) if f is None else fold != f
		got = np.zeros(len(Y), bool)
		for kk in keys:
			df = pd.DataFrame(Y[tr]).groupby(kk[tr])
			n = df.size()
			mu = df.mean()
			mu = mu[n >= MINN]
			idx = pd.Index(mu.index)
			pos = idx.get_indexer(kk)
			use = te & ~got & (pos >= 0)
			out[use] = mu.to_numpy()[pos[use]]
			got |= use
		rest = te & ~got
		out[rest] = Y[tr].mean(axis=0)
	return out


def pieces(b: pd.DataFrame, level: str, fold: np.ndarray | None) -> dict:
	keys = cells(b, level)
	made = b.made.to_numpy()
	v = b.v.to_numpy()
	who = np.column_stack([(made == 1) & (b.firstf.to_numpy() == j) for j in range(1, 10)]).astype(float)
	Y = np.column_stack([made, v * made, v * (1 - made), who])
	r = cell_fit(keys, Y, fold)
	p = np.clip(r[:, 0], 1e-6, 1 - 1e-6)
	vo = r[:, 1] / p
	vh = r[:, 2] / (1 - p)
	pj = r[:, 3:]
	s = pj.sum(axis=1)
	pj = pj * (p / np.where(s > 0, s, 1))[:, None]
	delta = vh - vo  # runs saved by turning this ball into an out
	RF = (made - p) * delta
	brier = 1 - np.mean((made - p) ** 2) / np.var(made)
	return {"p": p, "delta": delta, "RF": RF, "pj": pj, "brier": brier}


def slope(y, x):
	return float(np.cov(x, y)[0, 1] / np.var(x, ddof=1))


def main(tag: str) -> None:
	b = join(tag)
	print(json.dumps(OUT, indent=1))
	rng = np.random.default_rng(SEED)
	games = b.gid.unique()
	gf = pd.Series(rng.integers(0, NFOLD, len(games)), index=games)
	fold = b.gid.map(gf).to_numpy()
	pot = b.pot.to_numpy()
	team = (b.pitteam).to_numpy()

	# ---------- worry 1: does the "fielder-play share of the pot" depend on model resolution?
	res = {}
	keep = {}
	for level in ("type", "evla6", "evla3", "evla3_sp15", "evla2_sp5", "evla3_sp10_dist15_LEAKY"):
		for cf in (True, False):
			pc = pieces(b, level, fold if cf else None)
			chance = pc["p"] * (1 - pc["p"]) * pc["delta"] ** 2
			tRF = pd.Series(pc["RF"]).groupby(team).sum()
			tch = pd.Series(chance).groupby(team).sum()
			row = {"share_of_pot_slope": round(slope(pc["RF"], pot), 3), "brier_skill": round(float(pc["brier"]), 3),
				"chance_var_share_of_pot_var": round(float(chance.mean() / pot.var()), 3),
				"team_RF_sd": round(float(tRF.std()), 1), "team_chance_sd": round(float(np.sqrt(tch.mean())), 1),
				"team_signal_sd": round(float(np.sqrt(max(tRF.var() - tch.mean(), 0))), 1)}
			res[f"{level}|{'crossfit' if cf else 'in-sample'}"] = row
			print(level, "crossfit" if cf else "in-sample", row, flush=True)
			if cf:
				keep[level] = pc
	OUT["resolution"] = res

	# ---------- main level comparable to the target (EV, LA, spray, side), cross-fitted
	L = "evla3_sp15"
	pc = keep[L]
	b["RF"] = pc["RF"]
	b["chance"] = pc["p"] * (1 - pc["p"]) * pc["delta"] ** 2
	# pitcher: under the prior rule as coded he keeps his own RF minus PHI x n x team-average RF per ball
	b["stint"] = b.pitteam + "|" + b.pitcher
	st = b.groupby("stint").agg(n=("RF", "size"), RF=("RF", "sum"), ch=("chance", "sum"), team=("pitteam", "first"))
	tmean = b.groupby("pitteam").RF.mean()
	st["kept_prior"] = st.RF - PHI * st.n * st.team.map(tmean)
	st["kept_perplay"] = (1 - PHI) * st.RF
	sr = st[st.n >= 330]
	# does the pitcher control RF at all? within-team pitcher RF vs pure chance
	st["RF_within"] = st.RF - st.n * st.team.map(tmean)
	sr = st[st.n >= 330]
	OUT["pitchers"] = {"n_starters": int(len(sr)), "RMS own RF (no split)": float(np.sqrt((sr.RF ** 2).mean())), "RMS RF kept, prior as coded": float(np.sqrt((sr.kept_prior ** 2).mean())),
		"RMS RF kept, per play 0.465": float(np.sqrt((sr.kept_perplay ** 2).mean())),
		"var within-team RF per starter": float(sr.RF_within.var()), "mean chance var per starter": float(sr.ch.mean()),
		"starter RF signal share (1 - chance/observed)": float(1 - sr.ch.mean() / sr.RF_within.var())}
	print("pitchers", OUT["pitchers"], flush=True)

	# ---------- fielders: variant-B style per-fielder credit and its chance variance
	made = b.made.to_numpy()
	delta = pc["delta"]
	p = pc["p"]
	rows = []
	for j in range(3, 10):
		pj = pc["pj"][:, j - 1]
		mj = ((made == 1) & (b.firstf.to_numpy() == j)).astype(float)
		cred = (mj * (1 - p) - (1 - made) * pj) * delta
		chv = (pj * (1 - p) ** 2 + (1 - p) * pj ** 2) * delta ** 2  # variance of cred if outcomes follow the model
		rows.append(pd.DataFrame({"player": b[f"f{j}"].to_numpy(), "team": team, "pos": j, "cred": cred, "chv": chv, "odd": (b.date % 2).to_numpy()}))
	Fl = pd.concat(rows)
	F = Fl.groupby(["team", "player", "pos"]).agg(cred=("cred", "sum"), chv=("chv", "sum"), n=("cred", "size")).reset_index()
	Fr = F[F.n >= 2000]
	sig = 1 - Fr.chv.mean() / Fr.cred.var()
	OUT["fielders"] = {"n_regular_fielder_stints": int(len(Fr)), "SD credit": float(Fr.cred.std()), "chance SD (RMS)": float(np.sqrt(Fr.chv.mean())), "signal share of variance": float(sig)}
	for pos in (6, 8):
		g = Fr[Fr.pos == pos]
		OUT["fielders"][f"pos{pos}"] = {"n": int(len(g)), "SD": float(g.cred.std()), "chance SD": float(np.sqrt(g.chv.mean())), "signal share": float(1 - g.chv.mean() / g.cred.var())}
	print("fielders", OUT["fielders"], flush=True)
	tm = b.groupby("pitteam").agg(RF=("RF", "sum"), ch=("chance", "sum"))
	OUT["team"] = {"SD RF": float(tm.RF.std()), "chance SD": float(np.sqrt(tm.ch.mean())), "signal share": float(1 - tm.ch.mean() / tm.RF.var())}
	# bootstrap the team signal share over team-seasons
	bs = []
	for _ in range(2000):
		i = rng.integers(0, len(tm), len(tm))
		x = tm.iloc[i]
		bs.append(1 - x.ch.mean() / x.RF.var())
	OUT["team"]["signal share 95%"] = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
	print("team", OUT["team"], flush=True)

	# ---------- worry 4: park effects inside RF. Visiting defences in each park: is there a park signal beyond chance?
	b["park"] = b.site
	vis = b[b.pitteam != b.groupby("site").pitteam.transform(lambda x: x.mode().iloc[0])]
	pk = vis.groupby("park").agg(RF=("RF", "sum"), ch=("chance", "sum"), n=("RF", "size"))
	pk = pk[pk.n >= 1000]
	rate = pk.RF / pk.n
	chance_rate_var = (pk.ch / pk.n ** 2).mean()
	park_sd_per_ball = float(np.sqrt(max(rate.var() - chance_rate_var, 0)))
	home = b[b.pitteam == b.groupby("site").pitteam.transform(lambda x: x.mode().iloc[0])]
	hp = home.groupby("park").agg(RF=("RF", "sum"), n=("RF", "size"))
	hrate = (hp.RF / hp.n).reindex(rate.index)
	nh = float(hp.n.median())
	OUT["park"] = {"n_parks": int(len(pk)), "visitor RF rate SD per ball": float(rate.std()), "chance SD per ball": float(np.sqrt(chance_rate_var)),
		"park SD per ball beyond chance": park_sd_per_ball, "park SD in runs per team-season of home balls (x median home in-park balls)": park_sd_per_ball * nh,
		"corr(home defence RF rate at home, visiting defences' RF rate there)": float(np.corrcoef(hrate, rate)[0, 1])}
	# home vs road for the same team's defence
	b["is_home"] = b.pitteam == b.groupby("site").pitteam.transform(lambda x: x.mode().iloc[0])
	hr = b.groupby(["pitteam", "is_home"]).RF.mean().unstack()
	OUT["park"]["corr(team RF rate home, same team road)"] = float(np.corrcoef(hr[True], hr[False])[0, 1])
	print("park", OUT["park"], flush=True)

	RES.mkdir(exist_ok=True)
	(RES / f"adv_{tag}.json").write_text(json.dumps(OUT, indent="\t", default=float) + "\n")


if __name__ == "__main__":
	main(sys.argv[1] if len(sys.argv) > 1 else "2025")
