"""Framing before and under the challenge system.
One simple method for 2024, 2025 and 2026: a binned, smoothed strike-probability map (location within the batter's zone,
by batter side, plus a per-count shift), cross-fitted on odd/even game days. A catcher's framing = sum over his taken
pitches of (called strike - expected) x count price. In 2026 it is computed three ways:
  orig  = the umpire's call;  bat = after batters' successful challenges take strikes back;  final = after all challenges."""
import numpy as np, pandas as pd
from common import *
from lib import *
price = count_prices()
NX, NZ = 34, 40

def add_map(y, call="orig_strike"):
    """Adds column p: cross-fitted expected strike probability."""
    y = y.copy()
    zn = (y.plate_z - y.zbot) / (y.ztop - y.zbot)
    y["xb"] = np.clip(np.floor((y.plate_x + 1.7) / 0.1), 0, NX - 1).astype(int); y["zb"] = np.clip(np.floor((zn + 0.7) / 0.06), 0, NZ - 1).astype(int)
    y["sb"] = (y.stand == "L").astype(int); y["cb"] = y.balls * 3 + y.strikes
    days = sorted(y.game_date.unique()); y["half"] = y.game_date.map({x: i % 2 for i, x in enumerate(days)})
    y["p"] = np.nan
    k = np.array([1, 2, 1.0]); K = np.outer(k, k)
    for h in (0, 1):
        tr = y[y.half != h]; te = y.half == h
        P = np.zeros((2, NX, NZ))
        for s in (0, 1):
            t = tr[tr.sb == s]
            num = np.zeros((NX + 2, NZ + 2)); den = np.zeros((NX + 2, NZ + 2))
            np.add.at(num, (t.xb.values + 1, t.zb.values + 1), t[call].values); np.add.at(den, (t.xb.values + 1, t.zb.values + 1), 1)
            sn = sum(K[i, j] * num[i:i + NX, j:j + NZ] for i in range(3) for j in range(3)); sd = sum(K[i, j] * den[i:i + NX, j:j + NZ] for i in range(3) for j in range(3))
            P[s] = (sn + 0.5 * 0.3) / (sd + 0.5)
        p0 = np.clip(P[tr.sb.values, tr.xb.values, tr.zb.values], 1e-4, 1 - 1e-4); l0 = np.log(p0 / (1 - p0))
        shift = np.zeros(12)
        for c in range(12):                       # per-count shift on the log-odds scale (zone shrinks with 2 strikes, grows with 3 balls)
            m = tr.cb.values == c; b = 0.0
            for _ in range(25):
                q = sigmoid(l0[m] + b); b += (tr[call].values[m] - q).sum() / max((q * (1 - q)).sum(), 1e-9)
            shift[c] = b
        pt = np.clip(P[y.sb.values[te], y.xb.values[te], y.zb.values[te]], 1e-4, 1 - 1e-4)
        y.loc[te, "p"] = sigmoid(np.log(pt / (1 - pt)) + shift[y.cb.values[te]])
    y["price"] = price.reindex(pd.MultiIndex.from_arrays([y.balls, y.strikes])).values
    return y

def catcher_table(y, calls):
    out = {}
    for h in (0, 1, None):
        g = y if h is None else y[y.half == h]
        t = g.groupby("fielder_2").agg(takes=("p", "size"))
        for nm, col in calls.items():
            t[nm] = ((g[col] - g.p) * g.price).groupby(g.fielder_2).sum()
            t[nm] -= t.takes * ((g[col] - g.p) * g.price).sum() / len(g)       # centre: the average catcher is zero
        out[h] = t
    return out

def summarise(tabs, col, lab, frac=1.0):
    T = tabs[None]; ok = T.index[T.takes >= 4000 * frac]
    a = tabs[0].reindex(ok); b = tabs[1].reindex(ok)
    ra = (a[col] / a.takes); rb = (b[col] / b.takes); w = T.takes.loc[ok]
    r = boot_r(ra, rb, w)
    def tsd(idx):
        cov = np.cov(ra.iloc[idx], rb.iloc[idx], aweights=w.iloc[idx])[0, 1]; return np.sqrt(max(cov, 0)) * 8000
    n = len(ok); bs = [tsd(RNG.integers(0, n, n)) for _ in range(2000)]
    sd_obs = (T[col].loc[ok] / T.takes.loc[ok] * 8000).std()
    print(f"{lab:34s} catchers {n:3d} | observed SD per 8,000 takes {sd_obs:5.2f} runs | repeatable (true) SD {tsd(np.arange(n)):5.2f} [{np.percentile(bs,2.5):.2f}, {np.percentile(bs,97.5):.2f}] | odd/even {fmt_r(r)}")
    return tsd(np.arange(n)), bs, sd_obs

