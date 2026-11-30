"""Manager identity for every team-game, 1998-2025.

1998-2016: Sean Lahman's baseballdatabank Managers table (scratch/Managers.csv, downloaded once from
raw.githubusercontent.com/seanlahman/baseballdatabank; games per manager in in-season order).
2017-2025: typed in from memory (the table stops at 2016), mid-season changes placed by the
outgoing manager's won-lost record, which is checked against the team's cumulative record;
a sample is checked against the public MLB Stats API by verify_api.py.

Output: scratch/manager_games.parquet  (season, team, gid, gnum, mgr, mstint, src)
Run from the worktree root: python3 poc/value-discovery/agents/manager/managers.py
"""
import glob
import pathlib

import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
AG = HERE.parent
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")

# full-season managers 2017-2025 [memory]; team codes are Retrosheet's
FULL = {
	"ANA": {2017: "Mike Scioscia", 2018: "Mike Scioscia", 2019: "Brad Ausmus", 2020: "Joe Maddon", 2021: "Joe Maddon", 2023: "Phil Nevin", 2024: "Ron Washington"},
	"ARI": {y: "Torey Lovullo" for y in range(2017, 2026)},
	"ATL": {y: "Brian Snitker" for y in range(2017, 2026)},
	"BAL": {2017: "Buck Showalter", 2018: "Buck Showalter", **{y: "Brandon Hyde" for y in range(2019, 2025)}},
	"BOS": {2017: "John Farrell", 2018: "Alex Cora", 2019: "Alex Cora", 2020: "Ron Roenicke", **{y: "Alex Cora" for y in range(2021, 2026)}},
	"CHA": {2017: "Rick Renteria", 2018: "Rick Renteria", 2019: "Rick Renteria", 2020: "Rick Renteria", 2021: "Tony LaRussa", 2023: "Pedro Grifol", 2025: "Will Venable"},
	"CHN": {2017: "Joe Maddon", 2018: "Joe Maddon", 2019: "Joe Maddon", 2020: "David Ross", 2021: "David Ross", 2022: "David Ross", 2023: "David Ross", 2024: "Craig Counsell", 2025: "Craig Counsell"},
	"CIN": {2017: "Bryan Price", **{y: "David Bell" for y in range(2019, 2024)}, 2025: "Terry Francona"},
	"CLE": {2017: "Terry Francona", 2018: "Terry Francona", 2019: "Terry Francona", 2020: "Terry Francona", 2022: "Terry Francona", 2023: "Terry Francona", 2024: "Stephen Vogt", 2025: "Stephen Vogt"},
	"COL": {y: "Bud Black" for y in range(2017, 2025)},
	"DET": {2017: "Brad Ausmus", 2018: "Ron Gardenhire", 2019: "Ron Gardenhire", **{y: "A. J. Hinch" for y in range(2021, 2026)}},
	"HOU": {2017: "A. J. Hinch", 2018: "A. J. Hinch", 2019: "A. J. Hinch", 2020: "Dusty Baker", 2021: "Dusty Baker", 2022: "Dusty Baker", 2023: "Dusty Baker", 2024: "Joe Espada", 2025: "Joe Espada"},
	"KCA": {2017: "Ned Yost", 2018: "Ned Yost", 2019: "Ned Yost", 2020: "Mike Matheny", 2021: "Mike Matheny", 2022: "Mike Matheny", 2023: "Matt Quatraro", 2024: "Matt Quatraro", 2025: "Matt Quatraro"},
	"LAN": {y: "Dave Roberts" for y in range(2017, 2026)},
	"MIA": {**{y: "Don Mattingly" for y in range(2017, 2023)}, 2023: "Skip Schumaker", 2024: "Skip Schumaker", 2025: "Clayton McCullough"},
	"MIL": {**{y: "Craig Counsell" for y in range(2017, 2024)}, 2024: "Pat Murphy", 2025: "Pat Murphy"},
	"MIN": {2017: "Paul Molitor", 2018: "Paul Molitor", **{y: "Rocco Baldelli" for y in range(2019, 2026)}},
	"NYA": {2017: "Joe Girardi", **{y: "Aaron Boone" for y in range(2018, 2026)}},
	"NYN": {2017: "Terry Collins", 2018: "Mickey Callaway", 2019: "Mickey Callaway", 2020: "Luis Rojas", 2021: "Luis Rojas", 2022: "Buck Showalter", 2023: "Buck Showalter", 2024: "Carlos Mendoza", 2025: "Carlos Mendoza"},
	"OAK": {**{y: "Bob Melvin" for y in range(2017, 2022)}, 2022: "Mark Kotsay", 2023: "Mark Kotsay", 2024: "Mark Kotsay"},
	"ATH": {2025: "Mark Kotsay"},
	"PHI": {2017: "Pete Mackanin", 2018: "Gabe Kapler", 2019: "Gabe Kapler", 2020: "Joe Girardi", 2021: "Joe Girardi", 2023: "Rob Thomson", 2024: "Rob Thomson", 2025: "Rob Thomson"},
	"PIT": {2017: "Clint Hurdle", 2018: "Clint Hurdle", **{y: "Derek Shelton" for y in range(2020, 2025)}},
	"SDN": {2017: "Andy Green", 2018: "Andy Green", 2020: "Jayce Tingler", 2021: "Jayce Tingler", 2022: "Bob Melvin", 2023: "Bob Melvin", 2024: "Mike Shildt", 2025: "Mike Shildt"},
	"SEA": {**{y: "Scott Servais" for y in range(2017, 2024)}, 2025: "Dan Wilson"},
	"SFN": {2017: "Bruce Bochy", 2018: "Bruce Bochy", 2019: "Bruce Bochy", 2020: "Gabe Kapler", 2021: "Gabe Kapler", 2022: "Gabe Kapler", 2024: "Bob Melvin", 2025: "Bob Melvin"},
	"SLN": {2017: "Mike Matheny", 2019: "Mike Shildt", 2020: "Mike Shildt", 2021: "Mike Shildt", **{y: "Oliver Marmol" for y in range(2022, 2026)}},
	"TBA": {y: "Kevin Cash" for y in range(2017, 2026)},
	"TEX": {2017: "Jeff Banister", 2019: "Chris Woodward", 2020: "Chris Woodward", 2021: "Chris Woodward", 2023: "Bruce Bochy", 2024: "Bruce Bochy", 2025: "Bruce Bochy"},
	"TOR": {2017: "John Gibbons", 2018: "John Gibbons", 2019: "Charlie Montoyo", 2020: "Charlie Montoyo", 2021: "Charlie Montoyo", 2023: "John Schneider", 2024: "John Schneider", 2025: "John Schneider"},
	"WAS": {2017: "Dusty Baker", **{y: "Dave Martinez" for y in range(2018, 2025)}},
}
# mid-season changes 2017-2025 [memory]: (season, team): [(manager, wins, losses), ..., (last manager, None, None)]
SPLIT = {
	(2018, "CIN"): [("Bryan Price", 3, 15), ("Jim Riggleman", None, None)],
	(2018, "SLN"): [("Mike Matheny", 47, 46), ("Mike Shildt", None, None)],
	(2018, "TEX"): [("Jeff Banister", 64, 88), ("Don Wakamatsu", None, None)],
	(2019, "PIT"): [("Clint Hurdle", 69, 92), ("Tom Prince", None, None)],
	(2019, "SDN"): [("Andy Green", 69, 85), ("Rod Barajas", None, None)],
	(2020, "DET"): [("Ron Gardenhire", 21, 29), ("Lloyd McClendon", None, None)],
	(2021, "CLE"): [("Terry Francona", 50, 49), ("DeMarlo Hale", None, None)],
	(2022, "ANA"): [("Joe Maddon", 27, 29), ("Phil Nevin", None, None)],
	(2022, "CHA"): [("Tony LaRussa", 63, 65), ("Miguel Cairo", None, None)],
	(2022, "PHI"): [("Joe Girardi", 22, 29), ("Rob Thomson", None, None)],
	(2022, "TEX"): [("Chris Woodward", 51, 63), ("Tony Beasley", None, None)],
	(2022, "TOR"): [("Charlie Montoyo", 46, 42), ("John Schneider", None, None)],
	(2023, "SFN"): [("Gabe Kapler", 78, 81), ("Kai Correa", None, None)],
	(2024, "CHA"): [("Pedro Grifol", 28, 89), ("Grady Sizemore", None, None)],
	(2024, "CIN"): [("David Bell", 76, 81), ("Freddie Benavides", None, None)],
	(2024, "SEA"): [("Scott Servais", 64, 64), ("Dan Wilson", None, None)],
	(2025, "ANA"): [("Ron Washington", 36, 38), ("Ray Montgomery", None, None)],
	(2025, "BAL"): [("Brandon Hyde", 15, 28), ("Tony Mansolino", None, None)],
	(2025, "COL"): [("Bud Black", 7, 33), ("Warren Schaeffer", None, None)],
	(2025, "PIT"): [("Derek Shelton", 12, 26), ("Don Kelly", None, None)],
	(2025, "WAS"): [("Dave Martinez", 37, 53), ("Miguel Cairo", None, None)],
}


