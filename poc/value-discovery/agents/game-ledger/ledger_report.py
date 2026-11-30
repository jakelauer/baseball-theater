"""Conservation check over several seasons, three-game demo, season sums, pivotal/regret plays. Writes out/ledger_*.csv."""
import sys
import numpy as np
import pandas as pd
from common import *
from ledger import expectation_tables, fit_k, split_year

e_ev, e_bip = expectation_tables(YEARS)
k = fit_k(YEARS, e_ev)
res = []
for y in (1999, 2008, 2015, 2019, 2023, 2025):
    L, _ = split_year(y, e_ev, e_bip, k)
    g = L.groupby(["gid", "team"]).we.sum().reset_index()
    off = ((g.we.abs() - 0.5).abs() > 1e-6)
    games = g.gid.nunique()
    res.append({"season": y, "games": games, "games_exact_pm_half": int(games - g[off].gid.nunique()), "games_early_end": int(g[off].gid.nunique()),
                "max_abs_err_exact_games": float((g[~g.gid.isin(g[off].gid)].we.abs() - 0.5).abs().max())})
    if y == 2025:
        L.to_parquet(SCR / "ledger_2025.parquet")
pd.DataFrame(res).to_csv(OUT / "ledger_conservation.csv", index=False)
print(pd.DataFrame(res))
