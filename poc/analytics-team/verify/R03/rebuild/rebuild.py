"""R03 blind rebuild from PREREG prose only. Usage: python3 rebuild.py <2023|2024>. Dev seasons only."""
import sys, numpy as np, pandas as pd
season = int(sys.argv[1]); assert season in (2023, 2024)
PITCH = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
LIB = "/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/lib"
sys.path.insert(0, LIB)
from harness import prior_cum
from pitches import GROUP
CLS = {"FB": 0, "BR": 1, "OS": 2}
COLS = ["game_type", "game_date", "game_pk", "at_bat_number", "pitch_number", "pitcher", "batter", "stand", "balls", "strikes",
        "pitch_type", "description", "zone", "launch_speed", "outs_when_up", "on_1b", "on_2b", "on_3b"]
HALF, K_SHRINK = 32.0, 50.0
frames = []
for y in range(2023, season + 1):
    f = pd.read_parquet(f"{PITCH}{y}.parquet", columns=COLS)
    frames.append(f[f.game_type == "R"].drop(columns="game_type"))
d = pd.concat(frames, ignore_index=True)
d["date"] = (pd.to_datetime(d.game_date) - pd.Timestamp("2023-01-01")).dt.days.astype(int)
d["yr"] = pd.to_datetime(d.game_date).dt.year
d = d.sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
d["cls"] = d.pitch_type.map(GROUP).map(CLS)
d["all"] = 0
d["side"] = (d.stand == "R").astype(int)
d["cell"] = d.balls * 3 + d.strikes
d["bo"] = d.outs_when_up * 8 + d.on_1b.notna() * 1 + d.on_2b.notna() * 2 + d.on_3b.notna() * 4
# ---- usage norm (earlier days only), per class
has = d.cls.notna().to_numpy()
w = np.exp2(d.date.to_numpy() / HALF)
norm = {}
for c in range(3):
    ind = (d.cls == c).to_numpy()
    # league share in count x side cell, earlier days
    ls, ln = prior_cum(d, ["cell", "side"], "date", mask=ind)  # placeholder count of class
    _, lt = prior_cum(d, ["cell", "side"], "date", mask=has)
    lg = np.where(lt > 0, ln / np.maximum(lt, 1), 1 / 3)
    _, bn = prior_cum(d, ["bo"], "date", mask=ind); _, bt = prior_cum(d, ["bo"], "date", mask=has)
    _, an = prior_cum(d, ["all"], "date", mask=ind); _, at = prior_cum(d, ["all"], "date", mask=has)
    shift = np.where(bt > 0, bn / np.maximum(bt, 1), 0) - np.where(at > 0, an / np.maximum(at, 1), 0)
    d["_wi"] = np.where(ind, w, 0.0); d["_wa"] = np.where(has, w, 0.0)
    si, _ = prior_cum(d, ["pitcher", "cell", "side"], "_wi")
    sa, _ = prior_cum(d, ["pitcher", "cell", "side"], "_wa")
    dec = np.exp2(-d.date.to_numpy() / HALF)
    num, den = si * dec, sa * dec
    n = (num + K_SHRINK * lg) / (den + K_SHRINK)
    norm[c] = np.clip(n + shift, 0, 1)
# ---- units
g = d.groupby(["game_pk", "at_bat_number"], sort=False)
d["nxt_cls"] = g.cls.shift(-1)
d["prev1"] = g.cls.shift(1); d["prev2"] = g.cls.shift(2)
d["pn"] = d.pitch_number
d["isf2"] = ((d.description == "foul") & (d.strikes == 2)).astype(int)
# earlier two-strike fouls in PA
d["ef"] = g.isf2.cumsum() - d.isf2
# same-class looks so far: earlier pitches in PA of same class as this pitch's class
d["looks"] = 0; d["run"] = 1
for c in range(3):
    ic = (d.cls == c).astype(int); d["_ic"] = ic
    cs = d.groupby(["game_pk", "at_bat_number"], sort=False)._ic.cumsum() - ic
    d["looks"] = np.where(d.cls == c, cs, d["looks"])
# run length of same class ending at pitch (including it)
key = (d.cls != d.prev1) | d.cls.isna() | d.prev1.isna()
d["_blk"] = key.cumsum()
d["run"] = d.groupby("_blk").cumcount() + 1
u = d[(d.yr == season) & (d.description == "foul") & (d.strikes == 2) & d.cls.notna() & d.nxt_cls.notna()].copy()
idx = u.index.to_numpy()
u["rep"] = (u.nxt_cls == u.cls) * 100.0
u["nrm"] = np.choose(u.cls.astype(int).to_numpy(), [norm[0][idx], norm[1][idx], norm[2][idx]])
u["ubin"] = np.digitize(u.nrm, [.2, .3, .4, .5, .65])
u["zone"] = u.zone.fillna(0).astype(int)
u["prevsame"] = np.where(u.prev1.isna(), 2, (u.prev1 == u.cls).astype(int))
u["st"] = pd.factorize(((u.cls.astype(int) * 4 + u.balls) * 100 + u.zone) * 100 + u.prevsame * 10 + u.ubin)[0]
ls_ = u.launch_speed
u["arm"] = np.select([ls_.isna(), ls_ >= 95, ls_ <= 75], ["noev", "loud", "soft"], "med")
fill = u.launch_speed.notna().mean()
u["pn_c"] = u.pn.clip(upper=10) - 1  # 0-based, cap 9
def dm(col, cap, lo=0):
    v = u[col].clip(upper=cap).astype(int); return {f"{col}{k}": (v == k).astype(float).to_numpy() for k in range(lo + 1, cap + 1)}
