"""R01 power for one judge season, from the development bootstrap (2023 and 2024 Statcast only).

  python3 poc/analytics-team/pocs/R01/power.py

For each development season, the bootstrap draws of each frozen number are re-centred on the pooled 2023-2024
estimate (the "true effect equals the development estimate" case) and the frozen pass rule is applied to each
draw, using that season's bootstrap standard error for the interval. Test 1's two gaps share game resamples, so
their joint pass rate is read off the same draws. Assumes a judge season with about as many rematches as a
development season. One core, under 1.1 GB, under a minute.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rematch as R

res = {}
for y in (2023, 2024):
    T, pa, post, pre = R.season(y)
    res[y] = R.frozen_tests(T, post, pre, parts=("dose", "gradient", "hr"))
    del T, pa, post, pre


def recentred(name, y):
    r = res[y][name]; pooled = np.mean([res[z][name]["est"] for z in res])
    return r["draws"] - r["est"] + pooled, r["se"], pooled


print("Power on one judge season if the true effect equals the pooled 2023-2024 estimate")
for y in res:
    a, sa, pa_ = recentred(R.T1A, y); b, sb, pb = recentred(R.T1B, y)
    ok_a = (a <= R.DOSE_MARK) & (a + 1.96 * sa < 0); ok_b = b + 1.96 * sb < R.DOSE1_MARK
    strict_b = (b <= R.DOSE_MARK) & ok_b
    print(f" {y} draws (SE T1a {sa:.2f}, T1b {sb:.2f}; pooled T1a {pa_:+.2f}, T1b {pb:+.2f})")
    print(f"   T1a alone {np.mean(ok_a):.3f} | T1b alone (upper < 0) {np.mean(ok_b):.3f} | TEST 1 (both, frozen rule) {np.mean(ok_a & ok_b):.3f}"
          f" | if T1b also needed <= -4: {np.mean(ok_a & strict_b):.3f}")
    allg = np.ones(len(a), bool)
    for arm, mk in R.GRAD_MARKS.items():
        g, sg, pg = recentred(f"T2 {arm} minus walk", y); okg = (g <= mk) & (g + 1.96 * sg < 0); allg &= okg
        print(f"   T2 {arm:16s} pooled {pg:+6.2f} mark {mk:+.1f} SE {sg:.2f}: {np.mean(okg):.3f}")
    print(f"   TEST 2 (all three arms) {np.mean(allg):.3f}")
    for lab in ("fine", "coarse"):
        h, sh, ph = recentred(f"H home run minus loud out, {lab} cells, whole", y)
        print(f"   H ({lab} cells) pooled {ph:+.2f} SE {sh:.2f}: chance its interval excludes zero {np.mean(h + 1.96 * sh < 0):.3f}")
