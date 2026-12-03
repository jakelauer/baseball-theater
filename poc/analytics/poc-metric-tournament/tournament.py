"""The metric tournament: a mechanical idea generator plus an honest test harness.

Generates a few hundred candidate measurements per population from pitch data by a fixed
grammar, then asks of each: does it say anything about NEXT season beyond the best public
numbers? Explore 2023->2024, validate 2024->2025, confirm 2025->2026.
Pre-registration: prereg/poc-metric-tournament.md.
Run: python3 -I poc-metric-tournament/tournament.py
"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import numpy as np, pandas as pd
from scipy import stats
import pitches
from harness import ols, bh

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
HAVE26 = os.path.exists(os.path.join(pitches.DATA, "statsapi_1_2026.done"))
MIN_PA = 250


def flags(P):
    """Per-pitch events and contexts. Zone groups follow the usual heart/edge/chase/waste idea,
    in units of the batter's own zone (1.0 = the zone's edge)."""
    u = (P.px / 0.83).abs(); mid = (P.sz_top + P.sz_bot) / 2; half = (P.sz_top - P.sz_bot) / 2
    v = ((P.pz - mid) / half).abs(); z = np.maximum(u, v)
    loc = P.px.notna() & P.pz.notna() & half.gt(0)
    swing = P.cls.isin(["whiff", "foul", "inplay"]); take = P.cls.isin(["ball", "called"])
    bip = (P.cls == "inplay") & P.ls.notna() & P.la.notna()
    ang = np.degrees(np.arctan2(P.hc_x - 125.42, 198.27 - P.hc_y))
    pulled = np.where(P.stand == "R", ang < -15, ang > 15) & P.hc_x.notna()
    ev = {  # name: (numerator values, denominator mask)
        "swing": (swing, swing | take), "whiff per swing": (P.cls == "whiff", swing), "foul per swing": (P.cls == "foul", swing),
        "called strike per take": (P.cls == "called", take),
        "hard hit": (P.ls >= 95, bip), "sweet spot": (P.la.between(8, 32), bip),
        "barrel-like": ((P.ls >= 98) & (P.la >= 26 - (P.ls - 98)) & (P.la <= 30 + (P.ls - 98)) & P.la.between(8, 50), bip),
        "pulled air ball": (pulled & (P.la >= 10), bip & P.hc_x.notna()), "ground ball": (P.la < 10, bip),
        "exit velocity": (P.ls, bip), "launch angle": (P.la, bip),
        "bat speed": (P.bat_speed, swing & P.bat_speed.notna()), "swing length": (P.swing_len, swing & P.swing_len.notna()),
        "pitch speed": (P.speed, P.speed.notna()),
    }
    two = P.strikes == 2
    ctx = {"all": np.ones(len(P), bool), "first pitch": (P.balls == 0) & (P.strikes == 0), "batter ahead": P.balls > P.strikes,
           "batter behind": P.strikes > P.balls, "two strikes": two, "heart": loc & (z < .67), "edge": loc & (z >= .67) & (z < 1.33),
           "chase": loc & (z >= 1.33) & (z < 2), "waste": loc & (z >= 2), "fastballs": P.grp == "FB", "breaking": P.grp == "BR",
           "offspeed": P.grp == "OS", "fastballs 95+": (P.grp == "FB") & (P.speed >= 95), "same hand": P.stand == P.p_throws,
           "opposite hand": P.stand != P.p_throws}
    diffs = [("swing", "two strikes", "~two strikes"), ("whiff per swing", "two strikes", "~two strikes"),
             ("foul per swing", "two strikes", "~two strikes"), ("swing", "heart", "chase"), ("whiff per swing", "fastballs", "breaking"),
             ("whiff per swing", "fastballs", "offspeed"), ("swing", "first pitch", "~first pitch"), ("hard hit", "fastballs", "breaking"),
             ("exit velocity", "same hand", "opposite hand"), ("whiff per swing", "same hand", "opposite hand")]
    ctx["~two strikes"] = ~two; ctx["~first pitch"] = ~ctx["first pitch"]
    ev = {k: (np.asarray(a, float), np.asarray(b, bool)) for k, (a, b) in ev.items()}
    ctx = {k: np.asarray(m, bool) for k, m in ctx.items()}
    return ev, ctx, diffs


def candidate_list(ev, ctx, diffs):
    out = []
    for e in ev:
        for c in ctx:
            if c.startswith("~"): continue
            if e in ("bat speed", "swing length") and c in ("waste",): continue
            if e == "pitch speed" and c not in ("all", "fastballs", "breaking", "offspeed"): continue
            out.append((f"{e} | {c}", e, c, None))
    for e, c1, c2 in diffs: out.append((f"{e} | {c1} minus {c2.lstrip('~') if not c2.startswith('~') else 'other'}", e, c1, c2))
    for e in ("exit velocity", "launch angle"): out.append((f"{e} spread | all", e, "all", "sd"))
    out.append(("exit velocity 90th percentile | all", "exit velocity", "all", "p90"))
    return out


def metrics(P, who, cands, ev, ctx, sub=None, min_den=40):
    """Player x candidate table of values for one season (or one half of it via `sub`)."""
    code, ids = pd.factorize(P[who]); n = len(ids); cols = {}
    def ratio(e, c):
        num, den = ev[e]; m = den & ctx[c] & (sub if sub is not None else True)
        d = np.bincount(code[m], minlength=n).astype(float); s = np.bincount(code[m], weights=np.nan_to_num(num[m]), minlength=n)
        return np.where(d >= min_den, s / np.maximum(d, 1), np.nan), m
    for name, e, c, extra in cands:
        if extra is None: cols[name] = ratio(e, c)[0]
        elif extra == "sd":
            num, den = ev[e]; m = den & (sub if sub is not None else True)
            g = pd.Series(num[m]).groupby(code[m]); s = g.std().reindex(range(n)); s[g.count().reindex(range(n)).fillna(0) < min_den] = np.nan
            cols[name] = s.to_numpy()
        elif extra == "p90":
            num, den = ev[e]; m = den & (sub if sub is not None else True)
            g = pd.Series(num[m]).groupby(code[m]); s = g.quantile(.9).reindex(range(n)); s[g.count().reindex(range(n)).fillna(0) < min_den] = np.nan
            cols[name] = s.to_numpy()
        else: cols[name] = ratio(e, c)[0] - ratio(e, extra)[0]
    return pd.DataFrame(cols, index=ids)


def season_table(P, who):
    """This season's public numbers per player: the competitor set, and the outcome."""
    pa = P[P.is_pa]
    g = pa.groupby(who)
    xw = np.where(pa.xwoba.notna(), pa.xwoba, pa.woba)
    t = pd.DataFrame({"pa": g.size(), "woba": g.woba.mean(), "xwoba": pd.Series(xw, index=pa.index).groupby(pa[who]).mean(),
                      "k": g.event.apply(lambda s: s.isin(["strikeout", "strikeout_double_play"]).mean()),
                      "bb": g.event.apply(lambda s: (s == "walk").mean()),
                      "age": g["age_bat" if who == "batter" else "age_pit"].mean()})
    if who == "pitcher":
        fb = P[P.ptype.isin(["FF", "SI"]) & P.speed.notna()].groupby("pitcher").speed.mean(); t["fbv"] = fb
    return t


