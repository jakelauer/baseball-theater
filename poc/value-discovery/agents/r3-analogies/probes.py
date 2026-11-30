"""Tiny exploratory probes for the r3-analogies ideation (each < 1 minute, one core).
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-analogies/probes.py <probe>
Probes: dh, hook, temp, gravity, fc, iv, relay, ondeck_re
"""
import sys, io, zipfile
import numpy as np, pandas as pd

W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
SAV = "poc/value-discovery/data/savant_pitch"
rng = np.random.default_rng(20261130)

def gameinfo(cols):
    with zipfile.ZipFile(f"{W}/retrosheet/gameinfo.zip") as z:
        g = pd.read_csv(z.open("gameinfo.csv"), usecols=cols, low_memory=False)
    return g

def plays(year, cols):
    with zipfile.ZipFile(f"{W}/retrosheet/{year}plays.zip") as z:
        return pd.read_csv(z.open(f"{year}plays.csv"), usecols=cols, low_memory=False)

def boot_ci(x, n=500):
    x = np.asarray(x); m = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(n)]
    return np.percentile(m, [2.5, 97.5])

def probe_dh():
    """Pitched-around 8-hitter: walk / IBB rate of lineup slot 8 vs slot 7, in games without a DH vs with."""
    g = gameinfo(["gid", "usedh", "gametype"]); g = g[g.gametype == "regular"]
    out = []
    for y in [2016, 2017, 2018, 2019, 2021, 2022, 2023]:
        e = pd.read_parquet(f"{W}/events/{y}.parquet", columns=["gid", "lp", "pa", "walk", "iw", "hbp", "k", "re_pre", "dre"])
        e = e[e.pa == 1].merge(g[["gid", "usedh"]], on="gid")
        for dh, d in e.groupby("usedh"):
            for lp in (7, 8):
                s = d[d.lp == lp]
                out.append(dict(year=y, dh=dh, lp=lp, pa=len(s), bb=(s.walk == 1).mean(), ibb=(s.iw == 1).mean(), k=(s.k == 1).mean(), runs_pa=s.dre.mean()))
    o = pd.DataFrame(out); print(o.round(4).to_string())
    p = o.pivot_table(index=["year", "dh"], columns="lp", values=["bb", "ibb", "pa"])
    p["bb_gap"] = p[("bb", 8)] - p[("bb", 7)]; p["ibb_gap"] = p[("ibb", 8)] - p[("ibb", 7)]
    print(p[["bb_gap", "ibb_gap"]].round(4).to_string())

