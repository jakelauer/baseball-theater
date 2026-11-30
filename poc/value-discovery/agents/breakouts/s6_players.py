"""Step 6: the player table. Our shift for each studied player and which physical measures moved, with numbers.
Pitch-level measures exist for 2023 (partial unless the season file exists), 2024, 2025. Earlier seasons show only the
Savant leaderboard expected wOBA (from 2016). A measure is listed when it moved by more than 1 SD of the league's
season-to-season change in that measure (SDs from the 2024->2025 population).
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/breakouts/s6_players.py
"""
import glob
import numpy as np, pandas as pd
import s3_phys as P3
from lib import RES, SCR, WAR, BAT_STATS, PIT_STATS, PIT_CHG, bat_stats, pit_stats, mix_change, change_table, names
from players import PLAYERS

Y = pd.read_parquet(SCR / "yoy.parquet")
C = pd.read_parquet(SCR / "cp.parquet")
NM = names()
UNIT = {"chase": "chase% ", "zswing": "zone-swing% ", "zcon": "zone-contact% ", "whiff": "whiff% ", "kpct": "K% ", "bbpct": "BB% ", "la": "launch angle ", "la_sd": "launch-angle spread ", "ss": "sweet-spot% ",
	"hh": "hard-hit% ", "ev90": "EV90 mph ", "brl": "barrel% ", "pull_air": "pulled-air% ", "gb": "GB% ", "xwcon": "xwOBA on contact ", "bat_speed": "bat speed mph ", "swing_len": "swing length ft ", "attack": "attack angle ",
	"tilt": "swing tilt ", "depth": "contact point in ", "ppa": "pitches/PA ", "sprint": "sprint ft/s ", "fbv": "fastball mph ", "zone": "zone% ", "csw": "called+swinging strike% ", "fps": "first-pitch strike% ",
	"ext": "extension ft ", "arm": "arm angle deg ", "rel_x": "release side ft ", "rel_z": "release height ft ", "mix_shift": "pitch-mix shift pts ", "shape_shift": "movement change in "}
SD = {}
for kind in ("bat", "pit"):
	t = pd.read_parquet(SCR / f"chg_{kind}_2425.parquet")
	for c in (BAT_STATS if kind == "bat" else PIT_STATS):
		SD[(kind, c)] = t["d_" + c].std()
	if kind == "pit":
		SD[("pit", "mix_shift")], SD[("pit", "shape_shift")] = t.mix_shift.median(), t.shape_shift.median()

_cache: dict[int, pd.DataFrame] = {}


def season_pitches(y: int) -> pd.DataFrame:
	if y not in _cache:
		_cache.clear()
		_cache[y] = P3.flags(P3.load(y)[0])
	return _cache[y]


def moved(kind: str, a: pd.Series, b: pd.Series, mix: pd.Series | None) -> str:
	out = []
	for c in (BAT_STATS if kind == "bat" else PIT_STATS):
		if c in a and pd.notna(a[c]) and pd.notna(b[c]):
			d = b[c] - a[c]
			if abs(d) > SD[(kind, c)]:
				fmt = "{:+.3f}" if c == "xwcon" else "{:+.1f}"
				out.append((abs(d) / SD[(kind, c)], UNIT[c] + fmt.format(d)))
	out = [s for _, s in sorted(out, reverse=True)[:5]]
	if mix is not None:
		if mix.new_pitch >= 1:
			out.insert(0, f"new {mix.new_type} {mix.new_share:.0f}%")
		elif mix.mix_shift >= 15:
			out.insert(0, f"pitch-mix shift {mix.mix_shift:.0f} pts")
		if pd.notna(mix.shape_shift) and mix.shape_shift >= 2:
			out.append(f"movement changed {mix.shape_shift:.1f} in")
	return "; ".join(out) if out else "nothing beyond 1 SD"


def xstat(kind: str, mlbam: float, y: int) -> float:
	f = WAR / "savant" / f"xstats_{'batter' if kind == 'bat' else 'pitcher'}_{y}.csv"
	if not f.exists() or pd.isna(mlbam):
		return np.nan
	x = pd.read_csv(f, encoding="utf-8-sig")
	x = x[x.player_id.astype(int) == int(mlbam)]
	return float(x.est_woba.iloc[0]) if len(x) else np.nan