Y = {}
for yr in (2024, 2025):
    y = pd.read_parquet(H / f"scratch/called{yr}.parquet")
    z = y.groupby("batter")[["sz_top", "sz_bot"]].mean().rename(columns={"sz_top": "ztop", "sz_bot": "zbot"})
    y = y.join(z, on="batter").dropna(subset=["ztop", "zbot"])
    Y[yr] = add_map(y)
d = pd.read_parquet(H / "scratch/called2026.parquet"); d = d[d.abs_game].copy()
frac = d.game_date.nunique() / 184
d["ztop"] = d.sz_top; d["zbot"] = d.sz_bot
d = add_map(d)
d["fixed"] = ((d.chal == 1) & (d.ot == 1)).astype(int)
d["bat_call"] = np.where((d.chal == 1) & (d.ot == 1) & (d.orig_strike == 1), 0, d.orig_strike)   # strikes taken back by batters
Y[2026] = d
print("== framing spread, same method every year (runs per 8,000 taken pitches; 4,000+ takes, scaled if the season is partial)")
T = {}; S = {}
for yr in (2024, 2025):
    T[yr] = catcher_table(Y[yr], {"fr": "orig_strike"}); S[yr] = summarise(T[yr], "fr", f"{yr} umpire's call")
T[2026] = catcher_table(d, {"fr_orig": "orig_strike", "fr_bat": "bat_call", "fr_final": "final_strike"})
for col, lab in (("fr_orig", "2026 umpire's original call"), ("fr_bat", "2026 after batters' challenges"), ("fr_final", "2026 final call (all challenges)")):
    S[col] = summarise(T[2026], col, lab, frac)
def ratio(a, b):
    r = np.array(S[a][1]) / np.maximum(np.array(S[b][1]), 1e-9); return S[a][0] / S[b][0], np.percentile(r, 2.5), np.percentile(r, 97.5)
print("\nrepeatable-SD ratios [95% bootstrap over catchers, seasons resampled independently]:")
for a, b in (("fr_orig", 2025), ("fr_bat", "fr_orig"), ("fr_bat", 2025), ("fr_final", 2025), (2025, 2024)):
    print(f"   {a} / {b}: %.2f [%.2f, %.2f]" % ratio(a, b))

print("\n== year to year (rate per take, 2,000+ takes each year)")
def y2y(A, ca, B, cb, fa=1.0, fb=1.0):
    a = A[None]; b = B[None]; a = a[a.takes >= 2000 * fa]; b = b[b.takes >= 2000 * fb]; j = a.join(b, lsuffix="_a", rsuffix="_b", how="inner")
    return boot_r(j[ca + ("_a" if ca == cb else "")] / j.takes_a, j[cb + ("_b" if ca == cb else "")] / j.takes_b)
print("2024 -> 2025:", fmt_r(y2y(T[2024], "fr", T[2025], "fr")))
for col in ("fr_orig", "fr_bat", "fr_final"): print(f"2025 -> 2026 {col}:", fmt_r(y2y(T[2025], "fr", T[2026], col, 1.0, frac)))

