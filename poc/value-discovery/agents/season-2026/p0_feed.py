"""Stage 0: MLB Stats API game feeds (+ Savant fielders) -> plays in Retrosheet's plays.csv shape.

v2.1 reads Retrosheet's parsed play-by-play. Retrosheet stops at 2025, so for 2026 this script
rebuilds the same rows from the public MLB Stats API game feed (play-by-play with every runner's
movement and the fielders credited on it) and the Savant pitch export (fielders on the field for
each pitch). It writes exactly the columns the prior study's `events.py` and v2.1's `p1_plays.py`
read, so the rest of the chain runs unchanged. 2025 is built the same way, to validate this
script against Retrosheet's own 2025 rows.

One row per Retrosheet "event":
  * one per plate appearance (the play's last pitch), pa = 1;
  * one per running event inside a plate appearance (steal, caught stealing, pickoff, wild
    pitch, passed ball, balk, defensive indifference, other advance), pa = 0, taken from the feed's
    runner movements whose `playIndex` is before the plate appearance's last pitch (Retrosheet's
    "SB2", "WP.1-2", "POCS2(136)" ...). A running event on the last pitch is folded into the
    plate appearance, as Retrosheet does ("K+SB2", "W+WP", "K+WP.B-1").
  * a play the feed ends without a plate appearance (inning-ending caught stealing, walk-off wild
    pitch) gives running rows only.

Mapping (Retrosheet flag <- feed): event classes from `result.eventType` (fielders_choice and
fielders_choice_out -> fc, force_out and the double plays -> othout, field_error -> roe ...);
running flags from each runner movement's `details.eventType`; errors e1..e9 from credits whose
name contains "error"; firstf from the in-play pitch's `hitData.location`; hittype from
`hitData.trajectory`; fseq from the credits of the outs in `outNumber` order; pivot = second
fielder of a double play's sequence; f2..f9 from Savant's fielder_2..9 on the plate appearance's
last pitch, else from the feed's lineup and substitution events; bat_f, lp from the same.
Base-out states are rebuilt from the movements and checked against the feed's own post-play
runners and outs (`matchup.postOn*`, `count.outs`): mismatches are counted and reported.

Player ids are "m<MLBAM id>"; team codes and game ids are Retrosheet's (learned from 2025, where
both sources exist). Writes scratch/run_<label>/retrosheet/<season>plays.zip, games_<season>.parquet,
check_<season>.json. Run from the worktree root:
  nice -n 19 python3 -I poc/value-discovery/agents/season-2026/p0_feed.py 2026
  nice -n 19 python3 -I poc/value-discovery/agents/season-2026/p0_feed.py 2025
"""
from __future__ import annotations

import gzip
import io
import json
import pathlib
import sys
import zipfile
from collections import Counter

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
RAW = SCR / "raw"
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
LAB = HERE.parents[1]

PA_EV = {
	"single": "single", "double": "double", "triple": "triple", "home_run": "hr", "walk": "walk", "intent_walk": "iw", "hit_by_pitch": "hbp",
	"strikeout": "k", "strikeout_double_play": "k", "strikeout_triple_play": "k", "catcher_interf": "xi", "field_error": "roe",
	"fielders_choice": "fc", "fielders_choice_out": "fc", "sac_bunt": "sh", "sac_bunt_double_play": "sh", "sac_fly": "sf", "sac_fly_double_play": "sf",
	"field_out": "othout", "force_out": "othout", "grounded_into_double_play": "othout", "grounded_into_triple_play": "othout", "double_play": "othout",
	"triple_play": "othout", "batter_interference": "othout", "fan_interference": "fan",
}
RUN_FLAG = {
	"stolen_base_2b": "sb2", "stolen_base_3b": "sb3", "stolen_base_home": "sbh",
	"caught_stealing_2b": "cs2", "caught_stealing_3b": "cs3", "caught_stealing_home": "csh",
	"pickoff_caught_stealing_2b": "cs2", "pickoff_caught_stealing_3b": "cs3", "pickoff_caught_stealing_home": "csh",
	"pickoff_1b": "pko1", "pickoff_2b": "pko2", "pickoff_3b": "pko3", "pickoff_error_1b": "pko1", "pickoff_error_2b": "pko2", "pickoff_error_3b": "pko3",
	"wild_pitch": "wp", "passed_ball": "pb", "balk": "bk", "forced_balk": "bk", "defensive_indiff": "di", "other_advance": "oa", "other_out": "oa", "runner_double_play": "oa",
}
TRAJ = {"ground_ball": "G", "line_drive": "L", "fly_ball": "F", "popup": "P", "bunt_grounder": "BG", "bunt_popup": "BP", "bunt_line_drive": "BL"}
FLAGS = ["pa", "single", "double", "triple", "hr", "sh", "sf", "hbp", "walk", "k", "xi", "roe", "fc", "othout", "bip", "bunt", "iw", "gdp", "wp", "pb", "bk", "oa", "di",
	"sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3"] + [f"e{i}" for i in range(1, 10)]
