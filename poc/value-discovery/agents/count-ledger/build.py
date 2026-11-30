"""Count ledger, step 1: parse Retrosheet pitch strings and value every pitch.

Run from the worktree root:  python3 poc/value-discovery/agents/count-ledger/build.py

Writes scratch/pa_<year>.parquet (one row per plate appearance) and
results/count_values.csv, results/parse_quality.csv.

Pitch-string grammar used (Retrosheet event-file pitch field [memory], checked against
the character counts in the files themselves):
  not pitches, skipped : '1' '2' '3' pickoff throw to that base, '+' the following
                         pickoff throw was by the catcher, '*' the following pitch was
                         blocked by the catcher, '.' a play not involving the batter,
                         '>' runner going on the pitch, 'N' no pitch (balk, interference)
  ball                 : 'B' ball, 'I' intentional ball, 'P' pitchout, 'V' automatic ball
                         (pitcher to mouth; pitch-clock violation and no-pitch
                         intentional walk from 2023)
  strike (always +1)   : 'C' called, 'S' swinging, 'M' missed bunt, 'Q' swinging on a
                         pitchout, 'T' foul tip, 'K' strike of unknown type, 'A'
                         automatic strike (pitch clock), 'L' foul bunt, 'O' foul tip on
                         a bunt (a foul bunt with two strikes is strike three)
  foul (+1 below two)  : 'F' foul, 'R' foul on a pitchout
  ends the PA          : 'X' in play, 'Y' in play on a pitchout, 'H' hit batter
  unknown              : 'U' (the PA is marked unusable)
The PA row's string holds the whole PA (earlier pitches are repeated after a '.').

A PA is "ok" when: the string is present, has no 'U', the count rebuilt before the last
pitch equals Retrosheet's own `balls`/`strikes` fields, the count never passes 3-2
before the last pitch, and the PA is not an intentional walk (those are the manager's).
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

WARDATA = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
HERE = Path("poc/value-discovery/agents/count-ledger")
SCR = HERE / "scratch"
RES = HERE / "results"
YEARS = range(1998, 2026)

SKIP = set("123+*.>N")
BALL = set("BIPV")
STRIKE = set("CSMQTKALO")
FOUL = set("FR")
END = set("XYH")
# pitch classes for the ledger: who "made" the pitch outcome
CALLED = set("BC")  # taken pitch judged by the umpire
SWING = set("SMQTFRLOXY")  # batter offered
CSV_COLS = ["gid", "pitches", "balls", "strikes", "gametype", "umphome", "nump"]


def parse(s: str):
	"""Return (ok, list of (balls, strikes, char) before each pitch)."""
	b = k = 0
	out = []
	for ch in s:
		if ch in SKIP:
			continue
		if b > 3 or k > 2:
			return False, out  # a pitch after the PA should have ended
		out.append((b, k, ch))
		if ch in BALL:
			b += 1
		elif ch in STRIKE:
			k += 1
		elif ch in FOUL:
			if k < 2:
				k += 1
		elif ch in END:
			pass
		else:
			return False, out
	return True, out


def build_year(year: int):
	ev = pd.read_parquet(WARDATA / "events" / f"{year}.parquet", columns=[
		"gid", "date", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "lp", "bat_f", "bathand",
		"pithand", "pa", "ev0", "dre", "f2", "outs_pre", "s_pre", "runs", "score_v", "score_h", "nreg"])
	with zipfile.ZipFile(WARDATA / "retrosheet" / f"{year}plays.zip") as z:
		with z.open(z.namelist()[0]) as f:
			raw = pd.read_csv(f, usecols=CSV_COLS, low_memory=False, encoding="latin-1")
	raw = raw[raw.gametype == "regular"].reset_index(drop=True)
	assert len(raw) == len(ev) and (raw.gid.values == ev.gid.values).all()
	ev["pitches"] = raw.pitches.values
	ev["rb"] = pd.to_numeric(raw.balls, errors="coerce").values
	ev["rs"] = pd.to_numeric(raw.strikes, errors="coerce").values
	ev["ump"] = raw.umphome.values
	# context-neutral linear weight: season mean run-expectancy change of the event class
	pa = ev[ev.pa == 1].copy()
	pa["lw"] = pa.groupby("ev0").dre.transform("mean")
	pa["row"] = np.arange(len(pa))

	rows_pa, rows_b, rows_k, rows_ch, rows_last = [], [], [], [], []
	ok = np.zeros(len(pa), bool)
	why = np.zeros(len(pa), np.int8)  # 0 ok, 1 missing, 2 unknown/overrun, 3 count mismatch, 4 intentional walk
	iw = (pa.ev0 == "IBB").to_numpy()
	rb, rs = pa.rb.to_numpy(), pa.rs.to_numpy()
	for i, s in enumerate(pa.pitches.to_numpy()):
		if iw[i]:
			why[i] = 4
			continue
		if not isinstance(s, str) or not s:
			why[i] = 1
			continue
		good, seq = parse(s)
		if not good or not seq:
			why[i] = 2 if seq or not good else 1
			continue
		lb, lk, _ = seq[-1]
		if not (lb == rb[i] and lk == rs[i]) or lb > 3 or lk > 2:
			why[i] = 3
			continue
		ok[i] = True
		n = len(seq)
		for j, (b, k, ch) in enumerate(seq):
			rows_pa.append(i)
			rows_b.append(b)
			rows_k.append(k)
			rows_ch.append(ch)
			rows_last.append(j == n - 1)
	pa["ok"] = ok
	pa["why"] = why
	p = pd.DataFrame({"row": np.array(rows_pa, np.int32), "b": np.array(rows_b, np.int8), "k": np.array(rows_k, np.int8),
					  "ch": rows_ch, "term": np.array(rows_last, bool)})
	if len(p) == 0:  # a season with no usable pitch strings
		sys.stderr.write(f"{year}: no usable pitch strings\n")
		q = {"season": year, "pa": len(pa), "ok": 0.0, "missing": (why == 1).mean(), "unknown_or_overrun": (why == 2).mean(),
			 "count_mismatch": (why == 3).mean(), "intentional_walk": (why == 4).mean(), "pitches": 0}
		return q, None
	p["c"] = p.b * 3 + p.k  # count id 0..11
	p["lw"] = pa.lw.to_numpy()[p.row.to_numpy()]
	# V(count): mean linear weight of every PA that passed through the count
	visit = p.drop_duplicates(["row", "c"])
	V = visit.groupby("c").lw.mean().reindex(range(12)).to_numpy()
	nvis = visit.groupby("c").size().reindex(range(12)).to_numpy()
	# run swing of each pitch
	v_now = V[p.c.to_numpy()]
	v_next = np.empty(len(p))
	v_next[:-1] = v_now[1:]
	v_next[p.term.to_numpy()] = p.lw.to_numpy()[p.term.to_numpy()]
	p["sw"] = v_next - v_now
	p["pno"] = p.groupby("row").cumcount()
	ch = p.ch
	p["called"] = ch.isin(list(CALLED))
	p["swung"] = ch.isin(list(SWING))
	p["two"] = p.k == 2
	# taken pitches relative to the average taken pitch at that count: "was it called a strike more often
	# than usual", in runs, without rewarding or punishing how often pitches are taken
	p["swc"] = 0.0
	cm = p.called.to_numpy()
	p.loc[cm, "swc"] = p.sw[cm] - p[cm].groupby("c").sw.transform("mean")

	g = p.groupby("row")
	agg = pd.DataFrame({
		"np": g.size(),
		"total": g.sw.sum(),
		"last": p[p.term].set_index("row").sw,
		"first": p[p.pno == 0].set_index("row").sw,
		"called": p[p.called].groupby("row").sw.sum(),
		"calledc": p[p.called].groupby("row").swc.sum(),
		"called_battle": p[p.called & ~p.term].groupby("row").sw.sum(),
		"swung": p[p.swung].groupby("row").sw.sum(),
		"two": p[p.two].groupby("row").sw.sum(),  # everything from the first two-strike pitch on
		"n_called": p[p.called].groupby("row").size(),
		"n_cstrike": p[ch == "C"].groupby("row").size(),
		"n2": p[p.two].groupby("row").size(),
		"n2f": p[p.two & ch.isin(["F", "R"])].groupby("row").size(),
		"n2sw": p[p.two & p.swung].groupby("row").size(),
		"last_called": p[p.term].set_index("row").called,
		"last_swung": p[p.term].set_index("row").swung,
		"c_last": p[p.term].set_index("row").c,
		"fp_strike": (p[p.pno == 0].set_index("row").ch.isin(list(STRIKE | FOUL | set("XY")))),
		"fp_swing": (p[p.pno == 0].set_index("row").swung),
		"fp_end": p[p.pno == 0].set_index("row").term,
	})
	pa = pa.merge(agg, left_on="row", right_index=True, how="left")
	for c in ["called", "calledc", "called_battle", "swung", "two", "n_called", "n_cstrike", "n2", "n2f", "n2sw"]:
		pa.loc[pa.ok, c] = pa.loc[pa.ok, c].fillna(0)
	pa["battle"] = pa.total - pa["last"]
	# pitch count for workload even when the string is unusable: count pitch characters
	def rough(s):
		if not isinstance(s, str):
			return np.nan
		return sum(1 for ch in s if ch not in SKIP)
	pa["np_rough"] = [rough(s) for s in pa.pitches.to_numpy()]
	# conservation check: total == lw - V(0-0)
	d = (pa.total - (pa.lw - V[0]))[pa.ok]
	assert d.abs().max() < 1e-9, d.abs().max()
	pa["season"] = year
	pa = pa.drop(columns=["pitches", "rb", "rs", "pa", "row"])
	pa.to_parquet(SCR / f"pa_{year}.parquet", index=False)
	q = {"season": year, "pa": len(pa), "ok": ok.mean(), "missing": (why == 1).mean(), "unknown_or_overrun": (why == 2).mean(),
		 "count_mismatch": (why == 3).mean(), "intentional_walk": (why == 4).mean(), "pitches": len(p)}
	cv = pd.DataFrame({"season": year, "balls": np.arange(12) // 3, "strikes": np.arange(12) % 3, "V": V, "n": nvis})
	sys.stderr.write(f"{year} pa={len(pa)} ok={ok.mean():.4f} pitches={len(p)}\n")
	return q, cv


def main():
	SCR.mkdir(exist_ok=True)
	RES.mkdir(exist_ok=True)
	qs, cvs = [], []
	for y in YEARS:
		q, cv = build_year(y)
		qs.append(q)
		if cv is not None:
			cvs.append(cv)
	pd.DataFrame(qs).round(5).to_csv(RES / "parse_quality.csv", index=False)
	pd.concat(cvs).round(5).to_csv(RES / "count_values.csv", index=False)


if __name__ == "__main__":
	main()
