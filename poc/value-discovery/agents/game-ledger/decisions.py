"""Manager (team) decisions graded ex ante: sacrifice bunts, steal attempts, intentional walks, pinch hitters, starter left in for a 3rd+ time through the order.
Each decision's gain = expected value (runs, deciding team's view) of what was done minus the default alternative, at the moment of decision, from league
tables fitted on 1998-2014 and prior-season player quality. NEVER uses the realised outcome of the decision itself.
Output: scratch/decisions.parquet (one row per decision).  Run: python3 decisions.py"""
import numpy as np
import pandas as pd
from common import *
from priors import load_frame, quality_maps, build_player_tables, prior_year

TRAIN = list(range(1999, 2015))
ALL = [y for y in range(1999, 2026)]
B = pd.read_parquet(SCR / "bat_prior.parquet")
P = pd.read_parquet(SCR / "pit_prior.parquet")


def add_lw(d):
    pa = d.pa == 1
    m = d[pa].groupby("ev0").dre.mean()
    d["lw"] = np.where(pa, d.ev0.map(m).fillna(0.0), 0.0)
    return d


def lead_base(d):
    """Lead flagged steal base (2,3,4=home) and the runner's id for steal events (non-PA)."""
    s2 = (d.sb2 + d.cs2) > 0
    s3 = (d.sb3 + d.cs3) > 0
    sh = (d.sbh + d.csh) > 0
    lead = np.where(sh, 4, np.where(s3, 3, np.where(s2, 2, 0)))
    runner = np.where(sh, d.br3_pre, np.where(s3, d.br2_pre, np.where(s2, d.br1_pre, None)))
    success = ((d.sb2 + d.sb3 + d.sbh) > 0)
    return lead, runner, success


def fit_tables():
    acc = {k: [] for k in ("pa", "bunt", "ibb", "sb", "cs", "plat", "tto", "rel")}
    for y in TRAIN:
        d = add_lw(load_frame(y))
        bq, pq, cm = quality_maps(y, B, P)
        pa = d[d.pa == 1]
        acc["pa"].append(pa.groupby("s_pre").dre.agg(["sum", "count"]))
        bn = pa[pa.bunt == 1]
        acc["bunt"].append(bn.groupby(bn.s_pre.astype(int) * 10 + (bn.bat_f == 1)).dre.agg(["sum", "count"]))
        ib = pa[pa.iw == 1]
        acc["ibb"].append(ib.groupby("s_pre").dre.agg(["sum", "count"]))
        st = d[(d.pa == 0)]
        lead, runner, succ = lead_base(st)
        k = pd.DataFrame({"s": st.s_pre.to_numpy(), "lead": lead, "succ": succ.to_numpy(), "dre": st.dre.to_numpy()})
        k = k[k.lead > 0]
        acc["sb"].append(k[k.succ].groupby(["s", "lead"]).dre.agg(["sum", "count"]))
        acc["cs"].append(k[~k.succ].groupby(["s", "lead"]).dre.agg(["sum", "count"]))
        same = (pa.bathand == pa.pithand)
        acc["plat"].append(pa.groupby(same.rename("same")).lw.agg(["sum", "count"]))
        # tto effect and reliever baseline on batter-quality-adjusted lw
        qb = pa.batter.map(bq).fillna(pa.bat_f.eq(1).map({True: cm["bm_pit"], False: cm["bm_pos"]}))
        adj = pa.lw - (qb - qb.mean())
        s = pa[pa.starter]
        acc["tto"].append(adj[pa.starter].groupby(s.tto.clip(upper=4)).agg(["sum", "count"]))
        acc["rel"].append(pd.DataFrame({"sum": [adj[~pa.starter].sum()], "count": [(~pa.starter).sum()]}))
    out = {}
    for k, v in acc.items():
        g = pd.concat(v).groupby(level=list(range(v[0].index.nlevels)) if v[0].index.nlevels > 1 else 0).sum()
        out[k] = g
    pa_t = out["pa"]
    E_pa = (pa_t["sum"] / pa_t["count"])
    t = {"E_pa": E_pa, "E_bunt": (out["bunt"]["sum"] / out["bunt"]["count"]).where(out["bunt"]["count"] >= 20), "n_bunt": out["bunt"]["count"],
         "E_ibb": (out["ibb"]["sum"] / out["ibb"]["count"]).where(out["ibb"]["count"] >= 15),
         "dS": (out["sb"]["sum"] / out["sb"]["count"]).where(out["sb"]["count"] >= 15), "dC": (out["cs"]["sum"] / out["cs"]["count"]).where(out["cs"]["count"] >= 15)}
    t["plat_same_minus_opp"] = float(out["plat"].loc[True, "sum"] / out["plat"].loc[True, "count"] - out["plat"].loc[False, "sum"] / out["plat"].loc[False, "count"])
    tt = out["tto"]
    t["e_tto"] = tt["sum"] / tt["count"]
    t["r_rel"] = float(out["rel"]["sum"].sum() / out["rel"]["count"].sum())
    allsb = (out["sb"]["sum"].sum() + 0.0) / out["sb"]["count"].sum()
    t["dS_all"] = float(out["sb"]["sum"].sum() / out["sb"]["count"].sum())
    t["dC_all"] = float(out["cs"]["sum"].sum() / out["cs"]["count"].sum())
    t["p_all"] = float(out["sb"]["count"].sum() / (out["sb"]["count"].sum() + out["cs"]["count"].sum()))
    return t


