"""Manny Ramirez 2008 (BOS->LAN) and CC Sabathia 2008 (CLE->MIL): per-stint credit, carried-over rate, team change."""
import sys, pathlib, json
sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WD = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
sys.path.insert(0, str(ROOT / "poc" / "war"))
import numpy as np, pandas as pd, assemble
assemble.DATA = WD
from assemble import games, park_factors
from targets import baseruns, pythagenpat
rng = np.random.default_rng(2008)
d = pd.read_parquet(HERE / "scratch" / "pergame_2008.parquet")
g = games(); g = g[g.season == 2008]
pf, main_site = park_factors(games())
gi = g.set_index("gid")
pfg = pd.Series(pf.reindex(pd.MultiIndex.from_arrays([gi.season, gi.hometeam])).to_numpy(), index=gi.index).where(lambda s: s.index.isin(main_site), 1.0).fillna(1.0)
ev = pd.read_parquet(WD / "events" / "2008.parquet", columns=["gid", "batteam", "pitteam", "pa", "ev0", "single", "double", "triple", "hr", "walk", "hbp"])
ev = ev[ev.pa == 1].copy()
ev["h"] = ev.single + ev.double + ev.triple + ev.hr
ev["tb"] = ev.single + 2 * ev.double + 3 * ev.triple + 4 * ev.hr
ev["ab"] = 1 - (ev.walk + ev.hbp + ev.ev0.isin(["SH", "SF", "XI"]).astype(int)).clip(upper=1)
cols = ["ab", "h", "tb", "hr", "walk", "hbp"]
gl = ev.groupby(["gid", "batteam", "pitteam"])[cols].sum().reset_index()
# season multiplier on BaseRuns' B so league BaseRuns = league runs
lgc = gl[cols].sum(); lgruns = (g.vruns + g.hruns).sum()
lo, hi = .5, 2.
for _ in range(50):
    mid = (lo + hi) / 2
    if baseruns(lgc, mid) < lgruns: lo = mid
    else: hi = mid
M = (lo + hi) / 2
gl["date"] = gl.gid.map(gi.date); gl["pf"] = gl.gid.map(pfg)
runs = pd.concat([pd.DataFrame({"gid": g.gid, "team": g.visteam, "rs": g.vruns, "ra": g.hruns}), pd.DataFrame({"gid": g.gid, "team": g.hometeam, "rs": g.hruns, "ra": g.vruns})])
runs["win"] = (runs.rs > runs.ra).astype(int)

def team_period(team, sel_gids, boot=0):
    """Neutral-ish expected wins per game for a team over a set of its games."""
    o = gl[(gl.batteam == team) & gl.gid.isin(sel_gids)].set_index("gid")
    p = gl[(gl.pitteam == team) & gl.gid.isin(sel_gids)].set_index("gid")
    def f(idx):
        oo, pp = o.loc[idx], p.loc[idx]
        pfm = oo.pf.mean()
        rs = baseruns(oo[cols].sum(), M) / pfm; ra = baseruns(pp[cols].sum(), M) / pfm
        rs_raw = baseruns(oo[cols].sum(), M); ra_raw = baseruns(pp[cols].sum(), M)
        n = len(idx)
        return pythagenpat(pd.Series([rs]), pd.Series([ra]), pd.Series([n])).iloc[0] / n, pythagenpat(pd.Series([rs_raw]), pd.Series([ra_raw]), pd.Series([n])).iloc[0] / n, rs / n, ra / n
    idx = o.index.intersection(p.index)
    est = f(idx)
    return est, idx, f