def lahman_names() -> dict:
	"""bbref id -> 'First Last' from the Chadwick register on disk."""
	fs = sorted(glob.glob(str(WARDATA / "register" / "people-*.csv")))
	p = pd.concat([pd.read_csv(f, usecols=["key_bbref", "name_first", "name_last"], dtype=str) for f in fs])
	p = p.dropna(subset=["key_bbref"])
	return dict(zip(p.key_bbref, (p.name_first.fillna("") + " " + p.name_last.fillna("")).str.strip()))


def main() -> None:
	tg = pd.read_parquet(AG / "record-ladder" / "scratch" / "team_game.parquet", columns=["season", "team", "gid", "gnum", "win", "date"])
	tg = tg.sort_values(["season", "team", "gnum"]).reset_index(drop=True)
	L = pd.read_csv(SCR / "Managers.csv")
	L = L[L.yearID >= 1998].replace({"teamID": {"LAA": "ANA"}}).sort_values(["yearID", "teamID", "inseason"])
	nm = lahman_names()
	nm["hinchaj01"] = "A. J. Hinch"  # Lahman id differs from the register's
	L["mgr"] = L.playerID.map(nm).replace({"Buddy Black": "Bud Black", "Rich Renteria": "Rick Renteria"})  # one spelling per person
	assert L.mgr.notna().all(), L[L.mgr.isna()]
	out, notes = [], []
	for (y, t), g in tg.groupby(["season", "team"], sort=False):
		n = len(g)
		if y <= 2016:
			rows = L[(L.yearID == y) & (L.teamID == t)]
			names, counts = list(rows.mgr), list(rows.G)
			counts[-1] = n - sum(counts[:-1])  # last manager takes the remainder (ties, makeup games)
			src = "lahman"
		elif (y, t) in SPLIT:
			names, counts = [], []
			cw = g.win.cumsum().to_numpy()
			used = 0
			for name, w, l in SPLIT[(y, t)]:
				names.append(name)
				if w is None:
					counts.append(n - used)
				else:
					k = w + l
					ok = int(cw[used + k - 1] - (cw[used - 1] if used else 0)) == w
					notes.append((y, t, name, w, l, "record matches" if ok else f"RECORD MISMATCH: team was {int(cw[used + k - 1])} wins after {used + k} games"))
					counts.append(k)
					used += k
			src = "memory-split"
		else:
			names, counts, src = [FULL[t][y]], [n], "memory"
		assert sum(counts) == n and min(counts) > 0, (y, t, counts, n)
		lab = [nm_ for nm_, c in zip(names, counts) for _ in range(c)]
		order = [i + 1 for i, c in enumerate(counts) for _ in range(c)]
		out.append(pd.DataFrame({"season": y, "team": t, "gid": g.gid.to_numpy(), "gnum": g.gnum.to_numpy(), "mgr": lab, "inseason": order, "src": src}))
	M = pd.concat(out, ignore_index=True)
	M["mstint"] = M.season.astype(str) + "_" + M.team + "_" + M.inseason.astype(str)
	M.to_parquet(SCR / "manager_games.parquet", index=False)
	for r in notes:
		print(r)
	old = set(M[M.season <= 2016].mgr)
	new = sorted(set(M[M.season > 2016].mgr) - old)
	print("managers first seen 2017+ (check for spelling clashes with earlier names):", new)
	print("stints:", M.mstint.nunique(), "managers:", M.mgr.nunique(), "team-seasons:", M.groupby(["season", "team"]).ngroups)


if __name__ == "__main__":
	main()