rows = []
for name, kind, mode, season, grp in PLAYERS:
	val = "bat" if kind == "bat" else "pit"
	if mode == "yoy":
		q = Y[(Y.name == name) & (Y.kind == val) & (Y.to == season)]
		q = q[q.n1 == q.n1.max()].iloc[0]
		when, r0, r1, n0, n1, keep, z, mlbam = f"{season - 1} to {season}", q.rate0, q.rate1, q.n0, q.n1, q.keep, q.z, q.mlbam
		nxt = f"{q.rate2:+.0f} in {season + 1} ({q.keep:.0%} of the change kept)" if pd.notna(q.rate2) and q.n2 >= (200 if kind == "bat" else 120) else ("no next season in data" if season == 2025 else "too little play the next season")
	else:
		q = C[(C.name == name) & (C.kind == val) & (C.season == season)].iloc[0]
		d = str(int(q.date))
		when, r0, r1, n0, n1, keep, z, mlbam = f"{season}, from {d[:4]}-{d[4:6]}-{d[6:]}", q.rate_pre, q.rate_post, q.n_pre, q.n_post, q.keep, q.z, q.mlbam
		nxt = f"{q.rate_next:+.0f} in {season + 1} ({q.keep:.0%} kept)" if pd.notna(q.rate_next) else "no next season in data"
	phys = ""
	if mode == "yoy" and season in (2024, 2025):
		t = change_table(kind, season - 1, "full", season, "full", 0, 150)
		t = t[t.mlbam == mlbam]
		if len(t):
			t = t.iloc[0]
			a = pd.Series({c: t[c + "0"] for c in (BAT_STATS if kind == "bat" else PIT_STATS)})
			b = pd.Series({c: t[c + "1"] for c in (BAT_STATS if kind == "bat" else PIT_STATS)})
			phys = moved(kind, a, b, t if kind == "pit" else None)
			if season == 2024 and not (P3.SAV / "2023.parquet").exists():
				phys += " [2023 side partial]"
	elif mode == "cp" and season >= 2023:
		d = season_pitches(season)
		cut = pd.Timestamp(str(int(q.date)))
		key = "batter" if kind == "bat" else "pitcher"
		x = d[d[key] == mlbam]
		parts = [P3.agg(x[x.date < cut], key).assign(season=season, period="pre"), P3.agg(x[x.date >= cut], key).assign(season=season, period="post")]
		st = (bat_stats if kind == "bat" else pit_stats)(pd.concat(parts))
		a, b = st[st.period == "pre"].iloc[0], st[st.period == "post"].iloc[0]
		mix = None
		if kind == "pit":
			tt = []
			for per, xx in (("pre", x[x.date < cut]), ("post", x[x.date >= cut])):
				g = xx[xx.pitch_type.notna()].groupby(["pitcher", "pitch_type"])
				tt.append(g.agg(n=("release_speed", "size"), velo=("release_speed", "mean"), px=("pfx_x", "mean"), pz=("pfx_z", "mean")).reset_index().rename(columns={"pitcher": "mlbam"}).assign(season=season, period=per))
			mix = mix_change(season, "pre", season, "post", pd.concat(tt)).iloc[0]
		phys = moved(kind, a.drop("sprint", errors="ignore"), b.drop("sprint", errors="ignore"), mix)
		if season == 2023 and not (P3.SAV / "2023.parquet").exists():
			phys += " [2023 partial]"
	if not phys:
		x0, x1 = (xstat(kind, mlbam, season - 1), xstat(kind, mlbam, season)) if mode == "yoy" else (np.nan, np.nan)
		phys = (f"no pitch-level data in the lab for these seasons; leaderboard expected wOBA {x0:.3f} to {x1:.3f}" if pd.notna(x0) and pd.notna(x1) else "no pitch-level data in the lab for these seasons")
	rows.append({"player": name, "role": "hitter" if kind == "bat" else "pitcher", "group": "gain" if grp == "G" else "decline", "when": when, "n_before": int(n0), "n_after": int(n1), "rate_before": round(float(r0), 1), "rate_after": round(float(r1), 1),
		"shift": round(float(r1 - r0), 1), "z": round(float(z), 1), "persistence": nxt, "physical": phys})
T = pd.DataFrame(rows)
T.to_csv(RES / "players.csv", index=False)
pd.set_option("display.width", 300, "display.max_colwidth", 170, "display.max_rows", 100)
print(T.drop(columns=["role", "n_before", "n_after"]).to_string(index=False))
