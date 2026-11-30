"""adv-drain: (1) re-derive pitch-drain's ledger identities from its saved ledger tables (read-only);
(2) bootstrap interval for the multi-day runs-per-bullpen-pitch sum, my own estimate (pooled eras, same draws);
(3) starter's next start: reduced form on today's opponent's PRIOR-season patience (no same-day-form confound);
(4) my total value estimate for a top pitch-drainer, with interval.

Run from the worktree root: python3 poc/value-discovery/agents/adv-drain/check.py
"""
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "poc/value-discovery/agents/adv-drain")
from lib import S, demean  # noqa: E402

PD = "poc/value-discovery/agents/pitch-drain/scratch"


def boot_fe(d, y, xs, fecol, cl, nboot=400, seed=11, w=None):
    """Same estimator as lib.fe but returns the bootstrap draws (for linear combinations)."""
    d = d.dropna(subset=[y] + xs)
    a = d[[y] + xs].to_numpy(float)
    wt = d[w].to_numpy(float) if w else np.ones(len(d))
    a = demean(a, [pd.factorize(d[fecol])[0]], wt)
    Y, X = a[:, 0], a[:, 1:]
    cid = pd.factorize(d[cl])[0]
    nc, k = cid.max() + 1, X.shape[1]
    XX = np.zeros((nc, k, k)); XY = np.zeros((nc, k))
    for i in range(k):
        XY[:, i] = np.bincount(cid, wt * X[:, i] * Y, nc)
        for j in range(k):
            XX[:, i, j] = np.bincount(cid, wt * X[:, i] * X[:, j], nc)
    b = np.linalg.solve(XX.sum(0), XY.sum(0))
    rng = np.random.default_rng(seed)
    bs = np.empty((nboot, k))
    for r in range(nboot):
        cnt = np.bincount(rng.integers(0, nc, nc), minlength=nc).astype(float)
        bs[r] = np.linalg.solve(np.tensordot(cnt, XX, 1), cnt @ XY)
    return b, bs


