"""W3-full, step 0: choose the opponent-quality model on the fit seasons (1998-2014) only.

For every plate appearance, y = its event's linear weight minus the season mean. Each model predicts y from
the batter's and the pitcher's rates measured OUTSIDE that game (leave-one-game-out, same season), shrunk
toward the player's group (pitchers batting / everyone else; position players pitching / pitchers) with
k plate appearances of prior:
  additive   y_hat = r_batter + r_pitcher (+ league platoon cell offset)
  log5       six event classes (K, BB+HBP, HR, 1B, 2B+3B, other) combined by odds ratios, valued at the
             season's class linear weights (+ league platoon cell as a third odds factor)
Score: share of the plate-appearance variance explained (1 - MSE / MSE of predicting 0) and the slope of
y on y_hat (1 = the rates are already the right size). Also: how much of the log5-minus-additive gap is the
strikeout-on-strikeout interaction (KC8).

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/leverage-weight/w3_choose.py
Writes results/w3_choose.json.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import common as C  # noqa: E402

KS = (50, 100, 200, 400, 800, 1600)


def season(y: int) -> dict:
	d = C.add_lw(C.load_season(y))
	pp_set = C.position_pitchers(y, d)
	pa = d[d.pa == 1].reset_index(drop=True)
	yv = (pa.lw - pa.lw.mean()).to_numpy()
	cls = C.ev_class(pa)
	oh = np.column_stack([(cls == c).astype(float) for c in C.CLASSES])
	plg = oh.mean(axis=0)
	val = np.array([pa.lw[cls == c].mean() for c in C.CLASSES])
	gb = np.where(pa.bat_f == 1, "P", "H")
	gp = np.where(pa.pitcher.isin(pp_set), "PP", "P")
	bh = np.where(pa.bathand == "B", np.where(pa.pithand == "R", "L", "R"), pa.bathand)
	cell = pd.Series(bh + pa.pithand.to_numpy())
	cell_off = pd.Series(yv).groupby(cell).mean().reindex(cell).to_numpy()
	cell_rate = pd.DataFrame(oh).groupby(cell).mean().reindex(cell).to_numpy()
	out = {}
	for k in KS:
		rb = C.logo_mean(pa, "batter", yv, gb, k)
		rp = C.logo_mean(pa, "pitcher", yv, gp, k)
		pb = C.logo_rates(pa, "batter", oh, gb, k)
		ppr = C.logo_rates(pa, "pitcher", oh, gp, k)
		e_avg = plg @ val
		l5 = C.log5(pb, ppr, plg) @ val - e_avg
		l5p = C.log5(pb * cell_rate / plg, ppr, plg) @ val - e_avg
		for name, pred in (("additive", rb + rp), ("additive+platoon", rb + rp + cell_off), ("log5", l5), ("log5+platoon", l5p)):
			out[(k, name)] = (float(((yv - pred) ** 2).sum()), float((yv ** 2).sum()), float((pred * yv).sum()), float((pred * pred).sum()), len(yv))
		if k == 400:
			# KC8: log5 minus additive against the product of the two strikeout rates (centred)
			gap = l5 - (rb + rp)
			kb, kp = pb[:, 0] - plg[0], ppr[:, 0] - plg[0]
			x = kb * kp
			out["kc8"] = (float(np.corrcoef(gap, x)[0, 1]), float(gap.std()))
	return out


def main() -> None:
	acc: dict = {}
	kc = []
	for y in range(1998, C.FIT_END + 1):
		r = season(y)
		kc.append(r.pop("kc8"))
		for key, v in r.items():
			a = acc.setdefault(key, np.zeros(5))
			a += np.array(v)
		print(y, flush=True)
	tab = []
	for (k, name), (sse, sst, xy, xx, n) in acc.items():
		tab.append({"k": k, "model": name, "share explained (per mille)": round(1000 * (1 - sse / sst), 3), "slope of y on prediction": round(xy / xx, 3), "PA": int(n)})
	tab = pd.DataFrame(tab).sort_values(["model", "k"])
	print(tab.to_string(index=False))
	best = tab.sort_values("share explained (per mille)").iloc[-1]
	js = {"fit seasons": "1998-2014", "table": tab.to_dict("records"), "best": best.to_dict(),
		"KC8: corr of log5-minus-additive with strikeout-rate product (k=400), mean over seasons": round(float(np.mean([a for a, _ in kc])), 3),
		"SD of log5-minus-additive per PA (runs), mean": round(float(np.mean([b for _, b in kc])), 4)}
	C.RES.mkdir(exist_ok=True)
	(C.RES / "w3_choose.json").write_text(json.dumps(js, indent="\t", default=str) + "\n")
	print(json.dumps({k: v for k, v in js.items() if k != "table"}, indent=1, default=str))


if __name__ == "__main__":
	main()