print("\n== where the 2026 framing goes, pitch level")
oz = d[(d.orig_strike == 1) & (d.abs_strike == 0)]; iz = d[(d.orig_strike == 0) & (d.abs_strike == 1)]
print(f"called strikes on pitches outside the ABS zone ('stolen' strikes): {len(oz)} ({len(oz)/d.game_pk.nunique():.2f}/game), worth {oz.price.sum():.0f} runs; taken back by batters: {oz.fixed.sum()} = {oz.fixed.mean():.1%} of them, {(oz.fixed*oz.price).sum()/oz.price.sum():.1%} of their run value")
print(f"called balls on pitches inside the ABS zone (lost strikes): {len(iz)} ({len(iz)/d.game_pk.nunique():.2f}/game), worth {iz.price.sum():.0f} runs; restored by the defence: {iz.fixed.sum()} = {iz.fixed.mean():.1%}, {(iz.fixed*iz.price).sum()/iz.price.sum():.1%} of their run value")
dev = (d.orig_strike - d.p) * d.price
print(f"framing-relevant variance (sum of price^2 x p(1-p)) sits {((d.price**2*d.p*(1-d.p))[d.edge.abs()<2]).sum()/(d.price**2*d.p*(1-d.p)).sum():.1%} within 2 inches of the ABS edge")
t = T[2026][None]; ok = t.index[t.takes >= 4000 * frac]; t = t.loc[ok]
dl = (t.fr_bat - t.fr_orig) / t.takes; fo = t.fr_orig / t.takes
sl = np.polyfit(fo, dl, 1, w=np.sqrt(t.takes))[0]
n = len(t); bs = [np.polyfit(fo.iloc[i], dl.iloc[i], 1, w=np.sqrt(t.takes.iloc[i]))[0] for i in (RNG.integers(0, n, n) for _ in range(2000))]
print(f"per catcher: runs taken back by batters, regressed on his umpire-call framing: slope {sl:.3f} [{np.percentile(bs,2.5):.3f}, {np.percentile(bs,97.5):.3f}] (so {-sl:.0%} of framing is clawed back); r(orig, after-batters) = {np.corrcoef(t.fr_orig/t.takes, t.fr_bat/t.takes)[0,1]:.3f}")

print("\n== did umpires change? same batters' ABS zones applied to 2025 (batters seen in 2026 only)")
zabs = d.groupby("batter")[["sz_top", "sz_bot"]].first()
y = Y[2025].drop(columns=["ztop", "zbot"]).join(zabs, on="batter", rsuffix="_abs").dropna(subset=["sz_top_abs"])
y["edge"] = edge_dist(y.plate_x.values, y.plate_z.values, y.sz_top_abs.values, y.sz_bot_abs.values); y["abs_strike"] = (y.edge < 0).astype(int)
print(f"2025 called pitches to batters with a 2026 ABS zone: {len(y)} of {len(Y[2025])}")
bins = [-99, -3, -2, -1, -.5, 0, .5, 1, 2, 3, 99]
cmp = pd.DataFrame({"2025 strike rate": y.groupby(pd.cut(y.edge, bins)).orig_strike.mean(), "2026 umpire": d.groupby(pd.cut(d.edge, bins)).orig_strike.mean(),
                    "2026 final": d.groupby(pd.cut(d.edge, bins)).final_strike.mean(), "n 2025": y.groupby(pd.cut(y.edge, bins)).size(), "n 2026": d.groupby(pd.cut(d.edge, bins)).size()})
print(cmp.round(3).to_string()); cmp.round(4).to_csv(OUT / "edge_strike_rates.csv")
for lab, g, col in (("2025", y, "orig_strike"), ("2026 umpire", d, "orig_strike"), ("2026 final", d, "final_strike")):
    wr = (g[col] != g.abs_strike); print(f"{lab:12s} calls that disagree with the ABS zone: {wr.mean():.2%} of called pitches ({wr.sum()/g.game_pk.nunique():.2f}/game); overall called-strike rate {g[col].mean():.3f}")
print("\ncontestable calls: mean p(1-p) per called pitch (the room framing has):", {yr: round(float((Y[yr].p * (1 - Y[yr].p)).mean()), 4) for yr in Y})

fr = pd.DataFrame({"fr_rate_2025": T[2025][None].query("takes>=2000").eval("fr/takes"), "fr_rate_2026_orig": T[2026][None].query(f"takes>={2000*frac}").eval("fr_orig/takes")})
fr.index.name = "catcher"; fr.to_csv(H / "scratch/framing_catchers.csv")

print("\n== check: earlier seasons re-done with the same fixed ABS zone per batter that 2026 uses (batters seen in 2026 only)")
za = zabs.rename(columns={"sz_top": "ztop", "sz_bot": "zbot"})
for yr in (2024, 2025):
    full = pd.read_parquet(H / f"scratch/called{yr}.parquet"); y = full.join(za, on="batter").dropna(subset=["ztop"])
    summarise(catcher_table(add_map(y), {"fr": "orig_strike"}), "fr", f"{yr} with 2026 ABS zones ({len(y)/len(full):.0%} of pitches)", len(y) / len(full))