BASE = {"1B": 1, "2B": 2, "3B": 3}


def team_codes() -> dict[int, str]:
	"""MLB team id -> Retrosheet code, learned from 2025 (date + home team in both sources)."""
	d = json.loads(gzip.decompress((RAW / "schedule_2025.json.gz").read_bytes()))
	rows = [(g["officialDate"].replace("-", ""), g["teams"]["home"]["team"]["id"]) for day in d["dates"] for g in day["games"] if g["gameType"] == "R"]
	s = pd.DataFrame(rows, columns=["date", "tid"]).drop_duplicates()
	with zipfile.ZipFile(WAR / "retrosheet" / "gameinfo.zip") as z:
		gi = pd.read_csv(z.open("gameinfo.csv"), usecols=["date", "hometeam", "season", "gametype"], low_memory=False, encoding="latin-1")
	gi = gi[(gi.season == 2025) & (gi.gametype == "regular")].assign(date=lambda x: x.date.astype(str)).drop_duplicates(["date", "hometeam"])
	m = s.merge(gi, on="date")
	# a team id is the Retrosheet home team it shares the most home dates with
	cnt = m.groupby(["tid", "hometeam"]).size().reset_index(name="n")
	tot = s.groupby("tid").size()
	best = cnt.sort_values("n").groupby("tid").tail(1).set_index("tid")
	assert (best.n / tot.reindex(best.index) > 0.9).all() and best.hometeam.is_unique and len(best) == 30
	return best.hometeam.to_dict()


def site_codes() -> dict[str, str]:
	"""MLB venue id -> Retrosheet park code, learned from 2025 (date + home team in both sources), so the
	park factor's three-season pooling sees the same park across the 2025/2026 seam. A venue not used
	in 2025 keeps its venue id (a different park, so it is not pooled with 2025)."""
	d = json.loads(gzip.decompress((RAW / "schedule_2025.json.gz").read_bytes()))
	codes = team_codes()
	rows = [(g["officialDate"].replace("-", ""), codes[g["teams"]["home"]["team"]["id"]], str(g["venue"]["id"])) for day in d["dates"] for g in day["games"] if g["gameType"] == "R"]
	s = pd.DataFrame(rows, columns=["date", "hometeam", "vid"]).drop_duplicates()
	with zipfile.ZipFile(WAR / "retrosheet" / "gameinfo.zip") as z:
		gi = pd.read_csv(z.open("gameinfo.csv"), usecols=["date", "hometeam", "site", "season", "gametype"], low_memory=False, encoding="latin-1")
	gi = gi[(gi.season == 2025) & (gi.gametype == "regular")].assign(date=lambda x: x.date.astype(str)).drop_duplicates(["date", "hometeam"])
	m = s.merge(gi, on=["date", "hometeam"])
	cnt = m.groupby(["vid", "site"]).size().reset_index(name="n").sort_values("n")
	return cnt.groupby("vid").tail(1).set_index("vid").site.to_dict()


