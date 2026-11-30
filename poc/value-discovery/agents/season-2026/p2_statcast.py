"""Stage 2: the Statcast configuration for a feed-built season (2026, or 2025 for the validation).

Same methods as v2.1's Statcast seasons, run on this season with the lab's own code:
  1. join     Savant's batted balls to the feed-built plays by (game_pk, at-bat number): both come
              from MLB's own feeds, so the key is exact (play-validate-bip's 01_join needed a
              date/pitcher/batter key to reach Retrosheet). Same columns as its bip_<season>.parquet.
  2. stages   play-validate-bip's 03_stages.main, unchanged, output redirected here: cross-fitted
              contact quality and out chances per fielder (five game folds, seeded).
  3. fielders war-v2.1's p3_statcast.credit, unchanged: variant-B allocation of fielder play, park
              part removed with the rate from VISITING defences pooled over the Statcast seasons on
              disk (v2.1's 2024-25 plus this season; "season" and "none" modes also written).
  4. per-play war-v2.1's p2_perplay rule (ball cell + the batter's sprint speed, cross-fitted by the
              same folds) for the batter/runner split of the advancement leftover.
  5. framing  zone-model's joint called-strike model (its fit.py, unchanged, run in a redirected
              folder) on this season's taken pitches, then war-v2's s3_statcast.framing booking: the
              catcher's rate on every taken pitch he received, taken from the pitcher who threw it.
              In 2026 the called pitches are the calls that stood after ABS challenges (Savant's
              `description` is the final call), which is where adv-abs says framing should be booked.
Then the v2.1 offence pieces are rebuilt with the per-play rule (p1_plays.offence_pp).

Run after p1_pipeline.py, from the worktree root:
  nice -n 19 python3 -I poc/value-discovery/agents/season-2026/p2_statcast.py 2026
"""
from __future__ import annotations

import gzip
import importlib.util
import io
import json
import os
import pathlib
import runpy
import shutil
import sys
import zipfile

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
LAB = HERE.parents[1]
WT = HERE.parents[3]
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
RAW = HERE / "scratch" / "raw"
sys.path.insert(0, str(HERE))
import p1_pipeline as P  # noqa: E402  (sets up the lab's modules on sys.path)
import p0_feed  # noqa: E402

p1_plays, credit, s1_extras = P.p1_plays, P.credit, P.s1_extras
sys.path.insert(0, str(AG / "war-v21"))
import p3_statcast as p3  # noqa: E402  (war-v2.1, unchanged)
import p2_perplay as p2  # noqa: E402

SAV_COLS = ["game_date", "game_type", "game_pk", "at_bat_number", "pitch_number", "inning", "inning_topbot", "batter", "pitcher", "events", "type", "stand", "p_throws",
	"bb_type", "launch_speed", "launch_angle", "estimated_woba_using_speedangle", "estimated_ba_using_speedangle", "hc_x", "hc_y", "hit_location", "hit_distance_sc",
	"if_fielding_alignment", "of_fielding_alignment", "woba_value", "description", "plate_x", "plate_z", "sz_top", "sz_bot", "balls", "strikes", "fielder_2", "delta_run_exp",
	"pitch_type", "outs_when_up", "on_1b", "on_2b", "on_3b", "home_team", "away_team"] + [f"fielder_{i}" for i in range(3, 10)]


def savant(season: int) -> pd.DataFrame:
	if season == 2025:
		return pd.read_parquet(LAB / "data" / "savant_pitch" / "2025.parquet", columns=SAV_COLS)
	parts = []
	for f in sorted((RAW / "savant2026").glob("*.csv.gz")):
		raw = gzip.decompress(f.read_bytes())
		if len(raw) > 10:
			parts.append(pd.read_csv(io.BytesIO(raw), usecols=SAV_COLS, low_memory=False))
	return pd.concat(parts, ignore_index=True)


def load_mod(path: pathlib.Path, name: str):
	spec = importlib.util.spec_from_file_location(name, path)
	m = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(m)
	return m


