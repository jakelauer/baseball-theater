"""Stage 1: Retrosheet plays -> one tidy play table per season with run and win values.

For every regular-season play this computes
  * the base-out state before and after, and runs scored;
  * run expectancy (RE) of both states from that season's own 24-state table, so
    `dre` = change in run expectancy + runs scored (RE24 of the play);
  * win expectancy (WE) of both states from a Markov model built on that season's
    distribution of runs-to-end-of-inning, so `dwe` = change in the batting team's win
    probability (WPA of the play);
  * the leverage index (LI) of the state: expected |dwe| here / average over all PAs.

The WE model assumes two league-average teams and independent half innings. It knows the
scheduled game length (7-inning doubleheaders in 2020-21) and the extra-inning runner on
second (2020 on). It deliberately has no home-field term: the batting-last edge is in,
the rest of home advantage is a constant that cancels out of every play's *change*.

Output: data/events/<year>.parquet. Run: python3 -I events.py [first] [last]
"""
from __future__ import annotations

import pathlib
import sys
import zipfile

import numpy as np
import pandas as pd

DATA = pathlib.Path(__file__).resolve().parent / "data"
OUT = DATA / "events"
MAXK = 14  # runs-to-end-of-inning distribution is capped here (probability mass folded in)
HMAX = 30  # score differences are clamped to +-HMAX in the WE tables

USECOLS = [
	"gid", "inning", "top_bot", "site", "batteam", "pitteam", "score_v", "score_h", "batter", "pitcher", "lp", "bat_f",
	"bathand", "pithand", "pa", "single", "double", "triple", "hr", "sh", "sf", "hbp", "walk", "k", "xi", "roe", "fc",
	"othout", "bip", "bunt", "iw", "gdp", "wp", "pb", "bk", "oa", "di", "sb2", "sb3", "sbh", "cs2", "cs3", "csh",
	"pko1", "pko2", "pko3", "e1", "e2", "e3", "e4", "e5", "e6", "e7", "e8", "e9", "outs_pre", "outs_post",
	"br1_pre", "br2_pre", "br3_pre", "br1_post", "br2_post", "br3_post", "runs", "f2", "f3", "f4", "f5", "f6", "f7",
	"f8", "f9", "firstf", "hittype", "date", "gametype",
]


def load_plays(year: int) -> pd.DataFrame:
	"""Read one season's parsed plays, regular season only, in game order."""
	with zipfile.ZipFile(DATA / "retrosheet" / f"{year}plays.zip") as z:
		with z.open(z.namelist()[0]) as f:
			df = pd.read_csv(f, usecols=USECOLS, low_memory=False, encoding="latin-1")
	df = df[df.gametype == "regular"].drop(columns=["gametype"]).reset_index(drop=True)
	df["season"] = year
	return df


def classify(df: pd.DataFrame) -> pd.DataFrame:
	"""Add the event class of each plate appearance and the batted-ball type.

	`ev` is the class the batter is credited for; `ev0` drops the fielder zone so a
	context-neutral weight exists per classic event. `bbt` is G/F/L/B (pop-ups are folded
	into F because Retrosheet's sources stopped separating them around 2010).
	"""
	ht = df.hittype.fillna("U").astype(str)
	bbt = np.where(ht.str.startswith("B") | (df.bunt == 1), "B", np.where(ht.isin(["F", "P"]), "F", np.where(ht == "L", "L", np.where(ht == "G", "G", "U"))))
	df["bbt"] = np.where(df.bip == 1, bbt, "")
	zone = np.where(df.firstf.isin([7, 8, 9]), df.firstf.astype(int).astype(str), "I")
	ev0 = np.select(
		[df.pa != 1, df.hr == 1, df.triple == 1, df.double == 1, df.single == 1, df.iw == 1, df.walk == 1, df.hbp == 1, df.k == 1,
		 df.xi == 1, df.roe == 1, df.sh == 1, df.sf == 1, df.fc == 1, df.othout == 1],
		["", "HR", "3B", "2B", "1B", "IBB", "BB", "HBP", "K", "XI", "ROE", "SH", "SF", "FC", "OUT"],
		default="OTH",
	)
	df["ev0"] = ev0
	ev = np.where(ev0 == "1B", "1B" + zone, np.where(ev0 == "OUT", "OUT" + df.bbt, ev0))
	df["ev"] = ev
	return df


