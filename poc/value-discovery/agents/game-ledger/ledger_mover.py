"""Player-level test for the ledger's shares: does a player's per-opportunity credit by role travel with him to a new team (movers) about as well as it persists for
stayers? Uses the ledger centred by role x home/away. 2021-2025 (the window the ledger is rebuilt for here); pairs touching no 2020.
Assumption stated: it needs the player to perform similarly in both seasons, so it rewards stable components (see COMMON.md)."""
import numpy as np
import pandas as pd
from common import *
from ledger import expectation_tables, fit_k, split_year
rng = np.random.default_rng(3)
e_ev, e_bip = expectation_tables(YEARS)
k = fit_k(YEARS, e_ev)
fr = []
for y in range(2021, 2026):
    L, _ = split_year(y, e_ev, e_bip, k)
    L["home"] = L.team == L.gid.str[:3]
    L["c"] = L.we - L.groupby(["role", "home"]).we.transform("mean")
    team = L.groupby(["player", "team"]).size().reset_index(name="n").sort_values("n").drop_duplicates("player", keep="last").set_index("player").team
    g = L.groupby(["player", "role"]).agg(c=("c", "sum"), n=("c", "size")).reset_index()
    g["team"] = g.player.map(team)
    g["season"] = y
    fr.append(g)
F = pd.concat(fr)
nx = F.copy()
nx["season"] -= 1
M = F.merge(nx, on=["player", "role", "season"], suffixes=("", "_n"))
M["moved"] = M.team != M.team_n
M["rate"], M["rate_n"] = M.c / M.n, M.c_n / M.n_n
minn = {"bat": 250, "run": 80, "pit": 250, "fld": 150, "cat": 40}
rows = []
for role, mn in minn.items():
    for lab, moved in (("movers", True), ("stayers", False)):
        h = M[(M.role == role) & (M.n >= mn) & (M.n_n >= mn) & (M.moved == moved)]
        if len(h) < 25:
            rows.append({"role": role, "group": lab, "n": len(h)})
            continue
        r = np.corrcoef(h.rate, h.rate_n)[0, 1]
        bs = [np.corrcoef(h.rate.to_numpy()[i], h.rate_n.to_numpy()[i])[0, 1] for i in (rng.integers(0, len(h), len(h)) for _ in range(400))]
        rows.append({"role": role, "group": lab, "n": len(h), "r": r, "lo": np.percentile(bs, 2.5), "hi": np.percentile(bs, 97.5)})
R = pd.DataFrame(rows).round(3)
R.to_csv(OUT / "ledger_mover_test.csv", index=False)
print(R.to_string())
