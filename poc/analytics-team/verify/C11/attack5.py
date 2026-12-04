"""C11 build adversary, part 5: power of the frozen pass rule under the 2026-like fixed per-batter zone (attack.py 'abs'),
using the builder's own power functions (pocs/C11/dev.py), development seasons 2024 and 2025 only.
Run from the worktree root: taskset -c 0 python3 poc/analytics-team/verify/C11/attack5.py"""
import json, sys
sys.path.insert(0, "poc/analytics-team/pocs/C11")
sys.path.insert(0, "poc/analytics-team/verify/C11")
import zone, dev
from attack import season_frames
tks, allG = season_frames("abs")
R = {}
for s in (2024, 2025):
    G = allG[allG.season == s].reset_index(drop=True)
    tk = tks[s][0]
    a, b = zone.test_a(G, "th"), zone.test_b(tk, G, "th")
    da = zone.cov_pairs(G, "th")
    t = zone.late_calls(tk, G, "th")
    alt = zone.ALT["th"]
    for c, cols in (("l_lg", []), ("l_car", ["prior"]), ("l_alt", alt), ("l_full", alt + ["early"])):
        t[c] = zone.crossfit_ll(t, cols)
    g = t.groupby("game_pk")[["l_lg", "l_car", "l_alt", "l_full"]].sum()
    g["n"] = t.groupby("game_pk").size()
    g = g.reset_index()
    R[s] = {"power_a": dev.power_a(da, a["boot_sd"]), "power_b": dev.power_b(g, b["boot_sd"]),
            "power_pass": dev.power_joint(da, g, a["boot_sd"], b["boot_sd"])}
    print(s, json.dumps(R[s]), flush=True)
json.dump(R, open("poc/analytics-team/verify/C11/scratch/attack5.json", "w"), indent=1)