def partial(x, y, Z):
    ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(Z).all(1)
    if ok.sum() < 60: return np.nan, np.nan, int(ok.sum())
    A = np.column_stack([np.ones(ok.sum()), Z[ok]])
    rx = x[ok] - A @ ols(A, x[ok]); ry = y[ok] - A @ ols(A, y[ok])
    r = np.corrcoef(rx, ry)[0, 1]; df = ok.sum() - A.shape[1] - 1
    t = r * np.sqrt(df / max(1 - r * r, 1e-12)); return r, 2 * stats.t.sf(abs(t), df), int(ok.sum())


S = {y: pitches.load(y) for y in (2023, 2024, 2025)}
out26 = None
if HAVE26:
    p26 = pitches.load(2026); pa26 = p26[p26.is_pa]
summary = {}
for who in ("batter", "pitcher"):
    comp = ["woba", "xwoba", "k", "bb", "age", "pa"] + (["fbv"] if who == "pitcher" else [])
    tabs, mets, rel = {}, {}, {}
    for y, P in S.items():
        ev, ctx, diffs = flags(P); cands = candidate_list(ev, ctx, diffs)
        if y == 2023:  # the generator's list is written before any outcome is joined
            open(os.path.join(OUT, f"candidates_{who}.txt"), "w").write("\n".join(c[0] for c in cands) + "\n")
        tabs[y] = season_table(P, who); mets[y] = metrics(P, who, cands, ev, ctx)
        odd = (pd.Series(P.date).rank(method="dense").to_numpy() % 2 == 1)
        a = metrics(P, who, cands, ev, ctx, sub=odd, min_den=20); b = metrics(P, who, cands, ev, ctx, sub=~odd, min_den=20)
        keep = tabs[y].index[tabs[y].pa >= MIN_PA]
        rel[y] = a.reindex(keep).corrwith(b.reindex(keep))
    nxt = {2023: tabs[2024], 2024: tabs[2025]}
    if HAVE26: nxt[2025] = pd.DataFrame({"pa": pa26.groupby(who).size(), "woba": pa26.groupby(who).woba.mean()})
    rows = []
    stage = {2023: "explore", 2024: "validate", 2025: "confirm"}
    data = {}
    for y, t1 in nxt.items():
        t0 = tabs[y]; ids = t0.index[(t0.pa >= MIN_PA)].intersection(t1.index[t1.pa >= MIN_PA])
        Z = t0.loc[ids, comp].to_numpy(float); Z = (Z - np.nanmean(Z, 0)) / np.nanstd(Z, 0)
        yv = t1.loc[ids, "woba"].to_numpy(); yv = (yv - yv.mean()) / yv.std()
        M = mets[y].reindex(ids); data[y] = (ids, Z, yv, M)
        for name in M.columns:
            x = M[name].to_numpy(float)
            if np.isfinite(x).mean() < .8: continue
            r, p, n = partial(x, yv, Z)
            rows.append(dict(stage=stage[y], candidate=name, r_partial=r, p=p, n=n, reliability=rel[y].get(name, np.nan)))
    R = pd.DataFrame(rows)
    E = R[R.stage == "explore"].dropna(subset=["p"]).copy()
    E["bh"] = bh(E.p.to_numpy(), .10); E["selected"] = E.bh & (E.reliability >= .4)
    sel = E[E.selected].candidate.tolist()
    wide = E.set_index("candidate")[["r_partial", "p", "reliability", "bh", "selected", "n"]].add_prefix("explore_")
    for st in ("validate", "confirm"):
        w = R[R.stage == st].set_index("candidate")[["r_partial", "p", "n"]].add_prefix(st + "_"); wide = wide.join(w)
    wide.sort_values("explore_p").to_csv(os.path.join(OUT, f"tournament_{who}.csv"))
    # baseline check: how well does the competitor set alone predict next season?
    base = {}
    for y, (ids, Z, yv, M) in data.items():
        A = np.column_stack([np.ones(len(ids)), Z]); res = yv - A @ ols(A, yv); base[stage[y]] = dict(n=len(ids), r2_in_sample=float(1 - res.var()))
    surv = []
    for c in sel:
        rr = wide.loc[c]; signs = [np.sign(rr.explore_r_partial), np.sign(rr.validate_r_partial)] + ([np.sign(rr.confirm_r_partial)] if HAVE26 else [])
        if len(set(signs)) == 1: surv.append(c)
    # pooled validate(+confirm) interval for each selected candidate, bootstrap over players
    pooled = {}
    rng = np.random.default_rng(7)
    for c in sel:
        rx, ry = [], []
        for y in [k for k in data if k != 2023]:
            ids, Z, yv, M = data[y]; x = M[c].to_numpy(float); ok = np.isfinite(x)
            A = np.column_stack([np.ones(ok.sum()), Z[ok]]); rx.append(x[ok] - A @ ols(A, x[ok])); ry.append(yv[ok] - A @ ols(A, yv[ok]))
            rx[-1] = rx[-1] / rx[-1].std()
        rx, ry = np.concatenate(rx), np.concatenate(ry)
        bs = [np.corrcoef(rx[i], ry[i])[0, 1] for i in (rng.integers(0, len(rx), len(rx)) for _ in range(1000))]
        pooled[c] = [float(np.corrcoef(rx, ry)[0, 1]), float(np.quantile(bs, .025)), float(np.quantile(bs, .975))]
    final = None
    if HAVE26 and sel:
        keepers = [c for c in surv if pooled[c][1] > 0 or pooled[c][2] < 0]
        def stack(years, cols):
            Zs, ys, Ms = [], [], []
            for y in years:
                ids, Z, yv, M = data[y]; m = M[cols].to_numpy(float) if cols else np.zeros((len(ids), 0))
                m = (m - np.nanmean(m, 0)) / np.nanstd(m, 0) if cols else m
                Zs.append(Z); ys.append(yv); Ms.append(np.nan_to_num(m))
            return np.column_stack([np.ones(sum(map(len, ys))), np.vstack(Zs), np.vstack(Ms)]), np.concatenate(ys)
        res = {}
        for tag, cols in (("competitors only", []), ("plus survivors", keepers)):
            Xtr, ytr = stack([2023, 2024], cols); Xte, yte = stack([2025], cols); b = ols(Xtr, ytr); res[tag] = (yte - Xte @ b) ** 2
        d = res["plus survivors"] - res["competitors only"]
        bs = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)]
        final = dict(keepers=keepers, rmse_competitors=float(np.sqrt(res["competitors only"].mean())), rmse_plus=float(np.sqrt(res["plus survivors"].mean())),
                     mse_diff=float(d.mean()), mse_diff_ci=[float(np.quantile(bs, .025)), float(np.quantile(bs, .975))], n=int(len(d)))
    summary[who] = dict(n_candidates_generated=len(cands), n_scored=int(len(E)), expected_by_chance_at_p05=round(.05 * len(E), 1),
                        n_p05_explore=int((E.p < .05).sum()), n_bh_pass=int(E.bh.sum()), n_selected=len(sel), selected=sel,
                        same_sign_survivors=surv, pooled_later_seasons=pooled, competitor_fit=base, final=final, have_2026=HAVE26)
    print(who, json.dumps(summary[who], indent=1)[:3000], flush=True)
    print(wide.sort_values("explore_p").head(15).round(3).to_string(), flush=True)
json.dump(summary, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
