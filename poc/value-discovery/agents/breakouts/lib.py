"""Shared pieces for steps 4-5: derived physical stats per player-season-period, credit rates, change tables."""
import glob, pathlib
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR, RES = HERE / "scratch", HERE / "results"
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
BAT_STATS = ["chase", "zswing", "zcon", "whiff", "kpct", "bbpct", "la", "la_sd", "ss", "hh", "ev90", "brl", "pull_air", "gb", "xwcon", "bat_speed", "swing_len", "attack", "tilt", "depth", "ppa", "sprint"]
PIT_STATS = ["fbv", "kpct", "bbpct", "zone", "chase", "whiff", "csw", "fps", "gb", "xwcon", "hh", "ext", "arm", "rel_x", "rel_z"]
PIT_CHG = ["mix_shift", "new_pitch", "new_share", "shape_shift", "abs_rel_x", "abs_rel_z", "abs_arm", "d_fb_share", "d_ST", "d_FS", "d_FC", "d_SI", "d_CH", "d_brk"]


def names() -> pd.DataFrame:
	return pd.read_parquet(SCR / "names.parquet")


def credit(kind: str) -> pd.DataFrame:
	"""Credit per player, season and period (full / early = before 1 June / late). rate = runs per 600 PA or per 180 IP."""
	pg = pd.read_parquet(SCR / "pg.parquet", columns=["season", "player", "date", "pa", "outs", "sp_outs", "off", "pit"])
	pg = pg[pg.season >= 2021]
	val, den, per = ("off", "pa", 600.0) if kind == "bat" else ("pit", "outs", 540.0)
	pg = pg[pg[den] > 0]
	early = pg.date % 10000 < 601
	out = []
	for per_name, x in (("full", pg), ("early", pg[early]), ("late", pg[~early])):
		t = x.groupby(["player", "season"]).agg(n=(den, "sum"), v=(val, "sum"), sp=("sp_outs", "sum")).reset_index()
		t["rate"] = per * t.v / t.n
		t["period"] = per_name
		out.append(t)
	return pd.concat(out, ignore_index=True)


def bat_stats(b: pd.DataFrame | None = None) -> pd.DataFrame:
	b = pd.read_parquet(SCR / "phys_bat.parquet") if b is None else b
	d = pd.DataFrame({"mlbam": b.mlbam, "season": b.season, "period": b.period, "n_pitch": b.n, "pa_sc": b.pa, "bip": b.bip, "n_track": b.n_track})
	d["chase"], d["zswing"], d["zcon"], d["whiff"] = 100 * b.o_sw / b.outz, 100 * b.z_sw / b.inz, 100 * b.z_con / b.z_sw, 100 * b.whiff / b.swing
	d["kpct"], d["bbpct"], d["ppa"] = 100 * b.k / b.pa, 100 * b.bb / b.pa, b.n / b.pa
	for c in ["ss", "hh", "brl", "pull_air", "gb"]:
		d[c] = 100 * b[c] / b.bip
	for c in ["la", "la_sd", "ev90", "xwcon", "bat_speed", "swing_len", "attack", "tilt", "depth"]:
		d[c] = b[c]
	for c in ["bat_speed", "swing_len", "attack", "tilt", "depth"]:
		d.loc[~(d.n_track >= 100), c] = np.nan
	sp = []
	for f in sorted(glob.glob(str(WAR / "savant" / "sprint_*.csv"))):
		y = int(f[-8:-4])
		if y >= 2023:
			x = pd.read_csv(f, encoding="utf-8-sig")
			sp.append(pd.DataFrame({"mlbam": x.player_id, "season": y, "sprint": pd.to_numeric(x.sprint_speed, errors="coerce")}))
	return d.merge(pd.concat(sp), on=["mlbam", "season"], how="left")  # sprint speed is a season figure, repeated on each period


def pit_stats(p: pd.DataFrame | None = None) -> pd.DataFrame:
	p = pd.read_parquet(SCR / "phys_pit.parquet") if p is None else p
	d = pd.DataFrame({"mlbam": p.mlbam, "season": p.season, "period": p.period, "n_pitch": p.n, "pa_sc": p.pa, "bip": p.bip})
	d["kpct"], d["bbpct"] = 100 * p.k / p.pa, 100 * p.bb / p.pa
	d["zone"], d["chase"], d["whiff"], d["csw"], d["fps"] = 100 * p.inz / p.n, 100 * p.o_sw / p.outz, 100 * p.whiff / p.swing, 100 * (p.cs + p.whiff) / p.n, 100 * p.first_k / p["first"]
	d["gb"], d["hh"] = 100 * p.gb / p.bip, 100 * p.hh / p.bip
	for c in ["fbv", "xwcon", "ext", "arm", "rel_x", "rel_z"]:
		d[c] = p[c]
	d["fb_share"] = 100 * p.is_fb / p.n
	return d


