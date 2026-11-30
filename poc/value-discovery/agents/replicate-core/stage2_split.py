"""Stage 2 (clean-room replication): the other-half test.

Run from the worktree root:  python3 poc/value-discovery/agents/replicate-core/stage2_split.py

For each random split of a season's games into halves A and B (stratified by home team, seeded):
player rates from A x playing time in B, summed by team, as linear "pieces" for a grid of ballasts.
Writes scratch/split_pieces.npz. Stage 3 fits calibration on 1998-2014 and scores 2015-2025.
Also prints the full-season conservation check for the "ours" version.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

D = Path("poc/value-discovery/agents/replicate-core/scratch")
YEARS = list(range(1998, 2026))
N_SPLITS = 6
SEED = 20261130
KB = [0, 25, 50, 100, 150, 200, 300, 450, 700, 1000]          # ballast, plate appearances
KP = [0, 25, 50, 100, 150, 200, 300, 450, 700, 1000]          # ballast, batters faced
KF = [0, 200, 500, 1000, 2000, 4000, 8000, 16000]             # ballast, balls in play while on the field / batters caught
REPL_WINS = 0.206 * 162   # a .294 team against a .500 team, wins per team-season [memory: both sites' convention]
POS_SHARE = 0.57          # share of replacement wins given to position players [memory: FanGraphs 57/43]

PG_COLS = ["gid", "team", "player", "pa", "pa_pos", "bat_val", "bat_base", "run_val", "bf", "pit_base", "pit_fip", "pit_fipbip",
           "bip", "pit_type", "pit_pot", "pit_misc", "pit_np", "cat_val", "cat_bf", "outs", "runs_chg", "fld_raw", "fld_opp", "pit_dre"]


def baseruns(t, m):
    """BaseRuns [memory: Smyth]. m scales the advancement term so the league total matches real runs."""
    a = t.H + t.BB + t.HBP - t.HR
    b = m * (1.4 * t.TB - 0.6 * t.H - 3 * t.HR + 0.1 * (t.BB + t.HBP))
    c = t.AB - t.H
    return a * b / (b + c) + t.HR


def fit_m(t, runs):
    lo, hi = 0.5, 2.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if baseruns(t, mid).sum() < runs:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def load_year(y):
    pg = pd.read_parquet(D / f"pg_{y}.parquet")
    for c in PG_COLS:
        if c not in pg:
            pg[c] = 0.0
    pg = pg[PG_COLS].copy()
    tg = pd.read_parquet(D / f"tg_{y}.parquet")
    # ---- centre every piece on the league (so league totals are zero) and turn to defence-positive ----
    tot = pg.drop(columns=["gid", "team", "player"]).sum()
    pg["off"] = pg.bat_val - pg.bat_base + pg.run_val - tot.run_val / tot.pa * pg.pa
    pg["brun"] = pg.run_val - tot.run_val / tot.pa * pg.pa
    raw = pg.pit_fip + pg.pit_type + pg.pit_misc + pg.pit_np - pg.pit_base
    pg["pfix"] = -(raw - raw.sum() / tot.bf * pg.bf)
    pg["ppot"] = -pg.pit_pot
    raw = pg.pit_fip + pg.pit_fipbip - pg.pit_base
    pg["pF"] = -(raw - raw.sum() / tot.bf * pg.bf)
    # Runs-allowed pitcher: league runs per out x his outs, shifted for the batters he faced, minus runs charged.
    raw = tot.runs_chg / tot.outs * pg.outs + (pg.pit_base - tot.pit_base / tot.bf * pg.bf) - pg.runs_chg
    pg["pB"] = raw - raw.sum() / tot.bf * pg.bf
    raw = pg.pit_dre - pg.pit_base  # alternative runs-allowed pitcher: RE24 while pitching
    pg["pBre"] = -(raw - raw.sum() / tot.bf * pg.bf)
    pg["cval"] = -(pg.cat_val - tot.cat_val / tot.cat_bf * pg.cat_bf)
    pg["fraw"] = pg.fld_raw
    rpg = tg.R_o.sum() / (len(tg) / 2)             # runs per game, both teams
    rpw = 2 * rpg / rpg ** 0.287                   # runs per win implied by PythagenPat at the league average
    n_team = tg.team.nunique()
    pg["repl_b"] = REPL_WINS * POS_SHARE * rpw / (tot.pa_pos / n_team) * pg.pa_pos
    pg["repl_p"] = REPL_WINS * (1 - POS_SHARE) * rpw / (tot.bf / n_team) * pg.bf
    full = tg.groupby("team")[["AB_o", "H_o", "TB_o", "HR_o", "BB_o", "HBP_o"]].sum()
    full.columns = [c[:-2] for c in full.columns]
    m = fit_m(full, tg.R_o.sum())
    return pg, tg, rpw, m, float(tg.R_o.sum() / tg.PA_o.sum())


def park_factors(alltg, tg, y, in_a):
    """Run factor per game of season y, without using the scored half's games.

    Window: seasons y-1 and y+1 in full plus this season's half-A games. For a (site, home team):
    runs per game there over runs per game in that team's road games, corrected for the home park
    being missing from its road games (30 parks), then regressed to 1 with weight G/(G+100).
    """
    nb = alltg[(alltg.year == y - 1) | (alltg.year == y + 1)]
    w = pd.concat([nb, tg[in_a][nb.columns]])
    w = w.assign(rt=w.R_o + w.R_d)
    hm = w[w.home].groupby(["site", "team"]).agg(hr=("rt", "sum"), hg=("rt", "count"))
    rd = w[~w.home].groupby("team").agg(rr=("rt", "sum"), rg=("rt", "count"))
    g = tg[tg.home][["gid", "site", "team"]].join(hm, on=["site", "team"]).join(rd, on="team").fillna(0.0)
    ok = (g.hg > 0) & (g.rg > 0) & (g.rr > 0)
    raw = np.where(ok, (g.hr / g.hg.clip(lower=1)) / (g.rr.clip(lower=1) / g.rg.clip(lower=1)), 1.0)
    f = raw * 30 / (29 + raw)
    f = 1 + (f - 1) * g.hg.values / (g.hg.values + 100)
    return dict(zip(g.gid.values, f))


SUMC = ["pa", "pa_pos", "bf", "bip", "fld_opp", "cat_bf", "off", "brun", "pfix", "ppot", "pF", "pB", "pBre", "cval", "fraw", "repl_b", "repl_p",
        "park_b", "park_p"]
PIECES = ["off", "brun", "repl_b", "pfix", "ppot", "pF", "pB", "pBre", "pBfld", "pBcat", "repl_p", "fraw", "fpotsh", "frawsh", "cval", "park_b", "park_p"]
FAMILY = {"off": "b", "brun": "b", "repl_b": "b", "pfix": "p", "ppot": "p", "pF": "p", "pB": "p", "pBre": "p", "park_b": "b", "park_p": "p", "pBfld": "p", "pBcat": "p", "repl_p": "p",
          "fraw": "f", "fpotsh": "f", "frawsh": "f", "cval": "c"}
PT = {"b": "pa", "p": "bf", "f": "fld_opp", "c": "cat_bf"}
GRID = {"b": KB, "p": KP, "f": KF, "c": KF}


def half_pieces(pgA):
    """Per (player, team) pieces from one half, including the team-constrained ones; then summed per player."""
    a = pgA.groupby(["player", "team"], sort=False)[SUMC].sum().reset_index()
    t = a.groupby("team")[["ppot", "fraw", "cval", "fld_opp", "bip", "bf"]].sum()
    tt = a[["team"]].join(t, on="team", rsuffix="_T")
    # fielders' share pieces: ours fielder = fraw + phi * fpotsh - frawsh  (team sum = phi * team pot credit, exactly)
    a["fpotsh"] = (tt.ppot * a.fld_opp / tt.fld_opp).values
    a["frawsh"] = (tt.fraw * a.fld_opp / tt.fld_opp).values
    # runs-allowed design: take the team's fielding (and catching) back out of its pitchers
    a["pBfld"] = (tt.fraw * a.bip / tt.bip).values
    a["pBcat"] = (tt.cval * a.bf / tt.bf).values
    return a


def main():
    rng = np.random.default_rng(SEED)
    out = {k: [] for k in ["year", "team", "split", "dirn", "y", "y_park", "g"]}
    alltg = pd.concat([pd.read_parquet(D / f"tg_{y}.parquet", columns=["gid", "team", "home", "site", "year", "R_o", "R_d"]) for y in YEARS])
    arrs = {p: [] for p in PIECES}
    cons = []
    for y in YEARS:
        pg, tg, rpw, m, rpa = load_year(y)
        pg["park_b"] = 0.0
        pg["park_p"] = 0.0
        # ---- conservation, full season, "ours" ----
        a = half_pieces(pg)
        tm = a.groupby("team")[["fraw", "fpotsh", "frawsh", "ppot"]].sum()
        fld_ours = tm.fraw + 0.465 * tm.fpotsh - tm.frawsh
        pgt = pg.groupby("team")[["bat_val", "run_val", "pit_fip", "pit_type", "pit_pot", "pit_misc", "pit_np", "cat_val"]].sum()
        tgt = tg.groupby("team")[["V_o", "V_d", "LW_o", "LW_d", "POT_d", "DRE_o", "DRE_d", "R_o", "R_d"]].sum()
        off_credit = pgt.bat_val + pgt.run_val
        def_credit = pgt.pit_fip + pgt.pit_type + pgt.pit_misc + pgt.pit_np + pgt.cat_val + (1 - 0.465) * pgt.pit_pot - fld_ours
        cons.append(pd.DataFrame({"year": y, "off_drift": off_credit - tgt.V_o, "def_drift": def_credit - tgt.V_d,
                                  "fld_share_drift": fld_ours - 0.465 * tm.ppot, "V_minus_LW_o": tgt.V_o - tgt.LW_o,
                                  "V_minus_LW_d": tgt.V_d - tgt.LW_d, "pot": tgt.POT_d, "fraw": tm.fraw,
                                  "seq_gap": (tgt.R_o - tgt.R_d) - (tgt.V_o - tgt.V_d)}))
        gh = tg[tg.home][["gid", "team"]]
        for s in range(N_SPLITS):
            # deal each home team's games alternately after a random shuffle
            hmap = {}
            for _, g in gh.groupby("team"):
                ids = g.gid.values[rng.permutation(len(g))]
                off0 = rng.integers(2)
                hmap.update({gid: (i + off0) % 2 for i, gid in enumerate(ids)})
            h_pg = pg.gid.map(hmap).values
            h_tg = tg.gid.map(hmap).values
            for a_half in (0, 1):
                pf = park_factors(alltg, tg, y, h_tg == a_half)
                fg_ = pg.gid.map(pf).values - 1
                pg["park_b"] = fg_ * rpa * pg.pa.values
                pg["park_p"] = fg_ * rpa * pg.bf.values
                tg["pk_o"] = (tg.gid.map(pf).values - 1) * rpa * tg.PA_o.values
                tg["pk_d"] = (tg.gid.map(pf).values - 1) * rpa * tg.PA_d.values
                A = half_pieces(pg[h_pg == a_half])
                rate = A.groupby("player")[PIECES + ["pa", "bf", "fld_opp", "cat_bf"]].sum()
                B = pg[h_pg != a_half].groupby(["player", "team"], sort=False)[["pa", "bf", "fld_opp", "cat_bf"]].sum().reset_index()
                R = rate.reindex(B.player.values).fillna(0.0)
                tB = tg[h_tg != a_half].groupby("team").agg(g=("gid", "count"), pk_o=("pk_o", "sum"), pk_d=("pk_d", "sum"), **{c: (c + "_o", "sum") for c in ["AB", "H", "TB", "HR", "BB", "HBP"]},
                                                           **{c + "d": (c + "_d", "sum") for c in ["AB", "H", "TB", "HR", "BB", "HBP"]})
                rs = baseruns(tB, m)
                dl = tB[[c + "d" for c in ["AB", "H", "TB", "HR", "BB", "HBP"]]]
                dl.columns = ["AB", "H", "TB", "HR", "BB", "HBP"]
                ra = baseruns(dl, m)
                x = ((rs + ra) / tB.g) ** 0.287
                yv = 162 * rs ** x / (rs ** x + ra ** x)
                rsn, ran = rs - tB.pk_o, ra - tB.pk_d   # park-neutral BaseRuns
                xn = ((rsn + ran) / tB.g) ** 0.287
                ypark = 162 * rsn ** xn / (rsn ** xn + ran ** xn)
                teams = tB.index.values
                tidx = pd.Index(teams).get_indexer(B.team.values)
                scale = (162 / tB.g.values / rpw)  # runs in half B -> wins per 162
                for p in PIECES:
                    fam = FAMILY[p]
                    ptA, ptB = R[PT[fam]].values, B[PT[fam]].values
                    num = R[p].values
                    res = np.zeros((len(GRID[fam]), len(teams)))
                    for ki, k in enumerate(GRID[fam]):
                        den = ptA + k
                        pred = np.where(den > 0, num / np.where(den > 0, den, 1), 0.0) * ptB
                        res[ki] = np.bincount(tidx, weights=pred, minlength=len(teams)) * scale
                    arrs[p].append(res)
                out["year"].append(np.full(len(teams), y)); out["team"].append(teams); out["split"].append(np.full(len(teams), s))
                out["dirn"].append(np.full(len(teams), a_half)); out["y"].append(yv.values); out["y_park"].append(ypark.values); out["g"].append(tB.g.values)
        print(y, "done", flush=True)
    save = {k: np.concatenate(v) for k, v in out.items()}
    for p in PIECES:
        save["P_" + p] = np.concatenate(arrs[p], axis=1)
    np.savez_compressed(D / "split_pieces.npz", **save)
    c = pd.concat(cons)
    c.to_parquet(D / "conservation.parquet")
    summ = {"team_seasons": int(len(c)), "max_abs_off_drift": float(c.off_drift.abs().max()), "max_abs_def_drift": float(c.def_drift.abs().max()),
            "max_abs_fielder_share_drift": float(c.fld_share_drift.abs().max()),
            "sd_V_minus_LW_off": float(c.V_minus_LW_o.std()), "sd_V_minus_LW_def": float(c.V_minus_LW_d.std()),
            "sd_team_pot": float(c["pot"].std()), "sd_team_raw_fielding": float(c.fraw.std()),
            "sd_unassigned_fg_design(pot_credit_minus_raw_fielding)": float((-c["pot"] - c.fraw).std()),
            "corr_pot_credit_vs_raw_fielding": float(np.corrcoef(-c["pot"], c.fraw)[0, 1]),
            "sd_sequencing_gap(run_diff_minus_credited)": float(c.seq_gap.std())}
    Path("poc/value-discovery/agents/replicate-core/conservation.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
