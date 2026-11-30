"""adv-kcontact: numeric check of v2's batter booking on outs (own code, prior study's events parquet, all seasons).
For every PA: v2 batter-side credit (batter + runners) = lw(ev0) + dpres + adv, with adv = dre - bat_exp - dpres,
bat_exp = mean dre by (ev, state) pooled + (season, ev) offset; dpres = mean (dre - cell) by (ev, state, gdp), pooled.
Checks: (1) per play, credit + [bat_exp - lw(ev0)] == dre (exact); (2) the type gap lw(ev) - lw(ev0) over ground
outs per season (credited to nobody); (3) dpres summed over ground outs per season (does v2's double-play piece
absorb the type gap? it should sum to ~0); (4) the "situation" bat_exp - lw(ev) summed per (season, ev) (~0).
Run from the worktree root: nice -n 19 python3 -I poc/value-discovery/agents/adv-kcontact/a7_identity.py
"""
import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
EV = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events")
d = pd.concat([pd.read_parquet(EV / f"{y}.parquet", columns=["season", "pa", "ev", "ev0", "s_pre", "gdp", "dre"]) for y in range(1998, 2026)], ignore_index=True)
d = d[d.pa == 1].reset_index(drop=True)
cell = d.groupby(["ev", "s_pre"]).dre.transform("mean")
d["off"] = (d.dre - cell).groupby([d.season, d.ev]).transform("mean")
d["bat_exp"] = cell + d.off
d["dpres"] = (d.dre - cell).groupby([d.ev, d.s_pre, d.gdp]).transform("mean")
d["lw0"] = d.groupby(["season", "ev0"]).dre.transform("mean")
d["lwt"] = d.groupby(["season", "ev"]).dre.transform("mean")
d["adv"] = d.dre - d.bat_exp - d.dpres
credit = d.lw0 + d.dpres + d.adv
out = {"max |credit + (bat_exp - lw0) - dre|": float(np.abs(credit + (d.bat_exp - d.lw0) - d.dre).max())}
g = d[d.ev == "OUTG"]
n = g.groupby("season").size()
out["type gap per ground out, by season (mean, min, max)"] = [round(float(x), 4) for x in ((g.lwt - g.lw0).groupby(g.season).mean().agg(["mean", "min", "max"]))]
out["dpres per ground out, by season (mean, min, max)"] = [round(float(x), 5) for x in (g.dpres.groupby(g.season).mean().agg(["mean", "min", "max"]))]
out["situation term per (season, ev): max |mean|"] = float((d.bat_exp - d.lwt).groupby([d.season, d.ev]).mean().abs().max())
o = d[d.ev0 == "OUT"]
out["type gap summed over all OUT per season: max |sum| runs"] = float((o.lwt - o.lw0).groupby(o.season).sum().abs().max())
print(json.dumps(out, indent=1))
(HERE / "results" / "a7_identity.json").write_text(json.dumps(out, indent=1))
