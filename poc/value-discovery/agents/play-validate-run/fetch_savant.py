"""Fetch a few public Baseball Savant player-season leaderboard CSVs into scratch/ (COMMON rule 2:
3.5 s apart, BaseballTheater User-Agent, robots.txt allows all; a refusal is logged, never worked around).
Run from the worktree root: python3 poc/value-discovery/agents/play-validate-run/fetch_savant.py"""
import pathlib, sys, time, urllib.request

UA = "BaseballTheater (+https://baseball.theater/about)"
OUT = pathlib.Path(__file__).resolve().parent / "scratch" / "savant"
B = "https://baseballsavant.mlb.com/leaderboard"
BOARDS = {
	"poptime": "poptime?year={y}&team=&min2b=1&min3b=0&csv=true",
	"arm": "arm-strength?type=player&year={y}&minThrows=1&pos=&team=&csv=true",
	"blocking": "catcher-blocking?game_type=Regular&n=1&season_end={y}&season_start={y}&split=no&team=&type=Cat&with_team_only=1&csv=true",
	"brv": "baserunning-run-value?game_type=Regular&n=0&season_end={y}&season_start={y}&split=no&team=&type=Run&with_team_only=1&csv=true",
	"cthrow": "catcher-throwing?game_type=Regular&n=1&season_end={y}&season_start={y}&split=no&team=&type=Cat&with_team_only=1&csv=true",
	"prg": "pitcher-running-game?game_type=Regular&n=0&season_end={y}&season_start={y}&split=no&team=&type=Pit&with_team_only=1&csv=true",
	"bsrv": "basestealing-run-value?game_type=Regular&n=0&season_end={y}&season_start={y}&split=no&team=&type=Run&with_team_only=1&csv=true",
}
OUT.mkdir(parents=True, exist_ok=True)
for name, path in BOARDS.items():
	for y in range(2016, 2026):
		dest = OUT / f"{name}_{y}.csv"
		if dest.exists() and dest.stat().st_size > 200:
			continue
		req = urllib.request.Request(f"{B}/{path.format(y=y)}", headers={"User-Agent": UA})
		try:
			body = urllib.request.urlopen(req, timeout=120).read()
			dest.write_bytes(body)
			print("ok", name, y, len(body), flush=True)
		except Exception as e:
			print("REFUSED", name, y, e, flush=True)
		time.sleep(3.6)
