"""'Umpire tax': runs a player lost (-) or was gifted (+) by calls that disagree with the ABS zone, before and after challenges.
For a batter: wrong balls help him (+price), wrong strikes hurt (-price). For pitcher and catcher the sign flips."""
import numpy as np, pandas as pd
from common import *
from lib import *
d = load2026()
d["bat_gift"] = np.where(d.wrong == 1, np.where(d.orig_strike == 1, -d.price, d.price), 0.0)           # umpire's original calls
fw = (d.final_strike != d.abs_strike)
d["bat_gift_final"] = np.where(fw, np.where(d.final_strike == 1, -d.price, d.price), 0.0)              # what stood after challenges
nm = pd.read_parquet(H / "scratch/challenges2026.parquet")
names = pd.concat([nm[["player_at_bat", "batter_name_flipped"]].set_axis(["id", "name"], axis=1), nm[["fielder_2", "catcher_name_flipped"]].set_axis(["id", "name"], axis=1),
                   nm[["pitcher", "pitcher_name_flipped"]].set_axis(["id", "name"], axis=1)]).drop_duplicates("id").set_index("id").name
frac = d.game_date.nunique() / 184
print(f"league: wrong calls gave batters {d.bat_gift.sum():+.0f} runs net on the umpire's calls ({d.bat_gift.abs().sum():.0f} gross), {d.bat_gift_final.sum():+.0f} net after challenges ({d.bat_gift_final.abs().sum():.0f} gross)")
for key, sign, mn, lab in (("batter", 1, 1000, "batter"), ("pitcher", -1, 1000, "pitcher"), ("fielder_2", -1, 4000, "catcher")):
    t = d.groupby(key).agg(n=("price", "size"), orig=("bat_gift", "sum"), final=("bat_gift_final", "sum")); t[["orig", "final"]] *= sign
    for c in ("orig", "final"): t[c] -= t.n * t[c].sum() / t.n.sum()
    ok = t.index[t.n >= mn * frac]
    h = d.groupby([key, "half"]).agg(n=("price", "size"), orig=("bat_gift", "sum"), final=("bat_gift_final", "sum")).unstack("half")
    T = t.loc[ok]
    print(f"\n{lab}: {len(ok)} players with {int(mn*frac)}+ called pitches. Umpire tax SD: {T.orig.std():.2f} runs on original calls, {T.final.std():.2f} after challenges")
    for c in ("orig", "final"):
        a = sign * h[(c, 0)].loc[ok] / h[("n", 0)].loc[ok]; b = sign * h[(c, 1)].loc[ok] / h[("n", 1)].loc[ok]; k = a.notna() & b.notna()
        print(f"   odd/even reliability ({c}): {fmt_r(boot_r(a[k], b[k]))}")
    T = T.assign(name=T.index.map(names)).sort_values("final")
    out = pd.concat([T.head(5), T.tail(5)])[["name", "n", "orig", "final"]].round(1); print(out.to_string(index=False)); out.to_csv(OUT / f"umpire_tax_{lab}.csv", index=False)
