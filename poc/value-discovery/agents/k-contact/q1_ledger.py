"""Question 1: the full price of a strikeout against each kind of contact out, as an exact ledger.

For every plate appearance, dre = plain + extra, where `plain` is "same runners, one more out"
and `extra` is booked to exactly one piece (b1_build.py). So in every base-out state

  mean dre(contact family) - mean dre(strikeout)
      = [plain_C - plain_K]            (zero inside one season; a season-mix sliver across an era)
      + sum of contact pieces          (double plays, error, fielder's choice, runner out instead, advancement)
      - sum of strikeout pieces        (dropped third strike, wild pitch, steal on the pitch, strike-out-throw-out)

"Standardised" numbers weight every state by its share of ALL plate appearances in the era, so
both kinds of out are priced over the states hitters actually face. Bootstrap: 300 resamples of games.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/k-contact/q1_ledger.py
Writes results/q1_ledger.json, results/q1_price_by_state.csv, results/q1_pieces.csv
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from lib import ERAS, RES, SEED, ci, load_pa, state_name  # noqa: E402

FAMS = ["K", "G", "F", "P", "L"]
CP = ["dp", "roe", "fc0", "fcout", "adv_score", "adv_move"]
KP = ["k_dp", "k_safe", "k_sb", "k_wp", "k_oth"]
Q = ["n", "dre", "plain", "nump"] + CP + KP
NB = 300
# The lab's measured value of one extra pitch seen (runs): same game -0.0003 (-0.0020, +0.0013)
# [read: agents/pitch-drain/RESULT.md]; later games +0.0008 per bullpen pitch (-0.0005, +0.0019), 0.67 bullpen
# pitches per extra pitch [read: agents/adv-drain/RESULT.md, agents/pitch-drain/RESULT.md].
PITCH_PT, PITCH_HI, PITCH_LO = -0.0003 + 0.67 * 0.0008, 0.0013 + 0.67 * 0.0019, -0.0020 + 0.67 * -0.0005


def summarise(T: np.ndarray, w: np.ndarray) -> dict:
	"""T[state, fam (K,G,F,P,L), quantity] sums -> standardised and by-state ledgers. Family index 5 = all contact."""
	T = np.concatenate([T, T[:, 1:5].sum(axis=1, keepdims=True)], axis=1)
	n = np.maximum(T[:, :, 0], 1e-9)
	m = T[:, :, 1:] / n[:, :, None]  # per-state means of dre, plain, nump, pieces
	out = {}
	for j, name in ((5, "C"), (1, "G"), (2, "F"), (3, "P"), (4, "L")):
		ok = (T[:, j, 0] > 0) & (T[:, 0, 0] > 0)
		ww = np.where(ok, w, 0.0)
		ww = ww / ww.sum()
		d = m[:, j] - m[:, 0]  # contact minus strikeout, per state, per quantity
		pieces = {"season_mix": d[:, 1]}
		for i, p in enumerate(CP):
			pieces[p] = m[:, j, 3 + i]
		for i, p in enumerate(KP):
			pieces[p] = -m[:, 0, 3 + len(CP) + i]
		row = {"net": float(ww @ d[:, 0]), "pitches_K_minus_contact": float(-(ww @ d[:, 2]))}
		for p, v in pieces.items():
			row[p] = float(ww @ v)
		row["by_state"] = d[:, 0]
		row["by_state_pieces"] = {p: v for p, v in pieces.items()}
		out[name] = row
	return out


def main() -> None:
	rng = np.random.default_rng(SEED)
	d = load_pa(cols=["season", "gid", "s_pre", "fam", "piece", "dre", "plain", "extra", "nump"])
	res, rows_state, rows_piece = {}, [], []
	for era, (a, b) in ERAS.items():
		for tag, sel in ((era, (d.season >= a) & (d.season <= b)), (era + " ex 2020", (d.season >= a) & (d.season <= b) & (d.season != 2020))):
			if tag.endswith("ex 2020") and not (a <= 2020 <= b):
				continue
			x = d[sel]
			w = np.bincount(x.s_pre, minlength=24)[:24].astype(float)
			w /= w.sum()
			x = x[x.fam.isin(FAMS)]
			g, games = pd.factorize(x.gid)
			f = x.fam.map({k: i for i, k in enumerate(FAMS)}).to_numpy()
			cell = x.s_pre.to_numpy() * 5 + f
			key = g.astype(np.int64) * 120 + cell
			uk, inv = np.unique(key, return_inverse=True)
			A = np.zeros((len(uk), len(Q)))
			A[:, 0] = np.bincount(inv, minlength=len(uk))
			A[:, 1] = np.bincount(inv, x.dre, minlength=len(uk))
			A[:, 2] = np.bincount(inv, x.plain, minlength=len(uk))
			A[:, 3] = np.bincount(inv, x.nump.fillna(x.nump.mean()), minlength=len(uk))
			pc = x.piece.to_numpy()
			ex = x.extra.to_numpy()
			for i, p in enumerate(CP + KP):
				A[:, 4 + i] = np.bincount(inv, np.where(pc == p, ex, 0.0), minlength=len(uk))
			ug, uc = uk // 120, uk % 120

			def table(wt: np.ndarray) -> np.ndarray:
				T = np.zeros((120, len(Q)))
				for q in range(len(Q)):
					T[:, q] = np.bincount(uc, A[:, q] * wt, minlength=120)
				return T.reshape(24, 5, len(Q))

			T0 = table(np.ones(len(uk)))
			# exactness: per state and family, dre == plain + pieces
			gap = np.abs(T0[:, :, 1] - T0[:, :, 2] - T0[:, :, 4:].sum(axis=2)).max()
			obs = summarise(T0, w)
			boots = []
			for _ in range(NB):
				gw = np.bincount(rng.integers(0, len(games), len(games)), minlength=len(games)).astype(float)
				boots.append(summarise(table(gw[ug]), w))
			e = {"games": int(len(games)), "n": {k: int(T0[:, i, 0].sum()) for i, k in enumerate(FAMS)}, "ledger_max_gap_runs": float(gap), "vs": {}}
			raw_k = T0[:, 0, 1].sum() / T0[:, 0, 0].sum()
			raw_c = T0[:, 1:, 1].sum() / T0[:, 1:, 0].sum()
			e["raw_own_state_mix"] = {"K": round(raw_k, 4), "contact": round(raw_c, 4), "contact_minus_K": round(raw_c - raw_k, 4)}
			for name in ("C", "G", "F", "P", "L"):
				o = obs[name]
				v = {"net_contact_minus_K": round(o["net"], 4), "ci": ci([bb[name]["net"] for bb in boots]), "pieces": {}}
				tot = 0.0
				for p in ["season_mix"] + CP + KP:
					v["pieces"][p] = {"runs": round(o[p], 4), "ci": ci([bb[name][p] for bb in boots])}
					tot += o[p]
					rows_piece.append({"era": tag, "contact_family": name, "piece": p, "runs_per_out": round(o[p], 5), "lo": ci([bb[name][p] for bb in boots])[0], "hi": ci([bb[name][p] for bb in boots])[1]})
				v["pieces_sum_minus_net"] = float(tot - o["net"])
				dp = o["pitches_K_minus_contact"]
				v["pitches_K_minus_contact"] = round(dp, 3)
				v["pitch_value_to_K_runs"] = {"point": round(dp * PITCH_PT, 5), "bound": [round(dp * PITCH_LO, 5), round(dp * PITCH_HI, 5)]}
				rows_piece.append({"era": tag, "contact_family": name, "piece": "NET (contact minus strikeout)", "runs_per_out": round(o["net"], 5), "lo": v["ci"][0], "hi": v["ci"][1]})
				e["vs"][name] = v
				if name in ("C", "G", "F"):
					bs = np.array([bb[name]["by_state"] for bb in boots])
					for s in range(24):
						rows_state.append({"era": tag, "contact_family": name, "state": state_name(s), "share_of_pa": round(w[s], 4), "n_K": int(T0[s, 0, 0]),
							"n_contact": int(T0[s, {"C": slice(1, 5), "G": 1, "F": 2}[name], 0].sum()), "K_tax_runs": round(o["by_state"][s], 4), "lo": ci(bs[:, s])[0], "hi": ci(bs[:, s])[1],
							**{p: round(float(v2[s]), 4) for p, v2 in o["by_state_pieces"].items()}})
			res[tag] = e
			print(tag, "games", len(games), "gap %.1e" % gap, "| C-K %.4f %s" % (obs["C"]["net"], e["vs"]["C"]["ci"]), "G %.4f F %.4f P %.4f L %.4f" % tuple(obs[k]["net"] for k in "GFPL"), "pitches +%.2f" % obs["C"]["pitches_K_minus_contact"], flush=True)
	(RES / "q1_ledger.json").write_text(json.dumps(res, indent=1))
	pd.DataFrame(rows_state).to_csv(RES / "q1_price_by_state.csv", index=False)
	pd.DataFrame(rows_piece).to_csv(RES / "q1_pieces.csv", index=False)


if __name__ == "__main__":
	main()
