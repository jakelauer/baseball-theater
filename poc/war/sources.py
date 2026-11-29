"""Load the published WAR numbers we compare against, in one shape.

  * rWAR: Baseball-Reference's own data files (war_daily_bat.txt, war_daily_pitch.txt).
  * fWAR: fangraphs.com is not reachable from this client (Cloudflare challenge; we do not
    work around it), so FanGraphs WAR comes from Neil Paine's public JEFFBAGWELL file
    (through 2023). Pitchers: his `fg_pwar162` column is FanGraphs pitching WAR per 162
    team games. Position players: his `bwar162` is the plain average of the two sites, so
    FanGraphs' number is recovered as 2 x average - Baseball-Reference's. Because
    Baseball-Reference revises history daily and his file is a 2023 snapshot, this
    recovery carries a small error; `fwar_recovery_check()` measures it on pitchers,
    where the snapshot has both sites' numbers.

All tables use Retrosheet team codes and one row per player-season-team stint with
columns: pid (Baseball-Reference id), season, team, pa, ipouts, war_pos, war_pit.
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

DATA = pathlib.Path(__file__).resolve().parent / "data"
BB2RETRO = {
	"LAA": "ANA", "CHW": "CHA", "CHC": "CHN", "KCR": "KCA", "LAD": "LAN", "NYY": "NYA", "NYM": "NYN", "SDP": "SDN", "SFG": "SFN",
	"STL": "SLN", "TBD": "TBA", "TBR": "TBA", "FLA": "FLO", "WSN": "WAS",
}
FIRST = 1998


def _retro_team(s: pd.Series) -> pd.Series:
	return s.map(BB2RETRO).fillna(s)


def rwar() -> pd.DataFrame:
	bat = pd.read_csv(DATA / "bbref" / "war_daily_bat.txt", na_values="NULL", encoding="latin-1", low_memory=False)
	pit = pd.read_csv(DATA / "bbref" / "war_daily_pitch.txt", na_values="NULL", encoding="latin-1", low_memory=False)
	bat = bat[(bat.year_ID >= FIRST) & bat.lg_ID.isin(["AL", "NL"])]
	pit = pit[(pit.year_ID >= FIRST) & pit.lg_ID.isin(["AL", "NL"])]
	b = bat.groupby(["player_ID", "year_ID", "team_ID"]).agg(
		pa=("PA", "sum"), war_pos=("WAR", "sum"), runs_field=("runs_field", "sum"), runs_bat=("runs_bat", "sum"), runs_br=("runs_br", "sum"),
		runs_dp=("runs_dp", "sum"), runs_position=("runs_position", "sum"), inn=("Inn", "sum"), mlb_id=("mlb_ID", "first"),
	)
	p = pit.groupby(["player_ID", "year_ID", "team_ID"]).agg(
		ipouts=("IPouts", "sum"), war_pit=("WAR", "sum"), ra=("RA", "sum"), xra=("xRA", "sum"), raa_pit=("runs_above_avg", "sum"),
		def_runs=("xRA_def_pitcher", "sum"), gs=("GS", "sum"), g_pit=("G", "sum"),
	)
	df = b.join(p, how="outer").fillna({"pa": 0, "war_pos": 0, "ipouts": 0, "war_pit": 0}).reset_index()
	df = df.rename(columns={"player_ID": "pid", "year_ID": "season", "team_ID": "team"})
	df["team"] = _retro_team(df.team)
	return df


def fwar() -> pd.DataFrame:
	jb = pd.read_csv(DATA / "jeffbagwell" / "jeffbagwell_war_historical_2023.csv", encoding="latin-1", low_memory=False)
	jb = jb[jb.year_ID >= FIRST].copy()
	scale = jb.sched / 162.0
	jb["avg_pos"] = jb.bwar162.fillna(0) * scale
	jb["war_pit"] = jb.fg_pwar162.fillna(0) * scale
	jb["br_pit_snapshot"] = jb.br_pwar162.fillna(0) * scale
	jb["ra9_pit"] = jb.ra9_pwar162.fillna(0) * scale
	jb["ipouts"] = (jb.innings.fillna(0) * 3).round()
	jb["team"] = _retro_team(jb.team_ID)
	jb = jb.rename(columns={"key_bbref": "pid", "year_ID": "season"})
	g = jb.groupby(["pid", "season", "team"]).agg(pa=("pa", "sum"), avg_pos=("avg_pos", "sum"), war_pit=("war_pit", "sum"), br_pit_snapshot=("br_pit_snapshot", "sum"), ra9_pit=("ra9_pit", "sum"), ipouts=("ipouts", "sum")).reset_index()
	r = rwar()[["pid", "season", "team", "war_pos", "war_pit"]].rename(columns={"war_pos": "r_pos", "war_pit": "r_pit"})
	g = g.merge(r, on=["pid", "season", "team"], how="left")
	g["matched"] = g.r_pos.notna()
	g["war_pos"] = 2 * g.avg_pos - g.r_pos.fillna(g.avg_pos)
	return g


def fwar_recovery_check() -> dict[str, float]:
	"""How far today's Baseball-Reference pitching WAR has drifted from the 2023 snapshot,
	as a stand-in for the error in recovered FanGraphs position-player WAR (which is twice
	the drift in Baseball-Reference's position-player WAR)."""
	g = fwar()
	g = g[g.matched & (g.ipouts >= 150)]
	d = g.r_pit - g.br_pit_snapshot
	return {"n": int(len(g)), "rms_drift_pitching_war": float(np.sqrt((d ** 2).mean())), "corr": float(np.corrcoef(g.r_pit, g.br_pit_snapshot)[0, 1]), "share_unmatched_rows": float(1 - fwar().matched.mean())}


def register() -> pd.DataFrame:
	"""Chadwick register: Retrosheet id <-> Baseball-Reference id <-> MLBAM id."""
	parts = [pd.read_csv(f, usecols=["key_retro", "key_bbref", "key_mlbam"], low_memory=False) for f in sorted((DATA / "register").glob("people-*.csv"))]
	reg = pd.concat(parts)
	return reg[reg.key_retro.notna() & reg.key_bbref.notna()].drop_duplicates("key_retro")


if __name__ == "__main__":
	print(fwar_recovery_check())
	f = fwar()
	print(f.groupby("season")[["war_pos", "war_pit", "avg_pos"]].sum().round(0).tail(6))
	print(f[f.pid.isin(["troutmi01", "judgeaa01", "bondsba01", "pujolal01", "bettsmo01"]) & f.season.isin([2001, 2002, 2009, 2012, 2018, 2022])][["pid", "season", "team", "war_pos", "r_pos"]])
