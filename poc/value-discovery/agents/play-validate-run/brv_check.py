"""Side check: does our runner advancement leftover (advance.py's L summed per runner-season, as runner) and the
prior study's runner-presence credit line up with Baseball Savant's own extra-bases-taken run value
(runner_runs_XB)? Savant's figure is another allocation model (Statcast-based, with throws and fielder
positions), not a physical measure, so this is agreement between two models, not validation. 2016-2025, no 2020."""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import advance  # noqa: E402
import lib  # noqa: E402

d = lib.load(cols=["gid", "date", "season", "batter", "single", "double", "triple", "hr", "roe", "fly", "db", "d1", "d2", "d3", "outs_pre", "nerr",
	"br1_pre", "br2_pre", "br3_pre", "dre", "s_pre", "loc", "hittype", "firstf", "f7", "f8", "f9"])
o = advance.opportunities(d[d.season != 2020])
del d
r = o.groupby(["runner", "season"]).agg(n=("L", "size"), L=("L", "sum"))
b = lib.savant_board("brv")
b = b.assign(xb=pd.to_numeric(b.runner_runs_XB, errors="coerce"), nxb=pd.to_numeric(b.N_runner_moved_XB, errors="coerce"))
b = b.groupby(["pid", "season"])[["xb", "nxb"]].sum()  # traded players: per-team rows summed only to match our per-season L (no team-level use here)
j = r.join(b.rename_axis(["runner", "season"]), how="inner")
j = j[j.n >= 20]
pr = pd.read_parquet(lib.WAR / "presence.parquet")
pr = pr[pr.season >= 2016].groupby(["player", "season"])[["p_adv", "opp"]].sum().rename_axis(["runner", "season"])
jj = j.join(pr, how="inner")
sp = lib.speed().drop_duplicates(["pid", "season"]).set_index(["pid", "season"]).spd.rename_axis(["runner", "season"])
jj = jj.join(sp, how="left")
out = {"n": int(len(j)), "corr_L_season_vs_savant_xb": lib.wcorr(j.L, j.xb), "corr_L_per_opp_vs_savant_xb_per_opp": lib.wcorr(j.L / j.n, j.xb / j.nxb.replace(0, np.nan), j.n),
	"n_presence": int(len(jj)), "corr_presence_vs_savant_xb": lib.wcorr(jj.p_adv, jj.xb), "corr_savant_xb_per_opp_vs_speed": lib.wcorr(jj.xb / jj.nxb.replace(0, np.nan), jj.spd, jj.nxb)}
(lib.HERE / "results" / "brv_check.json").write_text(json.dumps(out, indent=1))
print(out)
