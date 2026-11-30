"""adv-drain: re-run of (a) batters faced lost per extra pitch, (b) next-day / multi-day bullpen-load effects,
(c) same reliever on no rest; plus hunts for missed value: 7-14 day load, reliever disappearance,
starter's own next start, series-level accumulation, team-level design with prior-season patience.

Run from the worktree root: python3 poc/value-discovery/agents/adv-drain/nextday.py
"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "poc/value-discovery/agents/adv-drain")
from lib import S, fe, show  # noqa: E402

OUT = []


def rec(section, era, r):
    r = r.copy()
    r["section"], r["era"] = section, era
    OUT.append(r)


def era(s):
    return np.where(s <= 2014, "fit", np.where(s == 2020, "x2020", "test"))


def hitter_traits(ev):
    """Per batter-season: PA, pitches above season mean per PA (patience), lw per PA (quality).
    Returned keyed by (season+1, batter) for use as PRIOR-season traits, shrunk (patience 60 PA, quality 300 PA)."""
    p = ev[ev.pa == 1][["season", "batter", "np", "lw", "res"]].copy()
    p["batter"] = p.batter.astype(str)
    p["npc"] = p.np - p.groupby("season").np.transform("mean")
    p.loc[p.res == "IW", "npc"] = 0.0
    h = p.groupby(["season", "batter"]).agg(n=("npc", "size"), z=("npc", "sum"), q=("lw", "sum")).reset_index()
    h["pz"] = h.z / (h.n + 60)
    h["pq"] = h.q / (h.n + 300)
    h["season"] += 1
    return h.set_index(["season", "batter"])[["pz", "pq"]]


def main():
    ev = pd.read_parquet(f"{S}/ev.parquet", columns=["season", "gid", "batteam", "pitteam", "batter", "pitcher", "pa", "res", "np", "lw",
                                                      "re24", "is_st", "outs", "runs", "day"])
    ev["era"] = era(ev.season)

    # ===================== (a) batters faced lost per extra pitch, same result =====================
    print("== (a) starter: batters still faced after this PA ~ extra pitches in this PA (same result)")
    p = ev[(ev.pa == 1) & ev.is_st].copy()
    p["gp"] = p.gid.astype(str) + p.pitteam.astype(str)
    p["k"] = p.groupby("gp").cumcount()
    p["rem"] = p.groupby("gp").pa.transform("size") - p.k - 1
    p["npx"] = p.np - p.groupby(["season", "res"], observed=True).np.transform("mean")
    p["rem_c"] = p.rem - p.groupby(["season", "k"]).rem.transform("mean")
    p["cl"] = p.season.astype(str) + p.pitcher.astype(str)
    p["kb"] = np.minimum(p.k // 9, 3)
    for e in ("fit", "test"):
        q = p[p.era == e]
        r = fe(q, "rem_c", ["npx", "lw", "runs"], ["cl"], "cl", nboot=100)
        show(f"{e} all PAs", r, ["npx"]); rec("a", e, r)
        for kb in range(4):
            r = fe(q[q.kb == kb], "rem_c", ["npx", "lw", "runs"], ["cl"], "cl", nboot=50)
            show(f"{e} batters {9*kb+1}-{9*kb+9 if kb < 3 else '+'}", r, ["npx"]); rec(f"a_k{kb}", e, r)
    # unconditional on result (the full channel incl. on-base): per pitch seen, no result control
    for e in ("fit", "test"):
        q = p[p.era == e].copy()
        q["npc"] = q.np - q.groupby("season").np.transform("mean")
        r = fe(q, "rem_c", ["npc"], ["cl"], "cl", nboot=50)
        show(f"{e} NOT holding result fixed", r); rec("a_uncond", e, r)
    del p

    # ===================== team-game state =====================
    tg = pd.read_parquet(f"{S}/tg.parquet")
    pg = pd.read_parquet(f"{S}/pg.parquet")
    tg["era"] = era(tg.season)
    tg["cl"] = tg.season.astype(str) + tg.pitteam
    tg["is_home"] = (tg.home == tg.pitteam).astype(float)
    tg["win"] = (tg.rs > tg.ra).astype(float)
    tg["margin"] = tg.rs - tg.ra
    # opponent offence: its runs scored per game that season, leaving this game out
    o = tg.groupby(["season", "opp"]).ra.agg(["sum", "size"])
    j = o.reindex(pd.MultiIndex.from_arrays([tg.season, tg.opp]))
    tg["opp_q"] = (j["sum"].to_numpy() - tg.ra) / (j["size"].to_numpy() - 1)
    # park: runs per game (both teams) at home site-season leaving this game out
    gr = tg.groupby("gid").ra.sum()
    tg["gr"] = tg.gid.map(gr)
    pk = tg.drop_duplicates("gid").groupby(["season", "home"]).gr.agg(["sum", "size"])
    j = pk.reindex(pd.MultiIndex.from_arrays([tg.season, tg.home]))
    tg["park"] = (j["sum"].to_numpy() - tg.gr) / (j["size"].to_numpy() - 1)
    # today's starter quality: his RE24 per BF in other starts that season, shrunk 200 BF
    sp = pg[pg.is_st]
    a = sp.groupby(["season", "pitcher"])[["re24", "bf"]].sum()
    j = a.reindex(pd.MultiIndex.from_arrays([tg.season, tg.st_pitcher]))
    tg["st_q"] = (j.re24.to_numpy() - tg.st_re24) / (j.bf.to_numpy() - tg.st_bf + 200)
    # daily team series (DH: both games summed on the day)
    dd = tg.groupby(["pitteam", "day"]).agg(pen_np=("pen_np", "sum"), ng=("gid", "size"), extras=("extras", "max"), margin=("margin", "sum"),
                                             opp=("opp", "first"), np_all=("np_all", "sum"), st_outs=("st_outs", "sum"))
    def lag(c, k):
        return dd[c].reindex(pd.MultiIndex.from_arrays([tg.pitteam, tg.day - k])).to_numpy()
    tg["had_y"] = ~np.isnan(lag("ng", 1))
    for k in range(1, 15):
        tg[f"L{k}"] = np.nan_to_num(lag("pen_np", k))
    g1 = tg[tg.gnum == 1].set_index(["pitteam", "day"]).pen_np
    tg["L0"] = np.where(tg.gnum == 2, np.nan_to_num(g1.reindex(pd.MultiIndex.from_arrays([tg.pitteam, tg.day])).to_numpy()), 0.0)
    tg["x1"] = (tg.L0 + tg.L1) / 10
    tg["x23"] = (tg.L2 + tg.L3) / 10
    tg["x47"] = sum(tg[f"L{k}"] for k in range(4, 8)) / 10
    tg["x814"] = sum(tg[f"L{k}"] for k in range(8, 15)) / 10
    tg["games7"] = sum(np.nan_to_num(lag("ng", k)) for k in range(1, 8))
    tg["y_extras"] = np.nan_to_num(lag("extras", 1))
    tg["y_blow"] = (np.abs(np.nan_to_num(lag("margin", 1))) >= 6).astype(float)
    tg["y_margin"] = np.nan_to_num(lag("margin", 1))
    tg["second"] = (tg.gnum == 2).astype(float)
    tg["pen_rate"] = tg.pen_re / tg.pen_bf.where(tg.pen_bf > 0)
    tg["y_opp"] = lag("opp", 1)
    ctl = ["is_home", "opp_q", "park", "st_q", "y_extras", "y_blow", "y_margin", "second", "games7"]

    print("\n== (b) next-game effects of bullpen load (team-season FE; bootstrap over team-seasons)")
    t = tg[tg.had_y & (tg.era != "x2020")]
    for e in ("fit", "test", "all"):
        q = t if e == "all" else t[t.era == e]
        xs = ["x1", "x23", "x47", "x814"]
        r = fe(q, "ra", xs + ctl, ["cl"], "cl"); show(f"{e} runs allowed per 10 pen pitches", r, xs); rec("b_ra", e, r)
        # total 14-day cost of one bullpen pitch = b1 + 2*b23 + 4*b47 + 7*b814 (per pitch: /10)
        b = r.set_index("term").coef
        tot = (b.x1 + 2 * b.x23 + 4 * b.x47 + 7 * b.x814) / 10
        print(f"     implied total 14-day runs per bullpen pitch: {tot:+.5f}")
        r2 = fe(q, "ra", ["x1", "x23"] + ctl, ["cl"], "cl"); show(f"{e} runs allowed (days 1, 2-3 only)", r2, ["x1", "x23"]); rec("b_ra13", e, r2)
        r3 = fe(q, "ra", ["x1", "x23", "x47"] + [c for c in ctl if c != "st_q"], ["cl"], "cl"); show(f"{e} runs allowed, no starter-quality control", r3, ["x1", "x23", "x47"]); rec("b_ra_nost", e, r3)
        r4 = fe(q[q.pen_bf > 0], "pen_rate", ["x1", "x23", "x47", "st_outs"] + ctl, ["cl"], "cl", w="pen_bf"); show(f"{e} bullpen RE24 per batter", r4, ["x1", "x23", "x47"]); rec("b_pen", e, r4)
        r5 = fe(q, "win", ["x1", "x23", "x47"] + ctl, ["cl"], "cl"); show(f"{e} win", r5, ["x1", "x23", "x47"]); rec("b_win", e, r5)
        r6 = fe(q, "st_outs", ["x1", "x23", "x47"] + ctl, ["cl"], "cl"); show(f"{e} today's starter outs", r6, ["x1", "x23", "x47"]); rec("b_stouts", e, r6)
    # total-effect check by cumulative 7-day load only (managers' offsets included)
    for e in ("fit", "test"):
        q = t[t.era == e].assign(x7=lambda d: (d.L0 + sum(d[f"L{k}"] for k in range(1, 8))) / 10)
        r = fe(q, "ra", ["x7"] + ctl, ["cl"], "cl"); show(f"{e} runs allowed per 10 pen pitches in last 7 days (one number)", r, ["x7"]); rec("b_x7", e, r)

    # ===================== (c) same reliever, rested vs not =====================
    print("\n== (c) same reliever (pitcher-season FE): RE24 per batter on no rest")
    rel = pg[~pg.is_st & (pg.bf > 0)].copy()
    daily = pg.groupby(["pitcher", "day"]).np.sum()
    for k in range(1, 8):
        rel[f"p{k}"] = daily.reindex(pd.MultiIndex.from_arrays([rel.pitcher, rel.day - k])).fillna(0).to_numpy()
    rel["b1"] = (rel.p1 > 0).astype(float)
    rel["b12"] = ((rel.p1 > 0) & (rel.p2 > 0)).astype(float)
    rel["w7"] = sum(rel[f"p{k}"] for k in range(1, 8)) / 10
    rel["w37"] = sum(rel[f"p{k}"] for k in range(3, 8)) / 10
    rel["rate"] = rel.re24 / rel.bf
    rel["era"] = era(rel.season)
    rel["cl"] = rel.season.astype(str) + rel.pitcher
    j = tg.set_index(["gid", "pitteam"])[["opp_q", "park", "is_home"]]
    rel = rel.join(j, on=["gid", "pitteam"])
    for e in ("fit", "test"):
        q = rel[rel.era == e]
        r = fe(q, "rate", ["b1", "b12", "opp_q", "park", "is_home"], ["cl"], "cl", w="bf"); show(f"{e} pitched yesterday / two days running", r, ["b1", "b12"]); rec("c", e, r)
        r = fe(q, "rate", ["b1", "b12", "w37", "opp_q", "park", "is_home"], ["cl"], "cl", w="bf"); show(f"{e} + own pitches days 3-7 (per 10)", r, ["b1", "b12", "w37"]); rec("c_w37", e, r)

    # ---- hunt: reliever disappears for 15+ days mid-season (injury / demotion proxy) after heavy 7-day work
    print("\n== hunt: reliever's next appearance 15+ days away (before Aug 15), by own 7-day workload")
    rel = rel.sort_values(["pitcher", "day", "gnum"])
    rel["next_day"] = rel.groupby(["season", "pitcher"]).day.shift(-1)
    md = pd.to_datetime(rel.day, unit="D")
    rel["doy"] = md.dt.dayofyear
    rel["gone"] = ((rel.next_day - rel.day >= 15) | rel.next_day.isna()).astype(float)
    rel["w7t"] = rel.w7 + rel.np / 10  # including today
    m = rel.doy < 227
    for e in ("fit", "test"):
        q = rel[m & (rel.era == e)]
        r = fe(q, "gone", ["w7t", "opp_q", "park", "is_home"], ["cl"], "cl"); show(f"{e} P(gone 15+ days) per 10 pitches in last 7 days incl today", r, ["w7t"]); rec("gone", e, r)
        print(f"     base rate {q.gone.mean():.4f}; SD of w7t {q.w7t.std():.2f}")

    # ===================== hunt: starter's own next start after a long outing =====================
    print("\n== hunt: starter's next start (pitcher-season FE) ~ this start's pitches")
    s = pg[pg.is_st].sort_values(["pitcher", "day", "gnum"]).copy()
    g = s.groupby(["season", "pitcher"])
    for c in ("np", "re24", "bf", "outs", "day"):
        s["n_" + c] = g[c].shift(-1)
    s["n_rate"] = s.n_re24 / s.n_bf
    s["rest"] = s.n_day - s.day
    s["era"] = era(s.season)
    s["cl"] = s.season.astype(str) + s.pitcher
    s["np10"] = s.np / 10
    s["rate"] = s.re24 / s.bf
    s = s[(s.rest >= 3) & (s.rest <= 10)]
    for e in ("fit", "test"):
        q = s[s.era == e]
        for y in ("n_rate", "n_outs", "rest"):
            r = fe(q, y, ["np10", "rate", "outs"], ["cl"], "cl", w="n_bf" if y == "n_rate" else None)
            show(f"{e} next-start {y} per 10 pitches today (holding today's RE24/BF and outs)", r, ["np10"]); rec("st_next_" + y, e, r)

    # ===================== team-level design (4) and series accumulation: prior-season patience =====================
    print("\n== team design: opponents' PRIOR-season patience (hitters weighted by their PAs in that game)")
    ht = hitter_traits(ev)
    pa = ev[ev.pa == 1][["season", "gid", "batteam", "batter"]].copy()
    pa["batter"] = pa.batter.astype(str)
    j = ht.reindex(pd.MultiIndex.from_arrays([pa.season, pa.batter])).fillna(0.0)
    pa["pz"], pa["pq"] = j.pz.to_numpy(), j.pq.to_numpy()
    lz = pa.groupby(["gid", "batteam"], observed=True)[["pz", "pq"]].mean()
    lz.index = lz.index.set_levels([lz.index.levels[0].astype(str), lz.index.levels[1].astype(str)])
    j = lz.reindex(pd.MultiIndex.from_arrays([tg.gid, tg.opp]))
    tg["opp_pz"], tg["opp_pq"] = j.pz.to_numpy(), j.pq.to_numpy()
    print("  SD of opposing lineup prior-season patience (pitches/PA):", round(tg.opp_pz.std(), 3), " quality (runs/PA):", round(tg.opp_pq.std(), 4))
    # link check: lineup patience -> pitches thrown, bullpen pitches today (same game)
    for e in ("fit", "test"):
        q = tg[tg.era == e]
        for y in ("np_all", "pen_np", "st_outs"):
            r = fe(q, y, ["opp_pz", "opp_pq", "is_home", "park"], ["cl"], "cl", nboot=100); show(f"{e} same game {y} per +0.1 pitch/PA patience", r, ["opp_pz"], 0.1); rec("t_link_" + y, e, r)
    # previous 3 days' opponents' patience (pitches-per-PA weighted by days) -> today vs a NEW opponent
    dz = tg.groupby(["pitteam", "day"]).agg(z=("opp_pz", "mean"), qq=("opp_pq", "mean"))
    for k in (1, 2, 3):
        jj = dz.reindex(pd.MultiIndex.from_arrays([tg.pitteam, tg.day - k]))
        tg[f"z{k}"], tg[f"q{k}"] = jj.z.to_numpy(), jj.qq.to_numpy()
    tg["prev_z"] = tg[["z1", "z2", "z3"]].sum(axis=1, min_count=1)
    tg["prev_q"] = tg[["q1", "q2", "q3"]].sum(axis=1, min_count=1)
    tg["newopp"] = tg.had_y & (tg.y_opp != tg.opp)
    for e in ("fit", "test", "all"):
        q = tg[tg.newopp & (tg.era != "x2020")]
        q = q if e == "all" else q[q.era == e]
        xs = ["prev_z", "prev_q", "opp_pz", "opp_pq", "is_home", "park", "st_q", "second"]
        for y in ("ra", "pen_np", "st_outs"):
            r = fe(q, y, xs, ["cl"], "cl"); show(f"{e} NEW opponent today: {y} per +0.1 pitch/PA summed over last 3 days' opponents", r, ["prev_z"], 0.1); rec("t_next_" + y, e, r)
        r = fe(q[q.pen_bf > 0], "pen_rate", xs + ["st_outs"], ["cl"], "cl", w="pen_bf"); show(f"{e} NEW opponent: bullpen RE24/BF per +0.1", r, ["prev_z"], 0.1); rec("t_next_pen_rate", e, r)
    # series accumulation: games 2+ of a series vs the same patient opponent (two-way FE: pitching team-season, opp team-season)
    s = tg.sort_values(["pitteam", "day", "gnum"]).copy()
    s["newser"] = (s.opp != s.groupby("pitteam").opp.shift(1)) | (s.day - s.groupby("pitteam").day.shift(1) > 1)
    s["sid"] = s.groupby("pitteam").newser.cumsum()
    s["gin"] = s.groupby(["pitteam", "sid"]).cumcount()
    s["later"] = (s.gin >= 1).astype(float)
    s["z_later"] = s.opp_pz * s.later
    s["q_later"] = s.opp_pq * s.later
    s["ocl"] = s.season.astype(str) + s.opp
    print("  games by position in series:", s.gin.clip(upper=3).value_counts().sort_index().to_dict())
    for e in ("fit", "test", "all"):
        q = s[s.era != "x2020"]
        q = q if e == "all" else q[q.era == e]
        xs = ["z_later", "q_later", "later", "opp_pz", "opp_pq", "is_home", "park", "st_q", "second"]
        for y in ("ra", "pen_np"):
            r = fe(q, y, xs, ["cl", "ocl"], "cl"); show(f"{e} series game 2+ x opponent patience (+0.1 pitch/PA): {y}", r, ["z_later"], 0.1); rec("ser_" + y, e, r)

    pd.concat(OUT).to_csv("poc/value-discovery/agents/adv-drain/results/nextday.csv", index=False)


if __name__ == "__main__":
    main()
