"""Runner presence: what a team gains beyond the usual while a given player is on base.

The owner's idea: credit a runner with the team's extra gain while he is on base -- the
batter's extra bases, other runners moving up, wild pitches, passed balls, balks, errors
and rushed throws -- and make the credit depend on which base he is on and whether the
base ahead of him is open.

Every play with at least one runner on has a "leftover", in runs (change in run
expectancy), split into two layers so each can be tested on its own:

  adv   advancement leftover: the play's value minus the usual value of that event in that
        base-out state. The event itself (single, ground out, wild pitch ...) is taken as
        given; this is what the runners and the defence did with it.
  bat   batter leftover: the usual value of the event minus what this batter is expected
        to produce in this base-out state. His expectation comes from his own season with
        the bases EMPTY, so no runner (and not this plate appearance) is in his baseline.
        This is "did the batter do better than himself with this runner on".

A runner's own steals, caught stealings and pickoffs are his plain baserunning already;
those events are kept out of the leftover and reported as `steal`, so nothing is counted
twice. Wild pitches, passed balls, balks, defensive indifference and other advances with
no named runner stay in.

Slots: 1o = on first, second open; 1x = on first, second occupied; 2o = on second, third
open; 2x = on second, third occupied; 3 = on third. The weight of each slot is estimated,
not chosen: on TRAINING seasons (1998-2014) the play's leftover is regressed on the
quality of the runner standing in each slot, where a runner's quality is his own
equal-split advancement rate in every OTHER training season. A slot where a good runner's
quality shows up strongly in the team's leftover gets a large weight. A play's leftover is
then shared among the runners on base in proportion to their slots' weights. A second
regression, on Statcast sprint speed (2016-2025), checks the same weights from outside.

Output: data/presence.parquet (per season, team, player, game-parity half) and
results/r1_presence_slot_weights.json.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import sources
from assemble import DATA, RES, TRAIN_END
from credit import pooled_tables

YEARS = list(range(1998, 2026))
SLOTS = ["1o", "1x", "2o", "2x", "3"]
COLS = ["season", "gid", "batteam", "batter", "pa", "bip", "ev", "ev0", "bbt", "s_pre", "dre", "br1_pre", "br2_pre", "br3_pre",
	"sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3"]


def load() -> pd.DataFrame:
	t = pooled_tables(YEARS)
	parts = []
	for y in YEARS:
		d = pd.read_parquet(DATA / "events" / f"{y}.parquet", columns=COLS)
		d = d.join(t["e_ev"], on=["ev", "s_pre"]).join(t["off_ev"], on=["season", "ev"]).join(t["lw"], on=["season", "ev0"])
		is_pa = d.pa == 1
		d["exp_ev"] = (d.e_ev + d.off_ev).where(is_pa, 0.0).fillna(0.0)
		d["lw"] = d.lw.where(is_pa, 0.0).fillna(0.0)
		order = {g: i for i, g in enumerate(sorted(d.gid.unique()))}
		d["half"] = d.gid.map(order) % 2
		parts.append(d.drop(columns=["e_ev", "off_ev", "ev", "bbt", "bip"]))
	return pd.concat(parts, ignore_index=True)


def batter_expectation(d: pd.DataFrame) -> pd.Series:
	"""Expected run value of a plate appearance given the base-out state and the batter's own
	bases-empty season (regressed toward the league by 100 PA). The state's slope on batter
	quality is fitted per state: a good hitter is worth more with men on."""
	pa = d[d.pa == 1]
	empty = pa[pa.s_pre < 3]
	g = empty.groupby(["season", "batter"]).lw.agg(["sum", "size"])
	lg = empty.groupby("season").lw.mean()
	prof = ((g["sum"] - g["size"] * g.index.get_level_values("season").map(lg)) / (g["size"] + 100)).rename("prof")
	x = pa.join(prof, on=["season", "batter"]).prof.fillna(0.0)
	base = pa.groupby(["season", "s_pre"]).exp_ev.transform("mean")
	xy = (x * (pa.exp_ev - base)).groupby(pa.s_pre).sum()
	xx = (x * x).groupby(pa.s_pre).sum()
	slope = (xy / xx).rename("slope")
	out = pd.Series(0.0, index=d.index)
	out.loc[pa.index] = base + pa.s_pre.map(slope) * x
	return out


def slot_frame(d: pd.DataFrame) -> pd.DataFrame:
	"""One row per (play, runner) for plays with someone on base and no named steal/pickoff."""
	on1, on2, on3 = d.br1_pre.notna(), d.br2_pre.notna(), d.br3_pre.notna()
	parts = []
	for slot, mask, col in (("1o", on1 & ~on2, "br1_pre"), ("1x", on1 & on2, "br1_pre"), ("2o", on2 & ~on3, "br2_pre"), ("2x", on2 & on3, "br2_pre"), ("3", on3, "br3_pre")):
		x = d.loc[mask, ["play", "season", "gid", "batteam", "half", "adv", "bat", "pa"]].copy()
		x["player"] = d.loc[mask, col].to_numpy()
		x["slot"] = slot
		parts.append(x)
	return pd.concat(parts, ignore_index=True)


def fit_slot_weights(long: pd.DataFrame, quality: pd.Series, mask: pd.Series, target: str) -> dict:
	"""Regress the play's leftover on the quality of the runner in each slot (0 if empty)."""
	x = long[mask.to_numpy()].copy()
	x["q"] = pd.MultiIndex.from_arrays([x.season, x.player]).map(quality).to_numpy()
	x = x.dropna(subset=["q"])
	wide = x.pivot_table(index="play", columns="slot", values="q", aggfunc="sum", fill_value=0.0).reindex(columns=SLOTS, fill_value=0.0)
	y = x.drop_duplicates("play").set_index("play")[target].reindex(wide.index).to_numpy()
	X = wide.to_numpy()
	beta, *_ = np.linalg.lstsq(X, y, rcond=None)
	resid = y - X @ beta
	se = np.sqrt(np.diag(np.linalg.inv(X.T @ X)) * resid.var())
	return {s: {"coef": float(b), "se": float(e), "plays": int((wide[s] != 0).sum())} for s, b, e in zip(SLOTS, beta, se)}