def mix_change(s0: int, p0: str, s1: int, p1: str, t: pd.DataFrame | None = None) -> pd.DataFrame:
	"""Pitch-mix and shape change per pitcher between two season-periods."""
	t = pd.read_parquet(SCR / "phys_types.parquet") if t is None else t
	a = t[(t.season == s0) & (t.period == p0)].copy()
	b = t[(t.season == s1) & (t.period == p1)].copy()
	a["sh"] = a.n / a.groupby("mlbam").n.transform("sum")
	b["sh"] = b.n / b.groupby("mlbam").n.transform("sum")
	m = a.merge(b, on=["mlbam", "pitch_type"], how="outer", suffixes=("0", "1"))
	both = m.mlbam.isin(a.mlbam) & m.mlbam.isin(b.mlbam)
	m = m[both].copy()
	m[["sh0", "sh1"]] = m[["sh0", "sh1"]].fillna(0.0)
	m["ad"] = (m.sh1 - m.sh0).abs()
	m["isnew"] = (m.sh1 >= 0.08) & (m.sh0 < 0.02)
	m["newsh"] = np.where(m.isnew, m.sh1, 0.0)
	sh = (m.sh0 >= 0.05) & (m.sh1 >= 0.05)
	m["mv"] = np.where(sh, 12 * np.hypot(m.px1 - m.px0, m.pz1 - m.pz0), np.nan)
	m["w"] = np.where(sh, (m.sh0 + m.sh1) / 2, 0.0)
	m["mvw"] = m.mv.fillna(0.0) * m.w
	g = m.groupby("mlbam")
	out = pd.DataFrame({"mix_shift": 50 * g.ad.sum(), "new_pitch": g.isnew.any().astype(float), "new_share": 100 * g.newsh.sum(), "shape_shift": g.mvw.sum() / g.w.sum().replace(0, np.nan)})
	out["new_type"] = m[m.isnew].sort_values("sh1").groupby("mlbam").pitch_type.last().reindex(out.index)
	for k in ["ST", "FS", "FC", "SI", "CH"]:
		x = m[m.pitch_type == k].set_index("mlbam")
		out["d_" + k] = (100 * (x.sh1 - x.sh0)).reindex(out.index).fillna(0.0)
	x = m[m.pitch_type.isin(["SL", "ST", "CU", "KC", "SV"])].assign(dd=lambda q: q.sh1 - q.sh0).groupby("mlbam").dd.sum()
	out["d_brk"] = (100 * x).reindex(out.index).fillna(0.0)
	return out.reset_index()


def change_table(kind: str, s0: int, p0: str, s1: int, p1: str, min_n: float, min_pitch: int = 400) -> pd.DataFrame:
	"""One row per player with both sides: credit change `d_rate` and the change in each physical stat (`d_<stat>`)."""
	nm = names().dropna(subset=["mlbam"])
	cr = credit(kind).merge(nm[["player", "mlbam", "name"]], on="player")
	st = bat_stats() if kind == "bat" else pit_stats()
	cols = BAT_STATS if kind == "bat" else PIT_STATS + ["fb_share"]

	def side(s: int, p: str, suf: str) -> pd.DataFrame:
		x = cr[(cr.season == s) & (cr.period == p)][["mlbam", "name", "player", "n", "rate", "sp"]].merge(st[(st.season == s) & (st.period == p)], on="mlbam")
		x = x[(x.n >= min_n) & (x.n_pitch >= min_pitch)]
		return x.drop(columns=["season", "period"]).rename(columns={c: c + suf for c in x.columns if c not in ("mlbam", "name", "player")})

	m = side(s0, p0, "0").merge(side(s1, p1, "1"), on=["mlbam", "name", "player"])
	m["d_rate"] = m.rate1 - m.rate0
	for c in cols:
		m["d_" + c] = m[c + "1"] - m[c + "0"]
	if kind == "pit":
		m = m.merge(mix_change(s0, p0, s1, p1), on="mlbam", how="left")
		m["abs_rel_x"], m["abs_rel_z"], m["abs_arm"] = 12 * m.d_rel_x.abs(), 12 * m.d_rel_z.abs(), m.d_arm.abs()
		m["d_fb_share"] = m["d_fb_share"]
	m["pair"] = f"{s0}{p0[0]}->{s1}{p1[0]}"
	return m