def run(player, name, old, new, pitcher):
    pg = d[d.player == player]
    first_new = pg[pg.team == new].date.min(); last_old = pg[pg.team == old].date.max()
    out = {"name": name, "first_new": int(first_new), "last_old": int(last_old)}
    # stints
    st = {}
    for tm in (old, new):
        x = pg[pg.team == tm]
        st[tm] = dict(games=int(x.gid.nunique()), pa=float(x.pa.sum()), outs=float(x.outs.sum()), war=float(x.war.sum()), waa=float(x.waa.sum()),
                      war_bat_part=float(x.off_lw.sum()), fld=float(x.fld_seq.sum()), pit=float(x.pit_seq.sum()), posadj=float(x.posadj.sum()), rep=float((x.rep_pos + x.rep_pit).sum()))
    out["stints"] = st
    s1, s2 = st[old], st[new]
    if pitcher:
        r1 = s1["war"] / s1["outs"] * 600; r2 = s2["war"] / s2["outs"] * 600
        carried = s1["war"] / s1["outs"] * s2["outs"]; unit = "per 200 IP"
    else:
        r1 = s1["war"] / s1["pa"] * 600; r2 = s2["war"] / s2["pa"] * 600
        carried = s1["war"] / s1["pa"] * s2["pa"]; unit = "per 600 PA"
    out.update(rate_old=r1, rate_new=r2, unit=unit, carried=carried, actual=s2["war"], miss=s2["war"] - carried)
    # the team side
    res = {}
    for tm, other_stint_first in ((old, True), (new, False)):
        tg = runs[runs.team == tm].merge(g[["gid", "date"]], on="gid")
        pre = set(tg[tg.date < first_new].gid) ; post = set(tg[tg.date >= first_new].gid)
        row = {}
        for lab, gs in (("pre", pre), ("post", post)):
            (e_pf, e_raw, rs, ra), idx, f = team_period(tm, gs)
            sub = tg[tg.gid.isin(gs)]
            # bootstrap over games
            row[lab] = dict(n=len(gs), real_w=int(sub.win.sum()), exp_pf=e_pf, exp_raw=e_raw, rs_g=rs, ra_g=ra)
        # credited value of the roster, per game, only WAR earned in this team's games (this stint)
        for lab, gs in (("pre", pre), ("post", post)):
            t = d[(d.team == tm) & d.gid.isin(gs)]
            row[lab]["roster_war"] = float(t.war.sum())
            row[lab]["roster_war_ex"] = float(t[t.player != player].war.sum())
            row[lab]["player_war"] = float(t[t.player == player].war.sum())
        # who took / lost the playing time: change in per-game PA (bat side) or outs (pitch side)
        key = "outs" if pitcher else "pa"
        ng = {lab: row[lab]["n"] for lab in ("pre", "post")}
        tt = {}
        for lab, gs in (("pre", pre), ("post", post)):
            t = d[(d.team == tm) & d.gid.isin(gs) & (d.player != player)]
            if pitcher:
                tt[lab] = t.groupby("player").agg(vol=("outs", "sum"), war=("war", "sum"))
            else:
                tt[lab] = t.groupby("player").agg(vol=("pa", "sum"), war=("war", "sum"))
        m = tt["pre"].join(tt["post"], how="outer", lsuffix="_pre", rsuffix="_post").fillna(0)
        m["dvol_g"] = m.vol_post / ng["post"] - m.vol_pre / ng["pre"]
        m["post_rate"] = (m.war_post / m.vol_post.replace(0, np.nan)).fillna(0)
        m["pre_rate"] = (m.war_pre / m.vol_pre.replace(0, np.nan)).fillna(0)
        # time taken: players with dvol_g>0, valued at their actual post-period credit per unit; time lost: dvol_g<0 valued at their actual pre credit per unit
        take = m[m.dvol_g > 0]; lost = m[m.dvol_g < 0]
        row["takers_war"] = float((take.dvol_g * ng["post"] * take.post_rate).sum()); row["takers_vol"] = float((take.dvol_g * ng["post"]).sum())
        row["lost_war"] = float((lost.dvol_g * ng["post"] * lost.pre_rate).sum()); row["lost_vol"] = float((lost.dvol_g * ng["post"]).sum())
        row["top_takers"] = [(i, round(float(r.dvol_g * ng["post"]), 1), round(float(r.post_rate * 600 if not pitcher else r.post_rate * 600), 2)) for i, r in take.sort_values("dvol_g", ascending=False).head(4).iterrows()]
        row["top_lost"] = [(i, round(float(r.dvol_g * ng["post"]), 1), round(float(r.pre_rate * 600), 2)) for i, r in lost.sort_values("dvol_g").head(4).iterrows()]
        res[tm] = row
    out["teams"] = res
    return out

def boot_change(team, first_new, B=1000):
    tg = runs[runs.team == team].merge(g[["gid", "date"]], on="gid")
    o = gl[gl.batteam == team].set_index("gid"); p = gl[gl.pitteam == team].set_index("gid")
    pre = tg[tg.date < first_new].gid.to_numpy(); post = tg[tg.date >= first_new].gid.to_numpy()
    def ew(ids):
        oo, pp = o.loc[ids], p.loc[ids]; pfm = oo.pf.mean(); n = len(ids)
        rs = baseruns(oo[cols].sum(), M) / pfm; ra = baseruns(pp[cols].sum(), M) / pfm
        return float(pythagenpat(pd.Series([rs]), pd.Series([ra]), pd.Series([n])).iloc[0] / n)
    base = ew(post) - ew(pre)
    bs = [ew(rng.choice(post, len(post))) - ew(rng.choice(pre, len(pre))) for _ in range(B)]
    return base, np.percentile(bs, [2.5, 97.5])

res = {}
res["manny"] = run("ramim002", "Manny Ramirez", "BOS", "LAN", False)
res["cc"] = run("sabac001", "CC Sabathia", "CLE", "MIL", True)
for k, (old, new) in {"manny": ("BOS", "LAN"), "cc": ("CLE", "MIL")}.items():
    fn = res[k]["first_new"]
    for tm in (old, new):
        b, ci = boot_change(tm, fn)
        res[k]["teams"][tm]["d_exp_pf_per_g"] = b; res[k]["teams"][tm]["d_ci"] = [float(ci[0]), float(ci[1])]
json.dump(res, open(HERE / "scratch" / "stints.json", "w"), indent=1, default=float)
print(json.dumps(res, indent=1, default=float))