def main() -> None:
	d = load()
	d["play"] = np.arange(len(d))
	is_pa = d.pa == 1
	named = (d[["sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3"]].sum(axis=1) > 0)
	d["bat_exp_state"] = batter_expectation(d)
	# Named running events are the runner's own baserunning. On a non-PA row the whole play is
	# his; on a PA row (strikeout + steal) the leftover is dropped rather than shared.
	d["adv"] = np.where(named, 0.0, d.dre - d.exp_ev)
	d["bat"] = np.where(is_pa, d.exp_ev - d.bat_exp_state, 0.0)
	anyone = d.br1_pre.notna() | d.br2_pre.notna() | d.br3_pre.notna()

	# own steals / caught stealing / pickoffs on non-PA rows, to the named runner (equal split if two)
	st_parts = []
	np_named = named & ~is_pa
	for flags, col in ((["sb2", "cs2", "pko1"], "br1_pre"), (["sb3", "cs3", "pko2"], "br2_pre"), (["sbh", "csh", "pko3"], "br3_pre")):
		m = np_named & (d[flags].sum(axis=1) > 0) & d[col].notna()
		st_parts.append(pd.DataFrame({"season": d.season[m], "batteam": d.batteam[m], "half": d.half[m], "player": d[col][m], "play": d.play[m], "steal": d.dre[m]}))
	st = pd.concat(st_parts)
	st["steal"] /= st.groupby("play").steal.transform("size")
	steal = st.groupby(["season", "batteam", "player", "half"]).steal.sum()

	long = slot_frame(d[anyone & ~named])
	n_on = long.groupby("play").player.transform("size")
	long["eq_adv"] = long.adv / n_on

	# ---- slot weights, training seasons, runner quality from his other training seasons
	tr = long[long.season <= TRAIN_END]
	ps = tr.groupby(["season", "player"]).eq_adv.agg(["sum", "size"])
	tot = ps.groupby("player").transform("sum")
	quality = ((tot["sum"] - ps["sum"]) / (tot["size"] - ps["size"] + 300)).rename("q")
	train_mask = long.season <= TRAIN_END
	w_adv = fit_slot_weights(long, quality, train_mask, "adv")
	w_bat = fit_slot_weights(long, quality, train_mask & (long.pa == 1), "bat")

	# ---- outside check: sprint speed, 2016-2025
	sp = []
	for f in sorted((DATA / "savant").glob("sprint_*.csv")):
		x = pd.read_csv(f)[["player_id", "sprint_speed"]]
		x["season"] = int(f.stem.split("_")[1])
		sp.append(x)
	sp = pd.concat(sp)
	reg = sources.register().dropna(subset=["key_mlbam"]).set_index("key_mlbam").key_retro
	sp["player"] = sp.player_id.map(reg)
	sp["speed"] = pd.to_numeric(sp.sprint_speed, errors="coerce")
	sp = sp.dropna(subset=["player", "speed"])
	sp["speed"] -= sp.groupby("season").speed.transform("mean")  # feet per second faster than that season's average runner
	speed = sp.drop_duplicates(["season", "player"]).set_index(["season", "player"]).speed
	s_adv = fit_slot_weights(long, speed, long.season >= 2016, "adv")
	s_bat = fit_slot_weights(long, speed, (long.season >= 2016) & (long.pa == 1), "bat")

	raw = np.array([max(w_adv[s]["coef"], 0.0) for s in SLOTS])
	opp = np.array([w_adv[s]["plays"] for s in SLOTS], dtype=float)
	weights = dict(zip(SLOTS, raw / (raw * opp).sum() * opp.sum()))
	long["w"] = long.slot.map(weights)
	wsum = long.groupby("play").w.transform("sum")
	share = np.where(wsum > 0, long.w / wsum.replace(0, np.nan), 1.0 / n_on)
	long["p_adv"] = long.adv * share
	long["p_bat"] = long.bat * share
	long["p_adv_eq"] = long.eq_adv
	long["opp"] = 1
	long["opp_open"] = long.slot.isin(["1o", "2o", "3"]).astype(int)
	out = long.groupby(["season", "batteam", "player", "half"])[["p_adv", "p_bat", "p_adv_eq", "opp", "opp_open"]].sum()
	out = out.join(steal, how="outer").fillna(0.0).reset_index().rename(columns={"batteam": "team"})
	out.to_parquet(DATA / "presence.parquet", index=False)

	res = {
		"weights_used (share of a play's leftover, relative; opportunity-weighted mean 1)": {k: round(float(v), 3) for k, v in weights.items()},
		"training 1998-2014: advancement leftover on runner quality by slot (coef 1 = quality shows up one-for-one)": {s: {k: (round(v, 3) if k != "plays" else v) for k, v in w_adv[s].items()} for s in SLOTS},
		"training 1998-2014: batter leftover on runner quality by slot": {s: {k: (round(v, 3) if k != "plays" else v) for k, v in w_bat[s].items()} for s in SLOTS},
		"2016-2025: advancement leftover, runs per play per ft/s of sprint speed, by slot": {s: {k: (round(v, 4) if k != "plays" else v) for k, v in s_adv[s].items()} for s in SLOTS},
		"2016-2025: batter leftover, runs per plate appearance per ft/s of sprint speed, by slot": {s: {k: (round(v, 4) if k != "plays" else v) for k, v in s_bat[s].items()} for s in SLOTS},
		"sd of one play's leftover, runs": {"advancement": round(float(long.drop_duplicates("play").adv.std()), 3), "batter": round(float(long[long.pa == 1].drop_duplicates("play").bat.std()), 3)},
	}
	(RES / "r1_presence_slot_weights.json").write_text(json.dumps(res, indent="\t") + "\n")
	print(json.dumps(res, indent=1))


if __name__ == "__main__":
	main()