def join(run: pathlib.Path, season: int, s: pd.DataFrame, out: pathlib.Path) -> dict:
	"""play-validate-bip 01_join's output columns, keyed by (game_pk, at-bat number)."""
	s = s[(s.game_type == "R") & s.events.notna() & (s.events != "") & (s.events != "truncated_pa")].copy()
	s = s.sort_values(["game_pk", "at_bat_number", "pitch_number"]).drop_duplicates(["game_pk", "at_bat_number"], keep="last")
	e = pd.read_parquet(run / "events" / f"{season}.parquet")
	with zipfile.ZipFile(run / "retrosheet" / f"{season}plays.zip") as z:
		k = pd.read_csv(z.open(z.namelist()[0]), usecols=["gid", "gametype", "game_pk", "abn"], low_memory=False)
	k = k[k.gametype == "regular"].reset_index(drop=True)
	assert len(k) == len(e) and (k.gid.to_numpy() == e.gid.to_numpy()).all()
	e["row"] = np.arange(len(e))
	e["game_pk"], e["at_bat_number"] = k.game_pk.to_numpy(), k.abn.to_numpy()
	lw = e[e.pa == 1].groupby("ev0").dre.mean().rename("lw")
	e = e.join(lw, on="ev0")
	bip = e[(e.pa == 1) & (e.bip == 1)]
	e = e.join(bip.groupby("bbt").lw.mean().rename("lw_bbt"), on="bbt")
	pa = e[e.pa == 1]
	m = pa.merge(s.drop(columns=["inning", "batter", "pitcher"]), on=["game_pk", "at_bat_number"], how="left", indicator=True)
	hit = m._merge == "both"
	b = m[(m.bip == 1) | (m.ev0 == "HR")]
	bh = b._merge == "both"
	info = {"plate appearances": int(len(pa)), "matched to Savant": int(hit.sum()), "batted balls (in play + HR)": int(len(b)), "batted balls matched": int(bh.sum())}
	b = b[bh].copy()
	sv_hit = b.events.isin(["single", "double", "triple", "home_run"])
	rs_hit = b.ev0.isin(["1B", "2B", "3B", "HR"])
	info["hit/no-hit agreement"] = round(float((sv_hit == rs_hit).mean()), 5)
	b["spray"] = np.degrees(np.arctan2(b.hc_x - 125.42, 198.27 - b.hc_y))
	b["date"] = b.date.astype(int)
	keep = ["season", "gid", "date", "row", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "bat_f", "bathand", "pithand", "bip", "ev0", "ev", "bbt", "firstf", "s_pre", "dre", "lw", "lw_bbt",
		"single", "double", "triple", "hr", "roe", "outs_pre", "br1_pre", "br2_pre", "br3_pre"] + [f"e{i}" for i in range(1, 10)] + [f"f{i}" for i in range(2, 10)] + [
		"game_pk", "at_bat_number", "events", "stand", "bb_type", "launch_speed", "launch_angle", "estimated_woba_using_speedangle", "estimated_ba_using_speedangle",
		"hc_x", "hc_y", "spray", "hit_location", "hit_distance_sc", "if_fielding_alignment", "of_fielding_alignment", "woba_value"]
	b = b[keep]
	for c in ("br1_pre", "br2_pre", "br3_pre"):
		b[c] = b[c].notna().astype(int)
	b.to_parquet(out / f"bip_{season}.parquet", index=False)
	return info