def add_states(df: pd.DataFrame) -> pd.DataFrame:
	"""Base-out states, half-inning ids and runs still to come in the half inning."""
	for when in ("pre", "post"):
		bases = sum(df[f"br{b}_{when}"].notna().astype(np.int8) * (1 << (b - 1)) for b in (1, 2, 3))
		df[f"bases_{when}"] = bases.astype(np.int8)
	df["s_pre"] = (df.bases_pre * 3 + df.outs_pre).astype(np.int16)
	df["s_post"] = np.where(df.outs_post >= 3, 24, df.bases_post * 3 + df.outs_post).astype(np.int16)
	half = df.gid + "_" + df.inning.astype(str) + "_" + df.top_bot.astype(str)
	df["half"] = pd.factorize(half)[0]
	tot = df.groupby("half").runs.transform("sum")
	before = df.groupby("half").runs.cumsum() - df.runs
	df["runs_rest"] = (tot - before).astype(np.int16)  # runs from this play (inclusive) to the end of the half inning
	return df


def re_tables(df: pd.DataFrame, nreg: pd.Series, tiebreak: bool) -> tuple[np.ndarray, np.ndarray]:
	"""Season run expectancy by state (25 entries, state 24 = inning over = 0) and the
	distribution of runs-to-end-of-inning by state (25 x MAXK+1).

	Estimated only from half innings that cannot be cut short by a walk-off and, once the
	extra-inning runner exists, only from regulation innings.
	"""
	ok = ~((df.top_bot == 1) & (df.inning >= nreg))
	if tiebreak:
		ok &= df.inning <= nreg
	d = df[ok]
	re = np.zeros(25)
	re[:24] = d.groupby("s_pre").runs_rest.mean().reindex(range(24)).to_numpy()
	dist = np.zeros((25, MAXK + 1))
	k = np.minimum(d.runs_rest.to_numpy(), MAXK)
	np.add.at(dist, (d.s_pre.to_numpy(), k), 1.0)
	dist[24, 0] = 1.0
	dist /= dist.sum(axis=1, keepdims=True)
	return re, dist


class WinExpectancy:
	"""Home-team win probability at any (regulation length, inning, half, state, home lead).

	Built by backward induction from the season's runs-to-end-of-inning distributions.
	All extra innings share one table (index nreg+1) because they are identical in the model.
	"""

	def __init__(self, dist: np.ndarray, tiebreak: bool) -> None:
		self.dist = dist
		self.tables: dict[int, np.ndarray] = {}
		for nreg in (7, 9):
			self.tables[nreg] = self._build(nreg, tiebreak)

	@staticmethod
	def _shift(v: np.ndarray, k: int) -> np.ndarray:
		"""v indexed by lead h; return w with w[h] = v[h + k], clamped at the ends."""
		idx = np.clip(np.arange(-HMAX, HMAX + 1) + k, -HMAX, HMAX) + HMAX
		return v[idx]

	def _build(self, nreg: int, tiebreak: bool) -> np.ndarray:
		dist = self.dist
		h = np.arange(-HMAX, HMAX + 1)
		# tab[inning 1..nreg+1, half, state 0..23, lead]
		tab = np.zeros((nreg + 2, 2, 24, 2 * HMAX + 1))
		start_extra = 6 if tiebreak else 0  # runner on second, nobody out (bases bit 2 -> 2*3+0)

		def half_tables(after: np.ndarray, sign: int) -> np.ndarray:
			"""WE for every state of a half inning, given the WE `after` it as a function of
			the lead; the batting team's k runs move the home lead by sign*k."""
			out = np.zeros((24, 2 * HMAX + 1))
			for k in range(MAXK + 1):
				out += dist[:24, k][:, None] * self._shift(after, sign * k)[None, :]
			return out

		# Extra innings: solve the fixed point for the tied start of an extra inning.
		x = 0.5
		for _ in range(60):
			after_bot = np.where(h > 0, 1.0, np.where(h < 0, 0.0, x))
			bot = half_tables(after_bot, +1)
			after_top = np.where(h > 0, 1.0, bot[start_extra])
			top = half_tables(after_top, -1)
			x = top[start_extra, HMAX]
		tab[nreg + 1, 1], tab[nreg + 1, 0] = bot, top
		next_top_start = np.where(h > 0, 1.0, np.where(h < 0, 0.0, x))  # after the bottom of the last regulation inning
		for inn in range(nreg, 0, -1):
			bot = half_tables(next_top_start, +1)
			after_top = np.where((h > 0) & (inn >= nreg), 1.0, bot[0])
			top = half_tables(after_top, -1)
			tab[inn, 1], tab[inn, 0] = bot, top
			next_top_start = top[0]
		self._x = x
		return tab

	def lookup(self, nreg: np.ndarray, inning: np.ndarray, top_bot: np.ndarray, state: np.ndarray, lead: np.ndarray) -> np.ndarray:
		"""Home win probability for a live state (0..23); ended half innings go through `_we_post`."""
		out = np.empty(len(nreg))
		lead = np.clip(lead, -HMAX, HMAX)
		for n in (7, 9):
			m = nreg == n
			if not m.any():
				continue
			tab = self.tables[n]
			inn = np.minimum(inning[m], n + 1)
			tb, st, ld = top_bot[m], state[m], lead[m]
			res = tab[inn, tb, st, ld + HMAX]
			# walk-off: home takes the lead in the bottom of the last inning or later
			res = np.where((tb == 1) & (inn >= n) & (ld > 0), 1.0, res)
			out[m] = res
		return out