def sb_prior(y):
    """Runner steal success prior from the previous season (attempts, successes)."""
    py = prior_year(y)
    d = load_year(py, ["sb2", "sb3", "sbh", "cs2", "cs3", "csh", "br1_pre", "br2_pre", "br3_pre", "pa"])
    st = d[d.pa == 0]
    lead, runner, succ = lead_base(st)
    k = pd.DataFrame({"r": runner, "succ": succ.to_numpy(), "lead": lead})
    k = k[(k.lead > 0) & k.r.notna()]
    return k.groupby("r").succ.agg(["sum", "count"])


def decisions_year(y, t):
    d = add_lw(load_frame(y))
    bq, pq, cm = quality_maps(y, B, P)
    qmean_b = (B[B.season == prior_year(y)].s.sum() / B[B.season == prior_year(y)].n.sum())
    sbp = sb_prior(y)
    pa = d[d.pa == 1].copy()
    pa["qb"] = pa.batter.map(bq).fillna(pa.bat_f.eq(1).map({True: cm["bm_pit"], False: cm["bm_pos"]}))
    pa["qp"] = pa.pitcher.map(pq).fillna(pa.starter.map({True: cm["pm_st"], False: cm["pm_rl"]}))
    # games ordered per team for odd/even splits
    gi = pd.concat([d[["gid", "batteam"]].rename(columns={"batteam": "team"}), d[["gid", "pitteam"]].rename(columns={"pitteam": "team"})]).drop_duplicates()
    gi["g_idx"] = gi.groupby("team").gid.rank(method="first").astype(int)
    gi = gi.set_index(["gid", "team"]).g_idx
    rows = []
    E_pa = pa.s_pre.map(t["E_pa"])
    base_alt = E_pa + (pa.qb - qmean_b) + (pa.qp - pa.starter.map({True: cm["pm_st"], False: cm["pm_rl"]}))  # state mean shifted by this batter and this pitcher (vs role mean)
    # 1) sacrifice bunts (offence decides): bunt-in-play PAs
    m = pa.bunt == 1
    eb = (pa.s_pre.astype(int) * 10 + (pa.bat_f == 1)).map(t["E_bunt"])
    alt = pa.s_pre.map(t["E_pa"]) + (pa.qb - qmean_b)
    g = pd.DataFrame({"season": y, "gid": pa.gid, "team": pa.batteam, "kind": "bunt", "gain": eb - alt, "who": pa.batter, "inning": pa.inning, "s": pa.s_pre, "bat_f": pa.bat_f})[m & eb.notna()]
    rows.append(g)
    # 2) intentional walks (defence decides): gain = alternative - ibb value, from the offence view
    m = pa.iw == 1
    ei = pa.s_pre.map(t["E_ibb"])
    g = pd.DataFrame({"season": y, "gid": pa.gid, "team": pa.pitteam, "kind": "ibb", "gain": base_alt - ei, "who": pa.batter, "inning": pa.inning, "s": pa.s_pre, "bat_f": pa.bat_f})[m & ei.notna()]
    rows.append(g)
    # 3) steal attempts (offence decides)
    st = d[d.pa == 0]
    lead, runner, succ = lead_base(st)
    k = pd.DataFrame({"gid": st.gid.to_numpy(), "team": st.batteam.to_numpy(), "s": st.s_pre.to_numpy(), "lead": lead, "r": runner, "inning": st.inning.to_numpy()})
    k = k[k.lead > 0].copy()
    k = k[k.r.notna()]
    cnt = sbp.reindex(k.r)
    p = ((cnt["sum"].fillna(0).to_numpy() + 30 * t["p_all"]) / (cnt["count"].fillna(0).to_numpy() + 30))
    idx = pd.MultiIndex.from_arrays([k.s, k.lead])
    dS = t["dS"].reindex(idx).to_numpy()
    dC = t["dC"].reindex(idx).to_numpy()
    dS = np.where(np.isnan(dS), t["dS_all"], dS)
    dC = np.where(np.isnan(dC), t["dC_all"], dC)
    league = t["p_all"] * dS + (1 - t["p_all"]) * dC
    gains = p * dS + (1 - p) * dC
    rows.append(pd.DataFrame({"season": y, "gid": k.gid.to_numpy(), "team": k.team.to_numpy(), "kind": "steal", "gain": gains, "who": k.r.to_numpy(), "inning": k.inning.to_numpy(), "s": k.s.to_numpy(), "bat_f": 0, "league_gain": league}))
    # 4) pinch hitters (offence decides): PH vs the man he replaced in that lineup slot
    pa = pa.sort_values(["gid", "batteam", "lp"], kind="stable") if False else pa
    pa["order"] = np.arange(len(pa))
    ph = pa[pa.bat_f == 11].copy()
    prev = pa[(pa.bat_f != 11)].groupby(["gid", "batteam", "lp"]).agg(prev_b=("batter", "last"), prev_qb=("qb", "last"), prev_hand=("bathand", "last"), prev_last=("order", "last"))
    ph = ph.join(prev, on=["gid", "batteam", "lp"])
    ph = ph[ph.prev_b.notna() & (ph.prev_last < ph.order)]
    pl = t["plat_same_minus_opp"] / 2
    adj_ph = np.where(ph.bathand == ph.pithand, pl, -pl)
    adj_prev = np.where(ph.prev_hand == ph.pithand, pl, -pl)
    gph = (ph.prev_qb + adj_prev) - (ph.qb + adj_ph)  # lower lw = better... but lw is run value per PA to the OFFENCE: higher is better
    gph = (ph.qb + adj_ph) - (ph.prev_qb + adj_prev)
    rows.append(pd.DataFrame({"season": y, "gid": ph.gid, "team": ph.batteam, "kind": np.where(ph.prev_qb < -0.01, "ph_for_weak", "ph_for_regular"), "gain": gph, "who": ph.batter, "inning": ph.inning, "s": ph.s_pre, "bat_f": ph.bat_f}))
    # 5) starter left in for 3rd+ time through the order (defence decides): runs saved by the reliever alternative minus the starter's expected
    ss = pa[pa.starter & (pa.tto >= 3)].copy()
    ebar = float((t["e_tto"].clip(upper=None)).mean())
    etto = ss.tto.clip(upper=4).map(t["e_tto"])
    stay = ss.qp + etto - (t["e_tto"].loc[1:2].mean() * 0 + float(((t["e_tto"] * 1.0).mean())))  # absolute-scale expected lw allowed per PA if he stays
    alt_rel = t["r_rel"]
    gl = -(stay - alt_rel)  # positive = staying is better (lw allowed lower). lw is run value to OFFENCE, so lower is better for defence
    rows.append(pd.DataFrame({"season": y, "gid": ss.gid, "team": ss.pitteam, "kind": "leave_in", "gain": gl, "who": ss.pitcher, "inning": ss.inning, "s": ss.s_pre, "bat_f": ss.bat_f, "tto": ss.tto}))
    R = pd.concat(rows, ignore_index=True)
    R["g_idx"] = [gi.get((a, b), np.nan) for a, b in zip(R.gid, R.team)] if len(R) < 0 else pd.MultiIndex.from_arrays([R.gid, R.team]).map(gi.to_dict())
    return R


if __name__ == "__main__":
    t = fit_tables()
    import pickle
    pickle.dump(t, open(SCR / "tables.pkl", "wb"))
    print({k: (v if np.isscalar(v) else v.shape) for k, v in t.items()})
    print("e_tto", t["e_tto"].round(4).to_dict(), "r_rel", round(t["r_rel"], 4), "plat", round(t["plat_same_minus_opp"], 4), "p_all", round(t["p_all"], 3))
    allr = []
    for y in ALL:
        R = decisions_year(y, t)
        allr.append(R)
        print(y, R.kind.value_counts().to_dict())
    pd.concat(allr, ignore_index=True).to_parquet(SCR / "decisions.parquet")