def taken(run: pathlib.Path, season: int, s: pd.DataFrame) -> pd.DataFrame:
	"""zone-model's taken-pitch table for this season; plate umpire from the game feed."""
	d = s[(s.game_type == "R") & s.description.isin(["called_strike", "ball", "blocked_ball"])].copy()
	d["y"] = (d.description == "called_strike").astype(np.int8)
	d = d.dropna(subset=["plate_x", "plate_z", "sz_top", "sz_bot", "fielder_2"])
	d["season"] = season
	g = pd.read_parquet(run / f"games_{season}.parquet")[["game_pk", "gid"]]
	ump = {}
	for f in sorted((RAW / f"feeds{season}").glob("*.json.gz")):
		feed = json.loads(gzip.decompress(f.read_bytes()))
		for o in feed["liveData"]["boxscore"].get("officials", []):
			if o.get("officialType") == "Home Plate":
				ump[int(feed["gamePk"])] = "u" + str(o["official"]["id"])
	d = d.merge(g, on="game_pk", how="inner")
	d["umphome"] = d.game_pk.map(ump)
	d = d.dropna(subset=["umphome"])
	for c in ["batter", "pitcher", "fielder_2"]:
		d[c] = d[c].astype(np.int64)
	d["game_date"] = pd.to_datetime(d.game_date)
	d["count"] = (d.balls.astype(int) * 3 + d.strikes.astype(int)).astype(np.int8)
	d["fld_team"] = np.where(d.inning_topbot == "Top", d.home_team, d.away_team)
	d["zn"] = ((d.plate_z - d.sz_bot) / (d.sz_top - d.sz_bot)).astype(np.float32)
	return d.reset_index(drop=True)


def framing(run: pathlib.Path, season: int, s: pd.DataFrame, out2: pathlib.Path) -> dict:
	zdir = run / "zone"
	(zdir / "scratch").mkdir(parents=True, exist_ok=True)
	t = taken(run, season, s)
	t.to_parquet(zdir / "scratch" / "taken.parquet")
	shutil.copy(AG / "zone-model" / "scratch" / "names.parquet", zdir / "scratch" / "names.parquet")
	if not (zdir / "scratch" / f"catcher_{season}.parquet").exists():
		src = (AG / "zone-model" / "fit.py").read_text()
		zm = (AG / "zone-model" / "zm.py").read_text().replace("'poc/value-discovery/agents/zone-model/scratch'", repr(str(zdir / "scratch"))).replace("'poc/value-discovery/agents/zone-model/out'", repr(str(zdir / "out")))
		(zdir / "zm.py").write_text(zm)
		src = src.replace("sys.path.insert(0, 'poc/value-discovery/agents/zone-model')", f"sys.path.insert(0, {str(zdir)!r})")
		(zdir / "fit.py").write_text(src)
		argv = sys.argv
		sys.argv = ["fit.py", str(season)]
		try:
			sys.modules.pop("zm", None)
			runpy.run_path(str(zdir / "fit.py"), run_name="__main__")
		except Exception as e:  # zone-model's later diagnostics (reliability, movers) need enough data;
			# the credit table it writes first is all the booking uses
			print("zone-model fit.py stopped after writing its credit tables:", repr(e)[:120], flush=True)
			if not (zdir / "scratch" / f"catcher_{season}.parquet").exists():
				raise
		finally:
			sys.argv = argv
			sys.modules.pop("zm", None)
	cat = pd.read_parquet(zdir / "scratch" / f"catcher_{season}.parquet")
	rate = (cat.catcher / cat.takes).rename("rate")
	t = t.join(rate, on="fielder_2")
	t["rate"] = t.rate.fillna(0.0)
	games = pd.read_parquet(run / f"games_{season}.parquet").set_index("gid")
	t["team"] = np.where(t.inning_topbot == "Top", t.gid.map(games.hometeam), t.gid.map(games.visteam))
	t["cat"] = "m" + t.fielder_2.astype(str)
	t["pit"] = "m" + t.pitcher.astype(str)
	# book a pitch only where its catcher and pitcher both have a row in that game for that team (s3_statcast's rule)
	fk = pd.read_parquet(out2 / "rows_fld.parquet", columns=["gid", "team", "player", "pos"])
	fk = fk[fk.pos == 2]
	pk = pd.read_parquet(out2 / "rows_pit.parquet", columns=["gid", "team", "player"])
	fset, pset = set(zip(fk.gid, fk.team, fk.player)), set(zip(pk.gid, pk.team, pk.player))
	good = np.array([(g, tm, c) in fset and (g, tm, p) in pset for g, tm, c, p in zip(t.gid, t.team, t.cat, t.pit)])
	info = {"taken pitches": int(len(t)), "booked": int(good.sum())}
	t = t[good].copy()
	t["rate"] -= t.rate.mean()
	c = t.groupby(["gid", "team", "cat"]).rate.agg(fr_cat="sum", fr_takes="size").reset_index().rename(columns={"cat": "player"})
	p = t.groupby(["gid", "team", "pit"]).rate.sum().rename("fr_give").reset_index().rename(columns={"pit": "player"})
	c.to_parquet(out2 / f"fr_cat_{season}.parquet", index=False)
	p.to_parquet(out2 / f"fr_pit_{season}.parquet", index=False)
	cs = c.groupby("player")[["fr_cat", "fr_takes"]].sum()
	info["catcher-season SD of framing runs, 4,000+ takes"] = round(float(cs.fr_cat[cs.fr_takes >= 4000].std()), 2)
	info["team-season SD of framing runs"] = round(float(c.groupby("team").fr_cat.sum().std()), 2)
	return info