def main():
    # ---------- (1) ledger identities
    lp = pd.read_parquet(f"{PD}/ledger_pit.parquet")
    lb = pd.read_parquet(f"{PD}/ledger_bat.parquet")
    t = lp.groupby(["season", "pt"])[["excused", "charged"]].sum()
    print("(1) defence: max |excused + charged| over team-seasons:", f"{(t.excused + t.charged).abs().max():.2e}", " SD excused", round(t.excused.std(), 3))
    print("    league excused + give-back:", f"{lp.excused.sum() + lb.giveback.sum():+.2e}", " (excused", round(lp.excused.sum(), 3), ")")
    print("    league give-back", round(lb.giveback.sum(), 3), " drain", round(lb.drain.sum(), 3), " -> context line is defined as minus their sum, so 'sum 0' is by construction")
    off = lb.groupby(["season", "bt"]).net.sum()
    print("    offence team-season net (drain + give-back): SD", round(off.std(), 3), " max |.|", round(off.abs().max(), 3), " league", round(off.sum(), 2))
    print("    whole ledger per team-season (defence + offence): SD", round((t.excused + t.charged).reindex(off.index.rename(['season', 'pt'])).fillna(0).add(off.values, fill_value=0).std(), 3))

    # ---------- (2) multi-day sum with joint bootstrap
    tg = pd.read_parquet(f"{S}/tg.parquet")
    pg = pd.read_parquet(f"{S}/pg.parquet")
    tg["cl"] = tg.season.astype(str) + tg.pitteam
    tg["is_home"] = (tg.home == tg.pitteam).astype(float)
    tg["margin"] = tg.rs - tg.ra
    o = tg.groupby(["season", "opp"]).ra.agg(["sum", "size"])
    j = o.reindex(pd.MultiIndex.from_arrays([tg.season, tg.opp]))
    tg["opp_q"] = (j["sum"].to_numpy() - tg.ra) / (j["size"].to_numpy() - 1)
    gr = tg.groupby("gid").ra.sum(); tg["gr"] = tg.gid.map(gr)
    pk = tg.drop_duplicates("gid").groupby(["season", "home"]).gr.agg(["sum", "size"])
    j = pk.reindex(pd.MultiIndex.from_arrays([tg.season, tg.home]))
    tg["park"] = (j["sum"].to_numpy() - tg.gr) / (j["size"].to_numpy() - 1)
    sp = pg[pg.is_st]; a = sp.groupby(["season", "pitcher"])[["re24", "bf"]].sum()
    j = a.reindex(pd.MultiIndex.from_arrays([tg.season, tg.st_pitcher]))
    tg["st_q"] = (j.re24.to_numpy() - tg.st_re24) / (j.bf.to_numpy() - tg.st_bf + 200)
    dd = tg.groupby(["pitteam", "day"]).agg(pen_np=("pen_np", "sum"), ng=("gid", "size"), extras=("extras", "max"), margin=("margin", "sum"))
    lag = lambda c, k: dd[c].reindex(pd.MultiIndex.from_arrays([tg.pitteam, tg.day - k])).to_numpy()
    tg["had_y"] = ~np.isnan(lag("ng", 1))
    L = {k: np.nan_to_num(lag("pen_np", k)) for k in range(1, 15)}
    g1 = tg[tg.gnum == 1].set_index(["pitteam", "day"]).pen_np
    L0 = np.where(tg.gnum == 2, np.nan_to_num(g1.reindex(pd.MultiIndex.from_arrays([tg.pitteam, tg.day])).to_numpy()), 0.0)
    tg["x1"] = (L0 + L[1]) / 10; tg["x23"] = (L[2] + L[3]) / 10; tg["x47"] = sum(L[k] for k in range(4, 8)) / 10; tg["x814"] = sum(L[k] for k in range(8, 15)) / 10
    tg["games7"] = sum(np.nan_to_num(lag("ng", k)) for k in range(1, 8))
    tg["y_extras"] = np.nan_to_num(lag("extras", 1)); tg["y_margin"] = np.nan_to_num(lag("margin", 1)); tg["y_blow"] = (np.abs(tg.y_margin) >= 6).astype(float)
    tg["second"] = (tg.gnum == 2).astype(float)
    ctl = ["is_home", "opp_q", "park", "st_q", "y_extras", "y_blow", "y_margin", "second", "games7"]
    q = tg[tg.had_y & (tg.season != 2020)]
    print("\n(2) runs allowed on bullpen pitches 1, 2-3, 4-7, 8-14 days ago; pooled 1998-2025 w/o 2020; joint bootstrap over team-seasons")
    res = {}
    for nm, qq in (("all", q), ("fit", q[q.season <= 2014]), ("test", q[q.season > 2014])):
        b, bs = boot_fe(qq, "ra", ["x1", "x23", "x47", "x814"] + ctl, "cl", "cl")
        for lab, wv in (("days 1-3", [1, 2, 0, 0]), ("days 1-14", [1, 2, 4, 7])):
            wv = np.array(wv + [0] * len(ctl)) / 10
            est, draws = b @ wv, bs @ wv
            lo, hi = np.percentile(draws, [2.5, 97.5])
            res[(nm, lab)] = (est, lo, hi)
            print(f"  {nm} {lab}: {est:+.5f} runs per bullpen pitch ({lo:+.5f}, {hi:+.5f})")
    # power: what per-pitch effect would be detected?
    est, lo, hi = res[("all", "days 1-3")]
    print(f"  half-width of the pooled 1-3 day interval: {(hi - lo) / 2:.5f} runs per pitch")

    # ---------- (3) starter next start, reduced form on today's opposing lineup's prior-season patience
    ev = pd.read_parquet(f"{S}/ev.parquet", columns=["season", "gid", "batteam", "batter", "pa", "res", "np", "lw"])
    p = ev[ev.pa == 1].copy(); del ev
    p["batter"] = p.batter.astype(str); p["gid"] = p.gid.astype(str); p["batteam"] = p.batteam.astype(str)
    p["npc"] = p.np - p.groupby("season").np.transform("mean"); p.loc[p.res.astype(str) == "IW", "npc"] = 0.0
    h = p.groupby(["season", "batter"]).agg(n=("npc", "size"), z=("npc", "sum"), qq=("lw", "sum"))
    pr = pd.DataFrame({"pz": h.z / (h.n + 60), "pq": h.qq / (h.n + 300)}); pr.index = pr.index.set_levels(pr.index.levels[0] + 1, level=0)
    j = pr.reindex(pd.MultiIndex.from_arrays([p.season, p.batter])).fillna(0.0)
    p["pz"], p["pq"] = j.pz.to_numpy(), j.pq.to_numpy()
    lz = p.groupby(["gid", "batteam"])[["pz", "pq"]].mean()
    s = pg[pg.is_st].sort_values(["pitcher", "day", "gnum"]).copy()
    jj = lz.reindex(pd.MultiIndex.from_arrays([s.gid, s.opp]))
    s["oz"], s["oq"] = jj.pz.to_numpy(), jj.pq.to_numpy()
    g = s.groupby(["season", "pitcher"])
    for c in ("re24", "bf", "outs", "day", "oq", "oz"):
        s["n_" + c] = g[c].shift(-1)
    s["n_rate"] = s.n_re24 / s.n_bf; s["rest"] = s.n_day - s.day
    s["cl"] = s.season.astype(str) + s.pitcher
    s = s[(s.rest >= 3) & (s.rest <= 10) & (s.season != 2020)]
    print("\n(3) starter: today's opposing lineup patience (prior season, per +0.1 pitch/PA) -> today's pitches, next start (pitcher-season FE)")
    for nm, qq in (("fit", s[s.season <= 2014]), ("test", s[s.season > 2014]), ("all", s)):
        for y in ("np", "n_rate", "n_outs"):
            b, bs = boot_fe(qq, y, ["oz", "oq", "n_oz", "n_oq"], "cl", "cl", nboot=200, w="n_bf" if y == "n_rate" else None)
            lo, hi = np.percentile(bs[:, 0], [2.5, 97.5])
            print(f"  {nm} {y}: {b[0]*0.1:+.5f} ({lo*0.1:+.5f}, {hi*0.1:+.5f})")


if __name__ == "__main__":
    main()