def savant_fielders(season: int) -> dict[tuple[int, int], tuple]:
	"""(game_pk, at_bat_number) -> (pitcher, f2..f9) on the plate appearance's last pitch."""
	if season == 2025:
		s = pd.read_parquet(LAB / "data" / "savant_pitch" / "2025.parquet", columns=["game_pk", "at_bat_number", "pitch_number", "game_type", "pitcher"] + [f"fielder_{i}" for i in range(2, 10)])
	else:
		parts = []
		for f in sorted((RAW / "savant2026").glob("*.csv.gz")):
			raw = gzip.decompress(f.read_bytes())
			if len(raw) > 10:
				parts.append(pd.read_csv(io.BytesIO(raw), usecols=["game_pk", "at_bat_number", "pitch_number", "game_type", "pitcher"] + [f"fielder_{i}" for i in range(2, 10)], low_memory=False))
		s = pd.concat(parts, ignore_index=True)
	s = s[s.game_type == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"]).drop_duplicates(["game_pk", "at_bat_number"], keep="last")
	cols = ["pitcher"] + [f"fielder_{i}" for i in range(2, 10)]
	s = s.dropna(subset=cols)
	return {(int(a), int(b)): tuple(int(x) for x in r) for a, b, r in zip(s.game_pk, s.at_bat_number, s[cols].to_numpy())}


def pid(x) -> str | None:
	return None if x is None else f"m{int(x)}"


class Game:
	"""One game's conversion. Keeps the lineup/position state and the base-out state."""

	def __init__(self, feed: dict, codes: dict[int, str], sav: dict, chk: Counter, sites: dict[str, str]) -> None:
		self.f, self.sav, self.chk = feed, sav, chk
		gd, ld = feed["gameData"], feed["liveData"]
		self.pk = int(feed["gamePk"])
		self.tid = {"home": gd["teams"]["home"]["id"], "away": gd["teams"]["away"]["id"]}
		self.code = {k: codes[v] for k, v in self.tid.items()}
		self.date = gd["datetime"]["officialDate"].replace("-", "")
		dh = gd["game"].get("doubleHeader", "N")
		self.number = 0 if dh == "N" else int(gd["game"].get("gameNumber", 1))
		self.gid = f"{self.code['home']}{self.date}{self.number}"
		self.site = sites.get(str(gd["venue"]["id"]), str(gd["venue"]["id"]))
		self.sched = int(ld["linescore"].get("scheduledInnings", 9) or 9)
		# lineups: starters (battingOrder ends in 00) at their first position; starting pitcher
		self.pos = {"home": {}, "away": {}}  # side -> player -> position code (1..12)
		self.hold = {"home": {}, "away": {}}  # side -> position -> player
		self.slot = {"home": {}, "away": {}}
		self.side_of = {}
		# listed bat side: Retrosheet codes a switch hitter "B" on every plate appearance, while the feed's
		# matchup.batSide is the side he batted from; W3-full's platoon cell needs Retrosheet's coding
		self.listed = {int(v["id"]): (v.get("batSide") or {}).get("code") for v in gd.get("players", {}).values()}
		for side in ("home", "away"):
			bt = ld["boxscore"]["teams"][side]
			for k, p in bt["players"].items():
				self.side_of[p["person"]["id"]] = side
				bo = p.get("battingOrder")
				pidn = p["person"]["id"]
				if bo:
					self.slot[side][pidn] = int(bo) // 100
				ap = p.get("allPositions") or []
				if bo and bo.endswith("00") and ap:
					self._set(side, pidn, int(ap[0]["code"]) if ap[0]["code"].isdigit() else 10)
			if bt.get("pitchers"):
				self._set(side, bt["pitchers"][0], 1)
		self.rows: list[dict] = []

	def _set(self, side: str, player: int, code: int) -> None:
		old = self.pos[side].get(player)
		if old is not None and self.hold[side].get(old) == player:
			del self.hold[side][old]
		self.pos[side][player] = code
		if 1 <= code <= 10:
			self.hold[side][code] = player

	def run(self) -> list[dict]:
		plays = self.f["liveData"]["plays"]["allPlays"]
		self.score = {"home": 0, "away": 0}
		half = None
		for p in plays:
			ab = p["about"]
			key = (ab["inning"], ab["isTopInning"])
			if key != half:
				half = key
				self.inning, self.top = key
				self.outs, self.bases = 0, {1: None, 2: None, 3: None}
				self.bat, self.fld = ("away", "home") if self.top else ("home", "away")
				if self.inning > self.sched:
					self._placed_runner(p)
			self._play(p)
		return self.rows

	def _placed_runner(self, p: dict) -> None:
		"""Extra-inning runner on second (2020 on): the feed names him on his first movement; if he never
		moves, the previous batter in the order is the one placed (the rule's definition)."""
		for r in p["runners"]:
			m = r["movement"]
			if m["start"] == "2B" or m["originBase"] == "2B":
				self.bases[2] = r["details"]["runner"]["id"]
				self.chk["placed runner from movement"] += 1
				return
		# never moved: he is on second after the play, and he is not in the play's movements
		movers = {r["details"]["runner"]["id"] for r in p["runners"]}
		post2 = (p["matchup"].get("postOnSecond") or {}).get("id")
		if post2 is not None and post2 not in movers:
			self.bases[2] = post2
			self.chk["placed runner from the play's post-state"] += 1
			return
		b = p["matchup"]["batter"]["id"]
		sl = self.slot[self.bat]
		s0 = sl.get(b)
		if s0 is not None:
			prev = (s0 - 2) % 9 + 1
			# the most recent player in that slot to have batted
			cand = [r["bat"] for r in self.rows if r["batteam"] == self.code[self.bat] and r["lp"] == prev]
			if cand:
				self.bases[2] = int(cand[-1][1:])
				self.chk["placed runner from batting order"] += 1
				return
		self.chk["placed runner unknown"] += 1

	def _fielders(self, abn: int) -> tuple:
		s = self.sav.get((self.pk, abn))
		if s is not None:
			self.chk["fielders from Savant"] += 1
			tr = tuple(self.hold[self.fld].get(k) for k in range(2, 10))
			self.chk["tracked fielders agree with Savant (positions)"] += sum(a == b for a, b in zip(tr, s[1:]))
			self.chk["fielder positions compared"] += 8
			return s
		self.chk["fielders from feed lineup tracking"] += 1
		return (self.hold[self.fld].get(1),) + tuple(self.hold[self.fld].get(k) for k in range(2, 10))

	def _row(self, p: dict, ents: list[dict], is_pa: bool, pitcher: int | None, last_pitch: dict | None, label: str) -> None:
		m = p["matchup"]
		abn = p["about"]["atBatIndex"] + 1
		batter = m["batter"]["id"]
		fl = self._fielders(abn)
		if not is_pa and pitcher is not None:
			fl = (pitcher,) + tuple(fl[1:])
		r = {k: 0 for k in FLAGS}
		r.update(gid=self.gid, inning=self.inning, top_bot=0 if self.top else 1, site=self.site, batteam=self.code[self.bat], pitteam=self.code[self.fld],
			score_v=self.score["away"], score_h=self.score["home"], batter=pid(batter), pitcher=pid(m["pitcher"]["id"] if is_pa else fl[0]),
			lp=self.slot[self.bat].get(batter, 0), bat_f=self.pos[self.bat].get(batter, 11), bathand="B" if self.listed.get(batter) == "S" else m["batSide"]["code"], pithand=m["pitchHand"]["code"],
			outs_pre=self.outs, br1_pre=pid(self.bases[1]), br2_pre=pid(self.bases[2]), br3_pre=pid(self.bases[3]), date=int(self.date), gametype="regular",
			game_pk=self.pk, abn=abn, event=label, firstf=0, hittype=np.nan, fseq=np.nan, pivot=0)
		r["bat"] = r["batter"]
		for k in range(2, 10):
			r[f"f{k}"] = pid(fl[k - 1])
		if is_pa:
			r["pa"] = 1
			et = p["result"]["eventType"]
			f = PA_EV[et]
			if f == "fan":  # fan interference: scored by where the batter ended up
				bat_end = [e["movement"]["end"] for e in ents if e["details"]["runner"]["id"] == batter]
				f = {"1B": "single", "2B": "double", "3B": "triple", "score": "hr"}.get(bat_end[-1] if bat_end else "1B", "single")
				self.chk["fan interference"] += 1
			r[f] = 1
			if f == "iw":
				r["walk"] = 1
			hd = (last_pitch or {}).get("hitData") or {}
			in_play = bool(((last_pitch or {}).get("details") or {}).get("isInPlay"))
			traj = hd.get("trajectory")
			if in_play and et != "home_run":
				r["bip"] = 1
			if traj:
				r["hittype"] = TRAJ.get(traj, np.nan)
				r["bunt"] = int(traj.startswith("bunt"))
			if et == "grounded_into_double_play":
				r["gdp"] = 1
			loc = hd.get("location")
			if in_play and et != "home_run" and loc and str(loc).isdigit():
				r["firstf"] = int(loc)
		for e in ents:
			fg = RUN_FLAG.get(e["details"]["eventType"])
			if fg:
				r[fg] = 1
			if e["details"]["eventType"].startswith("pickoff_caught_stealing"):
				r["event"] = "POCS" + r["event"]
		# errors: each position charged on this event, once
		err = {int(c["position"]["code"]) for e in ents for c in e.get("credits", []) if "error" in c["credit"] and c["position"]["code"].isdigit()}
		if is_pa and p["result"]["eventType"] == "catcher_interf":
			err.add(2)
		for q in err:
			if 1 <= q <= 9:
				r[f"e{q}"] = 1
		if r["roe"] and r["firstf"] == 0 and err:
			r["firstf"] = min(err)
		# fielding sequence of the outs, in out order
		outs = sorted([e for e in ents if e["movement"]["isOut"]], key=lambda e: e["movement"]["outNumber"] or 0)
		seq = []
		for e in outs:
			for c in e.get("credits", []):
				q = c["position"]["code"]
				if q.isdigit() and c["credit"] in ("f_assist", "f_putout", "f_assist_of") and (not seq or seq[-1] != q):
					seq.append(q)
		if seq:
			r["fseq"] = float("".join(seq)) if len(seq) <= 15 else np.nan
		# state after: apply each runner's movements (first start, last end)
		first, last = {}, {}
		for e in ents:
			rid = e["details"]["runner"]["id"]
			first.setdefault(rid, e)
			last[rid] = e
		new = dict(self.bases)
		for rid, e in first.items():
			st = e["movement"]["start"]
			if st in BASE:
				if new[BASE[st]] != rid:
					if new[BASE[st]] is None:
						self.chk["runner appears on a base the state had empty"] += 1
					else:
						self.chk["runner on base replaced (pinch runner)"] += 1
				new[BASE[st]] = None
			# a runner listed elsewhere in the state is moving from there
			for b in (1, 2, 3):
				if new[b] == rid:
					new[b] = None
		n_out = runs = 0
		for rid, e in last.items():
			mv = e["movement"]
			if any(x["movement"]["isOut"] for x in ents if x["details"]["runner"]["id"] == rid):
				n_out += 1
				continue
			if mv["end"] == "score":
				runs += 1
			elif mv["end"] in BASE:
				if new[BASE[mv["end"]]] is not None and self.outs + n_out < 3:
					self.chk["two runners on one base after a play"] += 1
				new[BASE[mv["end"]]] = rid
		r["runs"] = runs
		self.outs += n_out
		r["outs_post"] = self.outs
		if self.outs >= 3:
			new = {1: None, 2: None, 3: None}
		self.bases = new
		r["br1_post"], r["br2_post"], r["br3_post"] = pid(new[1]), pid(new[2]), pid(new[3])
		self.score[self.bat] += runs
		if r["pa"] and r["outs_post"] - r["outs_pre"] >= 2 and isinstance(r["fseq"], float) and np.isfinite(r["fseq"]):
			s = str(int(r["fseq"]))
			r["pivot"] = int(s[1]) if len(s) >= 3 else int(s[0])
		self.rows.append(r)

	def _play(self, p: dict) -> None:
		ev = p["playEvents"]
		by_idx: dict[int, list] = {}
		for e in p["runners"]:
			by_idx.setdefault(e["details"]["playIndex"], []).append(e)
		et = p["result"].get("eventType")
		is_pa_play = et in PA_EV
		b = p["matchup"]["batter"]["id"]
		term = None
		if is_pa_play:
			bi = [e["details"]["playIndex"] for e in p["runners"] if e["details"]["runner"]["id"] == b and e["movement"]["start"] is None]
			term = max(bi) if bi else (ev[-1]["index"] if ev else max(by_idx, default=0))
		pitcher = None
		evi = {e.get("index", i): e for i, e in enumerate(ev)}
		order = sorted(set(list(evi) + list(by_idx)))
		last_pitch = None
		for i in order:
			e = evi.get(i)
			if e is not None:
				if e.get("type") == "action" and e.get("isSubstitution") and e.get("player") and e.get("position"):
					side = self.side_of.get(e["player"]["id"], self.bat if e["details"]["eventType"] == "offensive_substitution" else self.fld)
					c = e["position"]["code"]
					code = int(c) if c.isdigit() else {"DH": 10, "PH": 11, "PR": 12}.get(e["position"].get("abbreviation"), 11)
					self._set(side, e["player"]["id"], code)
					# a pinch runner takes his man's base at once (Retrosheet names him on the next event)
					rp = (e.get("replacedPlayer") or {}).get("id")
					if code == 12 and side == self.bat and rp is not None:
						for bb in (1, 2, 3):
							if self.bases[bb] == rp:
								self.bases[bb] = e["player"]["id"]
								self.chk["pinch runner placed on his man's base"] += 1
					if e.get("battingOrder"):
						self.slot[side][e["player"]["id"]] = int(e["battingOrder"]) // 100
					if code == 1 and side == self.fld:
						pitcher = e["player"]["id"]
				if e.get("isPitch"):
					last_pitch = e
			if i in by_idx and (term is None or i != term):
				if term is not None and i > term:
					self.chk["running event after the plate appearance's last pitch"] += 1
				ents = by_idx[i]
				label = ents[0]["details"]["eventType"].upper()
				self._row(p, ents, False, pitcher or self.hold[self.fld].get(1), None, label)
		if is_pa_play:
			ents = by_idx.get(term, [])
			lp = evi.get(term) if evi.get(term, {}).get("isPitch") else last_pitch
			self._row(p, ents, True, None, lp, et.upper())
		# check against the feed's own post-play state (when the half inning goes on)
		m = p["matchup"]
		if self.outs < 3 and p["count"]["outs"] < 3:
			want = {1: (m.get("postOnFirst") or {}).get("id"), 2: (m.get("postOnSecond") or {}).get("id"), 3: (m.get("postOnThird") or {}).get("id")}
			self.chk["plays checked"] += 1
			if want != self.bases:
				self.chk["post-play runners differ from feed"] += 1
				self.bases = want  # the feed's own state wins for the next play
			if p["count"]["outs"] != self.outs:
				self.chk["post-play outs differ from feed"] += 1
				self.outs = p["count"]["outs"]


def hybrid(D: pd.DataFrame, G: pd.DataFrame, chk: Counter) -> tuple[pd.DataFrame, pd.DataFrame]:
	"""Validation season "2025h": Retrosheet's own 2025 plays, with every game whose feed is on disk (a
	seeded random sample: fetch.py takes 2025 in random order) replaced by its feed-built rows. Player
	ids are turned back into Retrosheet ids through the Chadwick register, so a player is one person
	in both kinds of game. Everything else in the season (its RE24 table, its weights, its league
	baselines) is then built by the same code from a season that is mostly Retrosheet's, so any gap
	between the two runs on the sampled games comes from this script's conversion."""
	import glob
	reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(WAR / "register" / "people-*.csv")))]).dropna()
	reg = reg.drop_duplicates("key_mlbam")
	m = dict(zip("m" + reg.key_mlbam.astype(int).astype(str), reg.key_retro))
	idc = ["batter", "pitcher", "br1_pre", "br2_pre", "br3_pre", "br1_post", "br2_post", "br3_post"] + [f"f{i}" for i in range(2, 10)]
	vals = pd.unique(pd.concat([D[c] for c in idc]).dropna())
	chk["hybrid: feed player ids without a Retrosheet id"] = int(sum(v not in m for v in vals))
	for c in idc:
		D[c] = D[c].map(lambda v: m.get(v, v) if isinstance(v, str) else v)
	with zipfile.ZipFile(WAR / "retrosheet" / "2025plays.zip") as z:
		R = pd.read_csv(z.open(z.namelist()[0]), low_memory=False, encoding="latin-1")
	R = R[R.gametype == "regular"]
	with zipfile.ZipFile(WAR / "retrosheet" / "gameinfo.zip") as z:
		gi = pd.read_csv(z.open("gameinfo.csv"), low_memory=False, encoding="latin-1")
	gi = gi[(gi.season == 2025) & (gi.gametype == "regular")]
	both = set(G.gid) & set(R.gid)
	chk["hybrid: feed games also in Retrosheet (replaced)"] = len(both)
	chk["hybrid: feed games not in Retrosheet (dropped)"] = len(set(G.gid) - both)
	# a replaced game must have the same final score in both sources
	gs = G.set_index("gid")
	gr = gi.set_index("gid")
	same = [g for g in both if (gs.vruns[g], gs.hruns[g]) == (gr.vruns[g], gr.hruns[g])]
	chk["hybrid: replaced games with the same final score"] = len(same)
	keep = set(same)
	cols = list(D.columns)
	Rk = R[~R.gid.isin(keep)].reindex(columns=cols)
	Dk = D[D.gid.isin(keep)]
	H = pd.concat([Rk, Dk], ignore_index=True)
	H["_o"] = np.arange(len(H))
	H = H.merge(gi[["gid", "date", "number"]].rename(columns={"date": "_d"}), on="gid", how="left").sort_values(["_d", "number", "gid", "_o"], kind="stable").drop(columns=["_d", "number", "_o"])
	pd.Series(sorted(keep)).rename("gid").to_frame().to_parquet(SCR / "run_2025h" / "sample_games.parquet", index=False)
	Gh = gi[["gid", "visteam", "hometeam", "site", "date", "number", "innings", "gametype", "vruns", "hruns", "season"]].copy()
	Gh = Gh.merge(G[["gid", "game_pk"]], on="gid", how="left")
	return H, Gh