def process(year: int, gameinfo: pd.DataFrame) -> pd.DataFrame:
	df = add_states(classify(load_plays(year)))
	gi = gameinfo.set_index("gid")
	nreg = df.gid.map(gi.innings).fillna(9).astype(int)
	nreg = nreg.where(nreg.isin([7, 9]), 9)
	df["nreg"] = nreg.astype(np.int8)
	tiebreak = year >= 2020
	re, dist = re_tables(df, nreg, tiebreak)
	df["re_pre"] = re[df.s_pre.to_numpy()]
	df["re_post"] = re[df.s_post.to_numpy()]
	df["dre"] = df.re_post - df.re_pre + df.runs

	we = WinExpectancy(dist, tiebreak)
	inn, tb = df.inning.to_numpy(), df.top_bot.to_numpy()
	lead = (df.score_h - df.score_v).to_numpy()
	extra = inn > nreg.to_numpy()
	# In extra innings with the runner on second the lookup tables already start from that state,
	# and real plays carry the real runner, so states are used as recorded.
	s_pre, s_post = df.s_pre.to_numpy(), df.s_post.to_numpy()
	we_pre = we.lookup(nreg.to_numpy(), inn, tb, s_pre, lead)
	lead_post = lead + np.where(tb == 1, 1, -1) * df.runs.to_numpy()
	we_post = _we_post(we, nreg.to_numpy(), inn, tb, s_post, lead_post, tiebreak)
	sign = np.where(tb == 1, 1.0, -1.0)
	df["we_pre_bat"] = np.where(tb == 1, we_pre, 1 - we_pre)
	df["dwe"] = sign * (we_post - we_pre)
	df["li_raw"] = _expected_swing(df, we, nreg.to_numpy(), lead, tiebreak)
	df["li"] = df.li_raw / df.li_raw[df.pa == 1].mean()
	df["extra"] = extra
	return df