H = {}
H.update(dm("looks", 3)); H.update({f"run{k}": (u.run.clip(upper=3) == k).astype(float).to_numpy() for k in (2, 3)})
H.update({f"pn{k}": (u.pn_c.clip(0, 9) == k).astype(float).to_numpy() for k in range(1, 10)})
H.update(dm("ef", 3))
HNOLOOK = {k: v for k, v in H.items() if not (k.startswith("looks") or k.startswith("run"))}
u["pl"] = np.where(u.prev2.isna(), np.nan, (u.prev2 == u.cls) * 100.0)

def absorb(M, codes, iters=300, tol=1e-9):
    M = M.copy()
    for _ in range(iters):
        mx = 0
        for cd in codes:
            n = cd.max() + 1; cnt = np.bincount(cd, minlength=n)
            for j in range(M.shape[1]):
                m = np.bincount(cd, weights=M[:, j], minlength=n) / cnt
                M[:, j] -= m[cd]; mx = max(mx, np.abs(m).max())
        if mx < tol: break
    return M

def fe_ols(df, yname, xcols, extra):
    df = df[df[yname].notna()].copy()
    keep = np.ones(len(df), bool)
    while True:
        sub = df[keep]
        bad = np.zeros(len(df), bool)
        for k in ("st", "pitcher", "batter"):
            vc = sub[k].map(sub[k].value_counts()); b = pd.Series(False, index=df.index); b.loc[sub.index] = (vc == 1).to_numpy(); bad |= b.to_numpy()
        if not bad.any(): break
        keep &= ~bad
    df = df[keep]; rows = np.flatnonzero(df.index.isin(df.index))
    pos = pd.Series(np.arange(len(u)), index=u.index).loc[df.index].to_numpy()
    X = np.column_stack([xcols[c][pos] if isinstance(xcols[c], np.ndarray) else xcols[c] for c in xcols]) if False else None
    cols = {}
    for k, v in extra.items(): cols[k] = v(df)
    for k, v in H_use.items(): cols[k] = v[pos]
    names = list(cols); X = np.column_stack([cols[k] for k in names]); y = df[yname].to_numpy(float)
    codes = [pd.factorize(df[k])[0] for k in ("st", "pitcher", "batter")]
    Z = absorb(np.column_stack([y, X]), codes)
    yt, Xt = Z[:, 0], Z[:, 1:]
    keepc = Xt.std(0) > 1e-9; Xt = Xt[:, keepc]; names = [n for n, k in zip(names, keepc) if k]
    XtX = Xt.T @ Xt; Xi = np.linalg.pinv(XtX); b = Xi @ Xt.T @ yt; e = yt - Xt @ b
    gid = pd.factorize(df.game_pk)[0]; G = gid.max() + 1; N = len(df)
    S = np.zeros((Xt.shape[1],) * 2)
    sc = np.zeros((G, Xt.shape[1])); np.add.at(sc, gid, Xt * e[:, None])
    S = sc.T @ sc
    Kabs = sum(c.max() + 1 for c in codes) - 2 + Xt.shape[1]
    V = Xi @ S @ Xi * G / (G - 1) * (N - 1) / (N - Kabs)
    return dict(names=names, b=b, V=V, N=N)

def contrast(r, a, bn=None):
    i = r["names"].index(a); est = r["b"][i]; v = r["V"][i, i]
    if bn:
        j = r["names"].index(bn); est -= r["b"][j]; v = v + r["V"][j, j] - 2 * r["V"][i, j]
    se = np.sqrt(v); return est, est - 1.96 * se, est + 1.96 * se

def run(sel, extra, y="rep", Hd=None):
    global H_use; H_use = Hd or H
    return fe_ols(u[sel], y, None, extra)
L = lambda df: (df.arm == "loud").to_numpy(float)
M = lambda df: (df.arm == "med").to_numpy(float)
NE = lambda df: (df.arm == "noev").to_numpy(float)
print(f"season {season} units {len(u)} fill {fill:.3f}")
r = run(u.arm.isin(["loud", "soft"]), {"loud": L}); print("primary loud-soft N=%d  %.2f [%.2f, %.2f]" % ((r["N"],) + contrast(r, "loud")))
r = run(u.arm.isin(["noev", "soft"]), {"noev": NE}); print("gate2 noev-soft N=%d  %.2f [%.2f, %.2f]" % ((r["N"],) + contrast(r, "noev")))
r = run(u.arm.isin(["loud", "soft"]), {"loud": L}, y="pl", Hd=HNOLOOK); print("placebo2 loud-soft N=%d  %.2f [%.2f, %.2f]" % ((r["N"],) + contrast(r, "loud")))
r = run(u.arm.isin(["loud", "soft", "med"]), {"loud": L, "med": M})
print("dose loud-soft %.2f [%.2f, %.2f]" % contrast(r, "loud")); print("dose loud-med %.2f [%.2f, %.2f]" % contrast(r, "loud", "med")); print("dose med-soft %.2f [%.2f, %.2f]" % contrast(r, "med"))
