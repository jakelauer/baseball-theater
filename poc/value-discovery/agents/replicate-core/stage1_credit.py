"""Stage 1 (clean-room replication): value every play of a season and book credit per player-game.

Run from the worktree root:  python3 poc/value-discovery/agents/replicate-core/stage1_credit.py [year ...]

Reads ONLY raw Retrosheet plays (regular season). Writes compact tables to scratch/:
  pg_<year>.parquet   one row per (gid, team, player): additive credit pieces
  tg_<year>.parquet   one row per (gid, team): batting line for/against, ledger totals
  lg_<year>.json      league constants (run expectancy, linear weights, baselines)

All run values are in OFFENCE terms (positive = good for the batting team). Stage 2 flips signs for defence.

Value of a play (the "sequencing-neutral" value used here):
    V = lw(event) + r,   lw(event) = season mean dRE of that event type,
                         r = dRE - season mean dRE of that event type in that base-out state.
r is the part the runners (offence) and the arms/gloves (defence) did beyond the usual for the event.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

WARDATA = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
OUT = Path("poc/value-discovery/agents/replicate-core/scratch")

FLAGS = ["pa", "single", "double", "triple", "hr", "sh", "sf", "hbp", "walk", "iw", "k", "xi", "roe", "fc", "othout", "bip",
         "wp", "pb", "bk", "oa", "di", "sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3", "ab"]
COLS = ["gid", "site", "event", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "bat_f", "bathand",
        "outs_pre", "outs_post", "br1_pre", "br2_pre", "br3_pre", "br1_post", "br2_post", "br3_post",
        "runs", "prun_b", "prun1", "prun2", "prun3", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9",
        "firstf", "hittype", "date", "gametype"] + FLAGS


def run_year(year: int) -> None:
    d = pd.read_csv(WARDATA / "retrosheet" / f"{year}plays.zip", usecols=COLS, low_memory=False)
    d = d[d.gametype == "regular"].reset_index(drop=True)
    d = d[d.outs_pre < 3].reset_index(drop=True)  # malformed rows with three outs already made
    n = len(d)

    # ---- base-out states and run expectancy -------------------------------------------------
    b1, b2, b3 = d.br1_pre.notna().values, d.br2_pre.notna().values, d.br3_pre.notna().values
    s_pre = d.outs_pre.values * 8 + b1 + 2 * b2 + 4 * b3
    p1, p2, p3 = d.br1_post.notna().values, d.br2_post.notna().values, d.br3_post.notna().values
    s_post = np.where(d.outs_post.values >= 3, 24, d.outs_post.values * 8 + p1 + 2 * p2 + 4 * p3)
    half = d.gid + "_" + d.inning.astype(str) + "_" + d.top_bot.astype(str)
    hid = pd.factorize(half)[0]
    runs = d.runs.values.astype(float)
    tot = np.bincount(hid, weights=runs)
    cum_before = pd.Series(runs).groupby(hid).cumsum().values - runs
    rest = tot[hid] - cum_before  # runs from this play to the end of the half inning
    # Leave out half innings that can end early (home side, 9th or later) when estimating RE.
    full = ~((d.top_bot.values == 1) & (d.inning.values >= 9))
    re = np.zeros(25)
    re[:24] = pd.Series(rest[full]).groupby(s_pre[full]).mean().reindex(range(24)).fillna(0).values
    dre = re[s_post] - re[s_pre] + runs

    # ---- event type ----------------------------------------------------------------------
    ev = np.full(n, "NP", dtype=object)
    pa = d.pa.values == 1
    order = [("OUT", (d.othout == 1) | (d.fc == 1) | (d.sf == 1)), ("SH", d.sh == 1), ("ROE", d.roe == 1), ("XI", d.xi == 1),
             ("K", d.k == 1), ("HBP", d.hbp == 1), ("BB", (d.walk == 1) & (d.iw == 0)), ("IBB", d.iw == 1),
             ("1B", d.single == 1), ("2B", d.double == 1), ("3B", d.triple == 1), ("HR", d.hr == 1)]
    for name, m in order:
        ev[pa & m.values] = name
    sb = (d.sb2 + d.sb3 + d.sbh).values > 0
    cs = (d.cs2 + d.cs3 + d.csh).values > 0
    pko = (d.pko1 + d.pko2 + d.pko3).values > 0
    npa = ~pa
    # Precedence for non-PA rows; the first match that applies wins (later assignments overwrite).
    for name, m in [("OTH", d.event.values != "NP"), ("OA", d.oa.values == 1), ("DI", d.di.values == 1), ("BK", d.bk.values == 1),
                    ("PB", d.pb.values == 1), ("WP", d.wp.values == 1), ("PKO", pko), ("CS", cs), ("SB", sb)]:
        ev[npa & m] = name
    d["ev"] = ev
    d["dre"] = dre
    d["s_pre"] = s_pre
    live = ev != "NP"
    d.loc[~live, "dre"] = 0.0
    lw = d[live].groupby("ev").dre.mean()
    d["lw"] = d.ev.map(lw).fillna(0.0)
    cell = d[live].groupby(["ev", "s_pre"]).dre.transform("mean")
    d["r"] = 0.0
    d.loc[live, "r"] = d.loc[live, "dre"] - cell
    d["V"] = d.lw + d.r

    # ---- balls in play: type value and the pot ----------------------------------------------
    bip = pa & ~np.isin(ev, ["K", "HBP", "BB", "IBB", "XI", "HR"])
    ht = d.hittype.fillna("U").astype(str).values
    ht = np.where(np.isin(ht, ["BG", "BP", "BL"]), "B", ht)
    d["bipf"] = bip
    d["ht"] = ht
    d["is_out"] = np.isin(ev, ["OUT", "SH"])
    type_lw = d[bip].groupby("ht").lw.mean()
    d["tlw"] = np.where(bip, d.ht.map(type_lw), 0.0)
    d["pot"] = np.where(bip, d.V - d.tlw, 0.0)

    # ---- batter classes and baselines -------------------------------------------------------
    d["pbat"] = (d.bat_f == 1).values  # a pitcher batting
    cls_mean = d[pa].groupby("pbat").lw.mean()  # mean event value per PA, by batter type
    d["base"] = np.where(pa, d.pbat.map(cls_mean), 0.0)
    bip_cls_mean = d[bip].groupby("pbat").lw.mean()  # used by the FIP-like pitcher: a ball in play at league value
    d["bipbase"] = np.where(bip, d.pbat.map(bip_cls_mean), 0.0)
    fipev = pa & np.isin(ev, ["K", "HBP", "BB", "IBB", "HR"])

    # ---- offence credit -----------------------------------------------------------------------
    pieces = []  # (gid, team, player, column, value)

    def book(mask, team, player, col, val):
        m = np.asarray(mask) & pd.notna(np.asarray(player, dtype=object))
        if m.any():
            pieces.append(pd.DataFrame({"gid": d.gid.values[m], "team": np.asarray(team)[m], "player": np.asarray(player, dtype=object)[m],
                                        "col": col, "val": np.asarray(val, dtype=float)[m]}))

    bt, ptm = d.batteam.values, d.pitteam.values
    one = np.ones(n)
    book(pa, bt, d.batter.values, "pa", one)
    book(pa & ~d.pbat.values, bt, d.batter.values, "pa_pos", one)
    book(pa, bt, d.batter.values, "bat_val", d.lw.values)
    book(pa, bt, d.batter.values, "bat_base", d.base.values)
    # r (and the whole value of a non-PA event) goes to the runners. On steals, caught stealing and
    # pickoffs, to the flagged runners; otherwise to everyone on base, equally; batter if bases empty.
    runner_cols = [d.br1_pre.values, d.br2_pre.values, d.br3_pre.values]
    flagged = [(d.sb2 + d.cs2 + d.pko1).values > 0, (d.sb3 + d.cs3 + d.pko2).values > 0, (d.sbh + d.csh + d.pko3).values > 0]
    onb = [b1, b2, b3]
    anyflag = (flagged[0] & b1) | (flagged[1] & b2) | (flagged[2] & b3)
    share = [np.where(anyflag, flagged[i] & onb[i], onb[i]).astype(float) for i in range(3)]
    nshare = share[0] + share[1] + share[2]
    runval = np.where(pa, d.r.values, d.V.values)
    runval = np.where(live, runval, 0.0)
    for i in range(3):
        book(live & (share[i] > 0), bt, runner_cols[i], "run_val", runval * share[i] / np.maximum(nshare, 1))
    book(live & (nshare == 0), bt, d.batter.values, "run_val", runval)

    # ---- defence credit -------------------------------------------------------------------------
    pit, cat = d.pitcher.values, d.f2.values
    book(pa, ptm, pit, "bf", one)
    book(pa, ptm, pit, "pit_base", d.base.values)
    book(fipev, ptm, pit, "pit_fip", d.lw.values)
    book(bip, ptm, pit, "pit_fipbip", d.bipbase.values)
    book(bip, ptm, pit, "bip", one)
    book(bip, ptm, pit, "pit_type", d.tlw.values)
    book(bip, ptm, pit, "pit_pot", d.pot.values)
    book(pa & ~bip & ~fipev, ptm, pit, "pit_misc", d.V.values)  # catcher's interference: nobody better to hold it
    # Residual on K/BB/HBP/HR rows and all of a non-PA event: pitcher/catcher by event kind.
    nonbip_val = np.where(fipev, d.r.values, np.where(npa & live, d.V.values, 0.0))
    has = (fipev | (npa & live))
    cshare = np.where(sb | cs | (d.di.values == 1), 0.5, np.where(d.pb.values == 1, 1.0, 0.0))
    cshare = np.where(pd.isna(cat), 0.0, cshare)
    book(has, ptm, pit, "pit_np", nonbip_val * (1 - cshare))
    book(has & (cshare > 0), ptm, cat, "cat_val", nonbip_val * cshare)
    book(pa, ptm, cat, "cat_bf", one)
    book(live, ptm, pit, "pit_dre", d.dre.values)  # alternative reading of "all runs allowed": RE24 while pitching
    # Runs charged (for the runs-allowed design) and outs recorded.
    outs_made = (d.outs_post - d.outs_pre).clip(lower=0).values.astype(float)
    book(outs_made > 0, ptm, pit, "outs", outs_made)
    for c in ["prun_b", "prun1", "prun2", "prun3"]:
        book(d[c].notna().values, ptm, d[c].values, "runs_chg", one)

    # ---- fielders: location-free plays made ---------------------------------------------------
    # A play made by position p = an out on a ball in play first handled by p. Expected rate by
    # batted-ball type and batter hand, league-wide this season. Runs per play = value gap between
    # a ball in play that is not an out and one that is.
    hand = d.bathand.fillna("R").astype(str).values
    key = pd.Series(ht + "_" + hand)
    runs_per_play = float(d[bip & ~d.is_out.values].lw.mean() - d[bip & d.is_out.values].lw.mean())
    firstf = d.firstf.fillna(0).values
    for p in range(3, 10):
        made = (bip & d.is_out.values & (firstf == p)).astype(float)
        exp = pd.Series(made[bip]).groupby(key[bip].values).transform("mean").values
        full_exp = np.zeros(n)
        full_exp[bip] = exp
        f = d[f"f{p}"].values
        book(bip, ptm, f, "fld_raw", (made - full_exp) * runs_per_play)  # DEFENCE-positive runs
        book(bip, ptm, f, "fld_opp", one)

    pg = pd.concat(pieces, ignore_index=True)
    pg = pg.groupby(["gid", "team", "player", "col"], sort=False).val.sum().unstack("col").fillna(0.0).reset_index()
    pg["year"] = year
    pg.to_parquet(OUT / f"pg_{year}.parquet", index=False)

    # ---- team-game table: batting lines and ledger -------------------------------------------------
    d["H"] = d.single + d.double + d.triple + d.hr
    d["TB"] = d.single + 2 * d.double + 3 * d.triple + 4 * d.hr
    d["Vlive"] = np.where(live, d.V, 0.0)
    d["lwlive"] = np.where(live, d.lw, 0.0)
    agg = dict(AB=("ab", "sum"), H=("H", "sum"), TB=("TB", "sum"), HR=("hr", "sum"), BB=("walk", "sum"), HBP=("hbp", "sum"),
               R=("runs", "sum"), PA=("pa", "sum"), V=("Vlive", "sum"), LW=("lwlive", "sum"), DRE=("dre", "sum"), POT=("pot", "sum"))
    off = d.groupby(["gid", "batteam"]).agg(**agg).reset_index().rename(columns={"batteam": "team"})
    de = d.groupby(["gid", "pitteam"]).agg(**agg).reset_index().rename(columns={"pitteam": "team"})
    tg = off.merge(de, on=["gid", "team"], suffixes=("_o", "_d"))
    tg["home"] = tg.gid.str[:3] == tg.team
    tg = tg.merge(d.groupby("gid").site.first().reset_index(), on="gid")
    tg["year"] = year
    tg["date"] = tg.gid.str[3:11].astype(int)
    tg.to_parquet(OUT / f"tg_{year}.parquet", index=False)

    lg = {"year": year, "n_plays": int(n), "re": re[:24].round(4).tolist(), "lw": lw.round(4).to_dict(),
          "type_lw": type_lw.round(4).to_dict(), "cls_mean": {str(k): float(v) for k, v in cls_mean.items()},
          "runs_per_play": runs_per_play, "runs": float(runs.sum()), "outs": float(outs_made.sum()),
          "pa": int(pa.sum()), "games": int(d.gid.nunique()),
          "sum_dre": float(d.dre.sum()), "np_pit_per_bf": float((nonbip_val * (1 - cshare))[has].sum() / pa.sum()),
          "np_cat_per_bf": float((nonbip_val * cshare)[has].sum() / pa.sum()),
          "misc_per_bf": float(d.V.values[pa & ~bip & ~fipev].sum() / pa.sum()),
          "run_val_per_pa": float(runval[live].sum() / pa.sum())}
    (OUT / f"lg_{year}.json").write_text(json.dumps(lg, indent=1))
    # Quick conservation print: offence credited vs team V, defence credited vs team V.
    o = pg.groupby("team")[["bat_val", "run_val"]].sum().sum(axis=1)
    dd = pg.groupby("team")[["pit_fip", "pit_type", "pit_pot", "pit_misc", "pit_np", "cat_val"]].sum().sum(axis=1)
    tt = tg.groupby("team")[["V_o", "V_d"]].sum()
    print(year, n, "lw", {k: round(v, 3) for k, v in lw.items()}, "max drift off/def",
          float((o - tt.V_o).abs().max()), float((dd - tt.V_d).abs().max()), flush=True)


if __name__ == "__main__":
    years = [int(a) for a in sys.argv[1:]] or list(range(1998, 2026))
    for y in years:
        run_year(y)
