"""adv-kcontact Q1 rebuild: price of a non-hit ball in play (several definitions) minus a strikeout,
standardised over the states of ALL plate appearances in the era, plus own-mix and per-state numbers.
Bootstrap: 200 resamples of games. Reads only scratch/pa_<year>.parquet from a1_build.py.
Run from the worktree root: nice -n 19 python3 -I poc/value-discovery/agents/adv-kcontact/a2_price.py
"""
import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
rng = np.random.default_rng(7)
ERAS = {"1998-2014": (1998, 2014), "2015-2022 ex2020": (2015, 2022), "2023-2025": (2023, 2025)}
NB = 200
KEY = {"1-- 0 out": 3, "1-- 1 out": 4, "--3 1 out": 13, "--3 0 out": 12, "-23 1 out": 19}


def main():
	out = {}
	for era, (a, b) in ERAS.items():
		d = pd.concat([pd.read_parquet(SCR / f"pa_{y}.parquet", columns=["gid", "s_pre", "cls", "rv", "roe", "fc", "sf", "dout", "bat_safe", "hittype"]) for y in range(a, b + 1) if y != 2020])
		w = np.bincount(d.s_pre, minlength=24) / len(d)
		g, games = pd.factorize(d.gid)
		groups = {
			"K": d.cls == "K",
			"C_all_nonhit_bip": d.cls == "C",
			"C_excl_ROE": (d.cls == "C") & (d.roe == 0),
			"C_batter_out_only (no ROE, batter retired)": (d.cls == "C") & (d.roe == 0) & ~d.bat_safe,
			"C_excl_ROE_and_SF": (d.cls == "C") & (d.roe == 0) & (d.sf == 0),
			"C_ground": (d.cls == "C") & (d.hittype == "G"),
			"C_ground_excl_ROE": (d.cls == "C") & (d.hittype == "G") & (d.roe == 0),
		}
		ng = len(games)
		S, N = {}, {}
		for k, m in groups.items():
			key = g[m.to_numpy()] * 24 + d.s_pre.to_numpy()[m.to_numpy()]
			S[k] = np.bincount(key, d.rv.to_numpy()[m.to_numpy()], minlength=ng * 24).reshape(ng, 24)
			N[k] = np.bincount(key, minlength=ng * 24).reshape(ng, 24).astype(float)

		def stat(gw):
			res = {}
			mk = (gw @ S["K"]) / np.maximum(gw @ N["K"], 1e-9)
			for k in groups:
				if k == "K":
					continue
				mc = (gw @ S[k]) / np.maximum(gw @ N[k], 1e-9)
				dd = mc - mk
				ok = (gw @ N[k] > 0) & (gw @ N["K"] > 0)
				ww = np.where(ok, w, 0) / np.where(ok, w, 0).sum()
				res[k] = float(ww @ np.where(ok, dd, 0))
				# own-mix: each class at its own state distribution
				res[k + " own-mix"] = float((gw @ S[k]).sum() / (gw @ N[k]).sum() - (gw @ S["K"]).sum() / (gw @ N["K"]).sum())
				for nm, s in KEY.items():
					res[k + " | " + nm] = float(dd[s])
			return res

		obs = stat(np.ones(ng))
		bs = [stat(np.bincount(rng.integers(0, ng, ng), minlength=ng).astype(float)) for _ in range(NB)]
		out[era] = {"games": ng, "n": {k: int(m.sum()) for k, m in groups.items()}, "share_roe_in_C": float(((d.cls == "C") & (d.roe == 1)).sum() / (d.cls == "C").sum()),
			"share_hittype_missing_in_C": float(((d.cls == "C") & ~d.hittype.isin(["G", "F", "L", "P", "BG", "BP", "BL"])).sum() / (d.cls == "C").sum())}
		for k, v in obs.items():
			arr = np.array([x[k] for x in bs])
			out[era][k] = [round(v, 4), round(float(np.percentile(arr, 2.5)), 4), round(float(np.percentile(arr, 97.5)), 4)]
		print(era, json.dumps(out[era], indent=0), flush=True)
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / "results" / "a2_price.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