def perplay(run: pathlib.Path, season: int, t: dict, dpt: pd.Series, out2: pathlib.Path, out21: pathlib.Path) -> dict:
	"""p2_perplay.main for one season (copied loop body; sprint speed keyed by MLBAM id)."""
	d = p1_plays.plays(season, t, dpt)
	d["row"] = np.arange(len(d))
	st = pd.read_parquet(out2 / f"stages_{season}.parquet", columns=["row", "launch_speed", "launch_angle", "spray", "fold"])
	x = d[d.with_on & (d.bip == 1)][["row", "ev", "outs_pre", "br1_pre", "br2_pre", "br3_pre", "batter", "adv"]].merge(st, on="row", how="inner")
	x = x.dropna(subset=["launch_speed", "launch_angle", "spray"])
	x["bases"] = x.br1_pre.notna().astype(int) + 2 * x.br2_pre.notna().astype(int) + 4 * x.br3_pre.notna().astype(int)
	x["k0"] = x.ev + "|" + x.bases.astype(str) + "|" + (x.outs_pre == 2).astype(str)
	B = p2.BINS
	x["k1"] = x.k0 + "|" + (x.launch_speed // B[0]).astype(int).astype(str) + "|" + (x.launch_angle // B[1]).astype(int).astype(str) + "|" + (x.spray // B[2]).astype(int).astype(str)
	sf = RAW / "boards" / "sprint_2026.csv.gz"
	s = pd.read_csv(io.BytesIO(gzip.decompress(sf.read_bytes())), encoding="utf-8-sig") if season == 2026 else pd.read_csv(WAR / "savant" / f"sprint_{season}.csv", encoding="utf-8-sig")
	sp = pd.Series(pd.to_numeric(s.sprint_speed, errors="coerce").to_numpy(), index="m" + s.player_id.astype(str)).dropna()
	sp = sp[~sp.index.duplicated()]
	x["sprint"] = x.batter.map(sp)
	ball, speed = np.zeros(len(x)), np.zeros(len(x))
	for f in sorted(x.fold.unique()):
		tr, te = x[x.fold != f], x.fold.to_numpy() == f
		m0 = tr.groupby("k0").adv.mean()
		g1 = tr.groupby("k1").adv.agg(["sum", "size"])
		xt = x[te]
		b0 = xt.k0.map(m0).fillna(0.0).to_numpy()
		s1, n1 = xt.k1.map(g1["sum"]).fillna(0.0).to_numpy(), xt.k1.map(g1["size"]).fillna(0.0).to_numpy()
		ball[te] = (s1 + p2.K * b0) / (n1 + p2.K)
		trb0 = tr.k0.map(m0).to_numpy()
		trs, trn = tr.k1.map(g1["sum"]).to_numpy(), tr.k1.map(g1["size"]).to_numpy()
		trball = (trs - tr.adv.to_numpy() + p2.K * trb0) / (trn - 1 + p2.K)
		rem = tr.adv.to_numpy() - trball
		ok = tr.sprint.notna().to_numpy()
		zc = tr.sprint.to_numpy()[ok] - np.nanmean(tr.sprint.to_numpy())
		slope = float((zc * rem[ok]).sum() / (zc * zc).sum())
		zt = xt.sprint.to_numpy() - np.nanmean(tr.sprint.to_numpy())
		speed[te] = np.where(np.isfinite(zt), slope * zt, 0.0)
	x["bat_pp"] = ball + speed
	x[["row", "bat_pp"]].to_parquet(out21 / f"pp_{season}.parquet", index=False)
	a = x.adv.to_numpy()
	info = {"balls in play with runners on": int((d.with_on & (d.bip == 1)).sum()), "with a measured ball": int(len(x)), "batters with sprint speed": round(float(x.sprint.notna().mean()), 4),
		"share of the leftover explained by the measured ball (cross-fitted R2)": round(float(1 - np.var(a - ball) / np.var(a)), 4)}
	# offence pieces with the rule
	o = p1_plays.offence_pp(d, x[["row", "bat_pp"]])
	o["season"] = season
	o[["season", "gid", "team", "player", "pp_bat_m", "adv_bat_u", "pp_run_m", "br_pa_u"]].to_parquet(out21 / "off_pp.parquet", index=False)
	return info


def main() -> None:
	label = sys.argv[1]
	run, season, years = P.setup(label)
	out2, out21 = run / "v2", run / "v21"
	res = {}
	s = savant(season)
	res["join"] = join(run, season, s, out2)
	print(res["join"], flush=True)
	st = load_mod(AG / "play-validate-bip" / "03_stages.py", "pvb_03")
	st.SCR = out2
	if not (out2 / f"stages_{season}.parquet").exists():
		st.main(season)
	# Statcast fielder rule, three park modes; pooled rate over v2.1's seasons on disk plus this one
	p3.SCR = out21
	others = [y for y in (2024, 2025) if y != season]
	D = {y: p3.load(y) for y in others}
	d = pd.read_parquet(out2 / f"stages_{season}.parquet")
	D[season] = d[d.inpark].reset_index(drop=True)
	ys = sorted(D)
	home = np.concatenate([D[y].gid.str[:3].to_numpy() for y in ys])
	rf = np.concatenate([p3.rf_of(D[y]) for y in ys])
	vis = np.concatenate([D[y].pitteam.to_numpy() != D[y].gid.str[:3].to_numpy() for y in ys])
	prate, pgrand, pinfo = p3.shrunk_rate(home, rf, vis)
	res["pooled park rate"] = {"seasons": ys, **pinfo}
	d = D[season]
	h = d.gid.str[:3].to_numpy()
	r = p3.rf_of(d)
	v = d.pitteam.to_numpy() != h
	srate, sgrand, sinfo = p3.shrunk_rate(h, r, v)
	res["season park rate"] = sinfo
	res["none"] = p3.credit(d, np.zeros(len(d)), season, "none")
	res["season"] = p3.credit(d, pd.Series(h).map(srate).fillna(sgrand).to_numpy(), season, "season")
	res["pooled"] = p3.credit(d, pd.Series(h).map(prate).fillna(pgrand).to_numpy(), season, "pooled")
	# v2's own Statcast tables (one-season park): v2.Rows reads these to know the season is a Statcast one
	for kind in ("fld", "pit"):
		shutil.copy(out21 / f"sc_{kind}_season_{season}.parquet", out2 / f"sc_{kind}_{season}.parquet")
	del D, d
	# per-play runner rule and the offence pieces with it
	credit.EV = run / "events"
	t = credit.pooled_tables(years)
	s1_extras.YEARS = years
	dpt = s1_extras.dp_table()
	p1_plays.raw_cols = P.raw_cols_factory(run, season)
	res["framing"] = framing(run, season, s, out2)
	print(res["framing"], flush=True)
	if season == 2026 and not (RAW / "boards" / "sprint_2026.csv.gz").exists():
		print("sprint speed board for 2026 not on disk yet: per-play rule skipped (code test only)")
	else:
		res["per-play rule"] = perplay(run, season, t, dpt, out2, out21)
		print(res["per-play rule"], flush=True)
	(run / "statcast.json").write_text(json.dumps(res, indent="\t", default=str) + "\n")
	print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
	main()
