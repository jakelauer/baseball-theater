"""Power of the frozen rule when the neighbour terms are truly 0 (not the development's opposite-sign values).
Development season 2025 only. Uses develop.power unchanged; only the assumed neighbour truths differ.
  python3 poc/analytics-team/verify/C06/power_nb0.py
"""
import os, sys
os.environ.setdefault("OMP_NUM_THREADS", "1")
sys.path.insert(0, "/home/user/baseball-theater/.claude/worktrees/poc-analytics-team/poc/analytics-team/pocs/C06")
import c06, develop

d = c06.build(2025, "fine"); R = c06.analyze(d, B=1000, seed=6, full=True); del d
for thA, thB in ((0.0567, -0.1086), (0.04, -0.1086), (0.0567, -0.06)):
    for nbA, nbB, lab in ((-0.036, 0.038, "frozen assumption (pooled opposite-sign values)"), (0.0, 0.0, "neighbour truly 0"), (0.02, -0.03, "small same-sign neighbour")):
        p = develop.power(thA, thB, R, nbA, nbB)
        print(f"A={thA * 100:+.1f} B={thB * 100:+.1f} nbA={nbA * 100:+.1f} nbB={nbB * 100:+.1f} ({lab}): " + ", ".join(f"{k} {v:.3f}" for k, v in p.items()))
