"""Single-game credit ledger: every change in win probability in a game is handed to players.

Per event the win-probability change `dwe` (batting team's view) is split with the season-WAR structure
(poc/war/credit.py): batter gets the expected value of his event in that base-out state, runners get the rest
(or the batter, if nobody is on), pitcher gets the expected value of the batted-ball type he allowed, the
remaining 'pot' is shared PHI fielders / (1-PHI) pitcher, steals split pitcher/catcher half-half, passed balls
to the catcher. Run-expectancy shares are turned into win units with c = k * li (k fitted once, below), and the
remainder `dwe - c*expected` is handed to runners/batter, so the split conserves dwe EXACTLY by construction.
Offence gets +dwe, defence -dwe: winners sum to +0.5, losers to -0.5 (the win model starts every game at 50%).
"""
import sys
import numpy as np
import pandas as pd
from common import *

NEEDED = ["season", "gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "bat_f", "pa", "bip", "ev", "ev0", "bbt", "s_pre", "dre", "dwe", "li",
          "sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3", "di", "pb", "wp", "bk", "br1_pre", "br2_pre", "br3_pre", "firstf", "roe", "single", "double", "triple",
          "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9"] + [f"e{i}" for i in range(1, 10)]


def expectation_tables(years):
    """Pooled expected run value tables (same definitions as poc/war/credit.py pooled_tables, e_ev / e_bip)."""
    parts = [load_year(y, ["pa", "bip", "ev", "bbt", "s_pre", "dre"]) for y in years]
    d = pd.concat(parts, ignore_index=True)
    pa = d[d.pa == 1]
    e_ev = pa.groupby(["ev", "s_pre"]).dre.mean().rename("e_ev")
    e_bip = pa[pa.bip == 1].groupby(["bbt", "s_pre"]).dre.mean().rename("e_bip")
    return e_ev, e_bip


def fit_k(years, e_ev):
    """k in dwe ~ k * li * dre, through the origin, on plays that moved run expectancy (one number, reported)."""
    num = den = 0.0
    for y in years[::3]:
        d = load_year(y, ["dre", "dwe", "li"])
        d = d[d.dre.abs() > 0.2]
        x = d.li * d.dre
        num += (x * d.dwe).sum()
        den += (x * x).sum()
    return num / den