def _we_post(we: WinExpectancy, nreg: np.ndarray, inn: np.ndarray, tb: np.ndarray, s_post: np.ndarray, lead_post: np.ndarray, tiebreak: bool) -> np.ndarray:
	"""Home WE after a play. An ended half inning hands over to the next half's start state,
	which is the runner-on-second state in extra innings under the tiebreak rule."""
	out = we.lookup(nreg, inn, tb, np.minimum(s_post, 23), lead_post)
	ended = s_post == 24
	if ended.any():
		n, i, t, ld = nreg[ended], inn[ended], tb[ended], np.clip(lead_post[ended], -HMAX, HMAX)
		res = np.empty(ended.sum())
		for nr in (7, 9):
			m = n == nr
			if not m.any():
				continue
			tab = we.tables[nr]
			im, tm, lm = i[m], t[m], ld[m]
			r = np.empty(m.sum())
			top_end = tm == 0
			# after a top half the home team bats in the same inning
			same = np.minimum(im, nr + 1)
			start_state_same = np.where((im > nr) & tiebreak, 6, 0)
			r_top = np.where((im >= nr) & (lm > 0), 1.0, tab[same, 1, start_state_same, lm + HMAX])
			nxt_raw = im + 1
			nxt = np.minimum(nxt_raw, nr + 1)
			start_state_next = np.where((nxt_raw > nr) & tiebreak, 6, 0)
			over = im >= nr
			r_bot = np.where(over & (lm > 0), 1.0, np.where(over & (lm < 0), 0.0, tab[nxt, 0, start_state_next, lm + HMAX]))
			r = np.where(top_end, r_top, r_bot)
			res[m] = r
		out[ended] = res
	return out


def _expected_swing(df: pd.DataFrame, we: WinExpectancy, nreg: np.ndarray, lead: np.ndarray, tiebreak: bool) -> np.ndarray:
	"""Expected absolute WE change of a plate appearance from each play's state, using the
	season's empirical transition frequencies out of that base-out state. This is the
	numerator of the leverage index."""
	pa = df[df.pa == 1]
	trans = pa.groupby(["s_pre", "s_post", "runs"]).size().rename("n").reset_index()
	trans["p"] = trans.n / trans.groupby("s_pre").n.transform("sum")
	inn, tb, s_pre = df.inning.to_numpy(), df.top_bot.to_numpy(), df.s_pre.to_numpy()
	we_pre = we.lookup(nreg, inn, tb, s_pre, lead)
	out = np.zeros(len(df))
	sign = np.where(tb == 1, 1, -1)
	for s, grp in trans.groupby("s_pre"):
		m = np.flatnonzero(s_pre == s)
		if len(m) == 0:
			continue
		acc = np.zeros(len(m))
		for sp, r, p in zip(grp.s_post.to_numpy(), grp.runs.to_numpy(), grp.p.to_numpy()):
			post = _we_post(we, nreg[m], inn[m], tb[m], np.full(len(m), sp), lead[m] + sign[m] * r, tiebreak)
			acc += p * np.abs(post - we_pre[m])
		out[m] = acc
	return out


KEEP = [
	"season", "gid", "date", "site", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "lp", "bat_f", "bathand", "pithand",
	"pa", "bip", "gdp", "wp", "pb", "bk", "oa", "di", "sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3",
	"e1", "e2", "e3", "e4", "e5", "e6", "e7", "e8", "e9", "outs_pre", "outs_post", "br1_pre", "br2_pre", "br3_pre", "runs",
	"f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "firstf", "bbt", "ev0", "ev", "s_pre", "s_post", "half", "nreg", "re_pre",
	"dre", "we_pre_bat", "dwe", "li", "extra", "score_v", "score_h", "single", "double", "triple", "hr", "roe", "k", "walk", "iw", "hbp",
]


def main() -> None:
	first = int(sys.argv[1]) if len(sys.argv) > 1 else 1998
	last = int(sys.argv[2]) if len(sys.argv) > 2 else 2025
	OUT.mkdir(parents=True, exist_ok=True)
	with zipfile.ZipFile(DATA / "retrosheet" / "gameinfo.zip") as z:
		gameinfo = pd.read_csv(z.open("gameinfo.csv"), usecols=["gid", "innings", "season", "gametype"], low_memory=False, encoding="latin-1")
	gameinfo = gameinfo[gameinfo.gametype == "regular"]
	for year in range(first, last + 1):
		df = process(year, gameinfo)
		df[KEEP].to_parquet(OUT / f"{year}.parquet", index=False)
		pa = df[df.pa == 1]
		print(year, len(df), "plays; RE(empty,0)=%.3f" % df.re_pre[df.s_pre == 0].mean(), "sum dre=%.1f" % df.dre.sum(), "mean LI=%.3f" % pa.li.mean(), flush=True)


if __name__ == "__main__":
	main()