def probe_hook():
    """Starter removal probability after a completed inning, by cumulative pitch count (2016-2019)."""
    rows = []
    for y in [2016, 2017, 2018, 2019]:
        p = plays(y, ["gid", "inning", "top_bot", "pitcher", "nump", "runs", "gametype", "outs_post"])
        p = p[p.gametype == "regular"].copy(); p["nump"] = p.nump.fillna(0)
        p["team"] = p.gid + "_" + p.top_bot.astype(str)
        st = p.groupby("team").pitcher.first().rename("starter")
        p = p.join(st, on="team"); p["is_st"] = p.pitcher == p.starter
        inn = p.groupby(["team", "inning"]).agg(st_all=("is_st", "all"), st_any=("is_st", "any"), runs=("runs", "sum")).reset_index()
        cum = p[p.is_st].groupby(["team", "inning"]).nump.sum().groupby(level=0).cumsum().rename("cum").reset_index()
        inn = inn.merge(cum, on=["team", "inning"], how="left").sort_values(["team", "inning"])
        inn["next_st"] = inn.groupby("team").st_any.shift(-1); inn["next_runs"] = inn.groupby("team").runs.shift(-1)
        inn = inn[inn.st_all & inn.next_st.notna() & (inn.inning <= 8)]
        rows.append(inn[["inning", "cum", "next_st", "next_runs"]])
    d = pd.concat(rows); d["pulled"] = ~d.next_st.astype(bool)
    d["bin"] = (d.cum // 3) * 3
    t = d[(d.cum >= 84) & (d.cum <= 116)].groupby("bin").agg(n=("pulled", "size"), pulled=("pulled", "mean"), next_runs=("next_runs", "mean"))
    print(t.round(3).to_string())
    z = d[(d.cum >= 92) & (d.cum <= 108)]
    for k, s in z.groupby("pulled"):
        print("pulled" if k else "stayed", len(s), round(s.next_runs.mean(), 3), boot_ci(s.next_runs.values).round(3))

def probe_temp():
    """Spread of a hitter's own game-temperature exposure, and the runs-per-degree slope (park fixed effects)."""
    g = gameinfo(["gid", "site", "temp", "season", "gametype", "vruns", "hruns", "innings"])
    for c in ["temp", "season", "vruns", "hruns"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g = g[(g.gametype == "regular") & (g.season.between(2010, 2019)) & (g.temp > 0)].copy()
    g["runs"] = g.vruns + g.hruns
    g["key"] = g.site + g.season.astype(str)
    g["t_c"] = g.temp - g.groupby("key").temp.transform("mean"); g["r_c"] = g.runs - g.groupby("key").runs.transform("mean")
    b = (g.t_c * g.r_c).sum() / (g.t_c ** 2).sum()
    print("games", len(g), "runs per game per degF within park-season:", round(b, 4))
    print("SD of game temp within park-season:", round(g.t_c.std(), 2))
    e = pd.read_parquet(f"{W}/events/2019.parquet", columns=["gid", "batter", "pa", "batteam"]); e = e[e.pa == 1]
    e = e.merge(g[["gid", "temp", "site"]], on="gid")
    e["t_dev"] = e.temp - e.groupby("site").temp.transform("mean")   # deviation from each park's 2019 mean
    ps = e.groupby("batter").agg(pa=("pa", "size"), t=("t_dev", "mean")); ps = ps[ps.pa >= 200]
    print("2019 hitters >=200 PA:", len(ps), "SD of mean temp deviation from park means (degF):", round(ps.t.std(), 2), "p5/p95", ps.t.quantile([.05, .95]).round(2).tolist())
    # runs per PA per degree: both teams ~ 76 PA per game
    rpp = b / 76.0
    print("approx runs per 600 PA for a 1 SD exposure:", round(rpp * ps.t.std() * 600, 2), " p95:", round(rpp * ps.t.quantile(.95) * 600, 2))

def probe_gravity():
    """Zone rate seen by a batter vs his on-deck hitter's season wOBA (2025), batter-demeaned, count-demeaned."""
    d = pd.read_parquet(f"{SAV}/2025.parquet", columns=["game_pk", "at_bat_number", "inning_topbot", "batter", "zone", "balls", "strikes", "woba_value", "woba_denom", "game_type", "events"])
    d = d[d.game_type == "R"]
    pa = d.groupby(["game_pk", "at_bat_number"]).agg(tb=("inning_topbot", "first"), batter=("batter", "first"), wv=("woba_value", "sum"), wd=("woba_denom", "sum")).reset_index().sort_values(["game_pk", "tb", "at_bat_number"])
    pa["ondeck"] = pa.groupby(["game_pk", "tb"]).batter.shift(-1)
    s = pa.groupby("batter")[["wv", "wd"]].sum(); s = s[s.wd >= 150]; s["woba"] = s.wv / s.wd
    pa = pa.merge(s.woba.rename("od_woba"), left_on="ondeck", right_index=True)
    d = d.merge(pa[["game_pk", "at_bat_number", "od_woba"]], on=["game_pk", "at_bat_number"])
    d = d[d.zone.notna()]; d["inz"] = (d.zone <= 9).astype(float)
    d["cnt"] = d.balls.astype(str) + d.strikes.astype(str)
    d["y"] = d.inz - d.groupby("cnt").inz.transform("mean"); d["y"] -= d.groupby("batter").y.transform("mean")
    d["x"] = d.od_woba - d.groupby("batter").od_woba.transform("mean")
    b = (d.x * d.y).sum() / (d.x ** 2).sum()
    # cluster bootstrap by game
    gid = d.game_pk.values; ug, inv = np.unique(gid, return_inverse=True)
    sxy = np.bincount(inv, d.x * d.y); sxx = np.bincount(inv, d.x ** 2); bs = []
    for _ in range(300):
        w = np.bincount(rng.integers(0, len(ug), len(ug)), minlength=len(ug)); bs.append((w * sxy).sum() / (w * sxx).sum())
    print("pitches", len(d), "zone-rate change per +0.100 on-deck wOBA (within batter):", round(b * 0.1, 4), np.percentile(np.array(bs) * 0.1, [2.5, 97.5]).round(4))
    print("SD of within-batter on-deck wOBA:", round(d.x.std(), 4))

def probe_fc():
    """Fielder's-choice plays where nobody is out (a lost out): count per season and by first fielder."""
    p = plays(2019, ["fc", "outs_pre", "outs_post", "firstf", "gametype", "e1", "e2", "e3", "e4", "e5", "e6", "e7", "e8", "e9"])
    p = p[(p.gametype == "regular") & (p.fc == 1)]
    err = p[[f"e{i}" for i in range(1, 10)]].fillna(0).sum(axis=1) > 0
    nout = (p.outs_post == p.outs_pre) & ~err
    print("FC plays", len(p), "with no out and no error", int(nout.sum()))
    print(p[nout].firstf.value_counts().sort_index().to_string())


def probe_iv():
    """First stage for a bullpen-fatigue instrument: starter pulled after an inning (90-105 pitches) vs bullpen pitches thrown the team's previous game (2016-2019)."""
    rows = []
    for y in [2016, 2017, 2018, 2019]:
        p = plays(y, ["gid", "inning", "top_bot", "pitcher", "nump", "gametype", "pitteam"])
        p = p[p.gametype == "regular"].copy(); p["nump"] = p.nump.fillna(0)
        p["team"] = p.gid + "_" + p.top_bot.astype(str)
        p = p.join(p.groupby("team").pitcher.first().rename("starter"), on="team"); p["is_st"] = p.pitcher == p.starter
        # bullpen pitches per team-game, ordered by date within pitching team
        tg = p.groupby(["team", "pitteam", "gid"]).apply(lambda s: s.nump[~s.is_st].sum(), include_groups=False).rename("pen").reset_index()
        tg["date"] = tg.gid.str[3:11] + tg.gid.str[11]
        tg = tg.sort_values(["pitteam", "date"]); tg["pen_prev"] = tg.groupby("pitteam").pen.shift(1)
        inn = p.groupby(["team", "inning"]).agg(st_all=("is_st", "all"), st_any=("is_st", "any")).reset_index()
        cum = p[p.is_st].groupby(["team", "inning"]).nump.sum().groupby(level=0).cumsum().rename("cum").reset_index()
        inn = inn.merge(cum, on=["team", "inning"], how="left").sort_values(["team", "inning"])
        inn["next_st"] = inn.groupby("team").st_any.shift(-1)
        inn = inn[inn.st_all & inn.next_st.notna() & inn.cum.between(90, 105) & (inn.inning <= 7)]
        inn = inn.merge(tg[["team", "pen_prev"]], on="team").dropna(subset=["pen_prev"])
        rows.append(inn)
    d = pd.concat(rows); d["pulled"] = (~d.next_st.astype(bool)).astype(float)
    print("pulled share", round(d.pulled.mean(), 3), "dtype", d.next_st.dtype)
    d["cbin"] = d.cum // 4
    d["q"] = pd.qcut(d.pen_prev, 3, labels=["low", "mid", "high"])
    d["res"] = d.pulled - d.groupby("cbin").pulled.transform("mean")
    print(d.groupby("q", observed=True).agg(n=("res", "size"), pen_prev=("pen_prev", "mean"), pulled_resid=("res", "mean")).round(4).to_string())
    x = d.pen_prev - d.pen_prev.mean(); b = (x * d.res).sum() / (x ** 2).sum()
    print("pull-probability change per +30 previous-day bullpen pitches:", round(b * 30, 4), "n", len(d))

def probe_relay():
    """Outs on the bases with a 3+ fielder throw chain (relays), 2019."""
    p = plays(2019, ["fseq", "gametype", "single", "double", "triple", "outs_pre", "outs_post"])
    p = p[(p.gametype == "regular") & ((p.single == 1) | (p.double == 1) | (p.triple == 1))]
    f = p.fseq.fillna(-1).astype("int64").astype(str).replace("-1", "")
    print("sample fseq on hits:", f[f.str.len() > 0].head(8).tolist())
    nf = f.str.replace(r"[^0-9]", "", regex=True).str.len()
    out = p.outs_post > p.outs_pre
    print("hits", len(p), "hits with an out on the play", int(out.sum()), "of which 3+ fielder chain", int((out & (nf >= 3)).sum()))


def probe_ondeck_re():
    """How far the league run-expectancy table overstates the state a batter leaves when a pitcher bats next (non-DH games 2016-2019)."""
    g = gameinfo(["gid", "usedh", "gametype"]); g = g[g.gametype == "regular"]
    out = []
    for y in [2016, 2017, 2018, 2019]:
        e = pd.read_parquet(f"{W}/events/{y}.parquet", columns=["gid", "inning", "top_bot", "lp", "bat_f", "pa", "iw", "walk", "s_pre", "s_post", "runs", "outs_post"])
        e = e.merge(g[["gid", "usedh"]], on="gid").reset_index(drop=True)
        e["hi"] = e.gid + e.inning.astype(str) + e.top_bot.astype(str)
        e["rest"] = e.groupby("hi").runs.transform(lambda s: s[::-1].cumsum()[::-1]) - e.runs   # runs after this play
        ret = e.groupby("s_pre").apply(lambda d: (d.rest + d.runs).mean(), include_groups=False)  # league RE by state, all games
        pa = e[e.pa == 1].copy()
        pa["next_f"] = pa.groupby("gid").bat_f.shift(-1)   # crude: next PA in the game file order
        pa["next_same"] = pa.groupby("gid").hi.shift(-1) == pa.hi
        pa = pa[(pa.usedh == False) & pa.next_same & (pa.outs_post < 3)]
        pa["gap"] = pa.rest - pa.s_post.map(ret)
        pa["pod"] = pa.next_f == 1
        out.append(pa[["lp", "pod", "iw", "walk", "gap"]])
    d = pd.concat(out)
    for k, s in d.groupby("pod"):
        print("pitcher on deck" if k else "non-pitcher on deck", len(s), "realized minus table RE of state left:", round(s.gap.mean(), 3), boot_ci(s.gap.values, 200).round(3))
    s = d[d.pod & (d.lp == 8)]
    print("slot 8 with pitcher on deck: PA ending with inning alive", len(s), "mean gap", round(s.gap.mean(), 3), "IBB share", round(s.iw.mean(), 3))

if __name__ == "__main__":
    globals()["probe_" + sys.argv[1]]()