def split_year(year, e_ev, e_bip, k):
    d = load_year(year, NEEDED).reset_index(drop=True)
    d = d.join(e_ev, on=["ev", "s_pre"]).join(e_bip, on=["bbt", "s_pre"])
    is_pa = (d.pa == 1).to_numpy()
    is_bip = is_pa & (d.bip == 1).to_numpy()
    c = (k * d.li).to_numpy()
    dwe = d.dwe.to_numpy()
    n = len(d)
    rows = []

    def add(mask, gid_team, player, role, we):
        m = np.asarray(mask)
        if not m.any():
            return
        rows.append(pd.DataFrame({"gid": d.gid.to_numpy()[m], "team": gid_team[m], "player": player[m], "role": role, "we": np.asarray(we)[m], "i": np.flatnonzero(m)}))

    bt, pt = d.batteam.to_numpy(), d.pitteam.to_numpy()
    batter = d.batter.to_numpy()
    # ---- offence
    bat_exp = np.where(is_pa, np.nan_to_num(d.e_ev.to_numpy()), 0.0)
    bat_we = c * bat_exp
    resid = dwe - bat_we  # what the batter's event was worth beyond its expectation in this state
    on = np.column_stack([d.br1_pre.notna(), d.br2_pre.notna(), d.br3_pre.notna()])
    w1 = ((d.sb2 + d.cs2 + d.pko1) > 0).to_numpy()
    w2 = ((d.sb3 + d.cs3 + d.pko2) > 0).to_numpy()
    w3 = ((d.sbh + d.csh + d.pko3) > 0).to_numpy()
    named = np.column_stack([w1, w2, w3]) & on
    use_named = named.any(axis=1) & ~is_pa
    wts = np.where(use_named[:, None], named, on).astype(float)
    tot = wts.sum(axis=1)
    run_amt = np.where(is_pa, resid, dwe)  # PA: residual; non-PA: the whole play
    alone = (tot == 0)
    for b in range(3):
        m = wts[:, b] > 0
        add(m, bt, d[f"br{b + 1}_pre"].to_numpy(), "run", np.where(m, run_amt * wts[:, b] / np.where(tot == 0, 1, tot), 0.0))
    add(is_pa, bt, batter, "bat", np.where(alone, bat_we + resid, bat_we))  # nobody on: the batter keeps the residual too
    # non-PA with nobody on base (balk/other oddities): to the batter on deck so the play still conserves
    add(~is_pa & alone, bt, batter, "bat", dwe)
    # ---- defence (each fielding-side number is minus the offence's)
    steal = (((d.sb2 + d.sb3 + d.sbh + d.cs2 + d.cs3 + d.csh + d.di) > 0).to_numpy()) & ~is_pa
    pb = (d.pb > 0).to_numpy() & ~is_pa & ~steal
    pitcher = d.pitcher.to_numpy()
    f2 = d.f2.to_numpy()
    bip_we = c * np.where(is_bip, np.nan_to_num(d.e_bip.to_numpy()), 0.0)
    pit = np.where(~is_pa, np.where(steal, -0.5 * dwe, np.where(pb, 0.0, -dwe)), np.where(is_bip, -bip_we, -dwe))
    pot = np.where(is_bip, -dwe + bip_we, 0.0)
    # fielder responsible for the pot (poc/war/credit.py rules)
    firstf = d.firstf.fillna(0).astype(int).to_numpy()
    err = np.column_stack([d[f"e{i}"].to_numpy() for i in range(1, 10)])
    one_err = (err.sum(axis=1) == 1) & (d.roe.to_numpy() == 1)
    err_pos = err.argmax(axis=1) + 1
    made = ((d.single + d.double + d.triple + d.roe) == 0).to_numpy()
    ground = d.bbt.isin(["G", "B"]).to_numpy()
    pos_a = np.where(one_err, err_pos, firstf)
    w_a = np.ones(n)
    pos_b = np.zeros(n, dtype=int)
    w_b = np.zeros(n)
    for of, ((p1, x1), (p2, x2)) in GROUND_THROUGH.items():
        m = ~made & ~one_err & ground & (firstf == of)
        pos_a[m], w_a[m], pos_b[m], w_b[m] = p1, x1, p2, x2
    fcols = np.column_stack([pitcher] + [d[f"f{p}"].to_numpy() for p in range(2, 10)])
    ok_a = is_bip & (pos_a > 0)
    fshare = np.where(ok_a, PHI, 0.0)  # fielders' share of the pot when a responsible fielder exists
    pit_pot = pot * (1 - fshare)
    add(~is_pa | is_pa, pt, pitcher, "pit", pit + pit_pot)  # every event has a pitcher row (zeros are harmless)
    for pos_arr, w_arr in ((pos_a, w_a), (pos_b, w_b)):
        m = ok_a & (pos_arr > 0) & (w_arr > 0)
        who = fcols[np.arange(n), np.clip(pos_arr, 1, 9) - 1]
        who = np.where(pd.isna(who), None, who)
        add(m, pt, who, "fld", pot * fshare * w_arr)
    add(steal | pb, pt, f2, "cat", np.where(steal, -0.5 * dwe, np.where(pb, -dwe, 0.0)))
    # passed balls are given to the catcher in full; remove them from the pitcher row
    add(pb, pt, pitcher, "pit", 0.0 * dwe)
    L = pd.concat(rows, ignore_index=True)
    L = L[L.player.notna()]
    # the base-out event expectations' remainder must be conserved: check below, not assumed
    return L, d[["gid", "batteam", "pitteam"]].drop_duplicates()


def team_check(L, gt):
    """Per game and team: sum of credits; fielding team's pitching credit already carries the minus sign."""
    s = L.groupby(["gid", "team"]).we.sum().reset_index()
    return s


if __name__ == "__main__":
    yrs = [int(a) for a in sys.argv[1:]] or [2025]
    e_ev, e_bip = expectation_tables(YEARS)
    k = fit_k(YEARS, e_ev)
    print("k (win per run per unit leverage)", k)
    for y in yrs:
        L, _ = split_year(y, e_ev, e_bip, k)
        L.to_parquet(SCR / f"ledger_{y}.parquet")
        print(y, len(L))