def main() -> None:
	season = int(sys.argv[1])
	label = sys.argv[2] if len(sys.argv) > 2 else str(season)
	out = SCR / f"run_{label}"
	(out / "retrosheet").mkdir(parents=True, exist_ok=True)
	codes = team_codes()
	sites = site_codes()
	sav = savant_fielders(season)
	print("Savant plate appearances with fielders:", len(sav), flush=True)
	chk: Counter = Counter()
	rows, games, names = [], [], {}
	files = sorted((RAW / f"feeds{season}").glob("*.json.gz"))
	for i, f in enumerate(files):
		feed = json.loads(gzip.decompress(f.read_bytes()))
		gd = feed["gameData"]
		for v in gd.get("players", {}).values():
			names[f"m{v['id']}"] = v.get("fullName", "")
		if gd["game"]["type"] != "R" or gd["status"]["abstractGameState"] != "Final":
			chk["feeds skipped (not a final regular-season game)"] += 1
			continue
		g = Game(feed, codes, sav, chk, sites)
		try:
			rr = g.run()
		except Exception as e:  # report, never hide
			chk["games failed"] += 1
			print("FAILED", f.name, repr(e)[:200], flush=True)
			continue
		ls = feed["liveData"]["linescore"]
		vr, hr = ls["teams"]["away"]["runs"], ls["teams"]["home"]["runs"]
		got_v = sum(r["runs"] for r in rr if r["top_bot"] == 0)
		got_h = sum(r["runs"] for r in rr if r["top_bot"] == 1)
		chk["games"] += 1
		if (got_v, got_h) != (vr, hr):
			chk["games whose rebuilt runs differ from the final score"] += 1
		games.append({"gid": g.gid, "game_pk": g.pk, "visteam": g.code["away"], "hometeam": g.code["home"], "site": g.site, "date": int(g.date), "number": g.number,
			"innings": g.sched, "gametype": "regular", "vruns": vr, "hruns": hr, "season": season})
		for r in rr:
			r.pop("bat", None)
		rows.extend(rr)
		if i % 200 == 0:
			print(i, len(files), dict(chk), flush=True)
	G = pd.DataFrame(games)
	dup = G.gid.duplicated(keep=False)
	if dup.any():
		print("duplicate game ids:", G[dup].to_string())
	assert not dup.any()
	D = pd.DataFrame(rows)
	if label == "2025h":
		D, G = hybrid(D, G, chk)
	if label != "2025h":
		D = D.merge(G[["gid", "date", "number"]].rename(columns={"date": "_d"}), on="gid", how="left")
		D = D.sort_values(["_d", "number", "gid"], kind="stable").drop(columns=["_d", "number"])
	buf = io.StringIO()
	D.to_csv(buf, index=False)
	with zipfile.ZipFile(out / "retrosheet" / f"{season}plays.zip", "w", zipfile.ZIP_DEFLATED) as z:
		z.writestr(f"{season}plays.csv", buf.getvalue())
	G.to_parquet(out / f"games_{season}.parquet", index=False)
	pd.DataFrame({"player": list(names), "name": list(names.values())}).to_parquet(out / f"names_{season}.parquet", index=False)
	res = {k: int(v) for k, v in chk.items()}
	res["rows"], res["plate appearances"] = int(len(D)), int(D.pa.sum())
	(out / f"check_{season}.json").write_text(json.dumps(res, indent="\t") + "\n")
	print(json.dumps(res, indent=1))


if __name__ == "__main__":
	main()
