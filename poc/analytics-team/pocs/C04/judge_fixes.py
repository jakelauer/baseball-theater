"""C04 judge fixes from the build verification (verify/C04/ATTACK.md and REBUILD.md), kept apart from retreat.py.

retreat.py stays byte-identical to its frozen version (sha256 f93dbf85...), because R01's frozen judge checks
that hash. Everything the fixes need is here and calls retreat.py's functions unchanged:
- load_cells: the matching cells, trimmed to 10-90% home-run rate for the no-spray primary (adversary fix 1);
- kish_ess, drop_heaviest_outs: how concentrated the loud-out arm's weight is (adversary fix 1);
- type_check: pitch types outside GROUP among thrown pitches, VOID above 2% (adversary fix 3);
- cluster_boot: the same bootstrap as retreat.game_boot, on any cluster column (pitcher-cluster read).
"""
import glob, os
import numpy as np, pandas as pd
import retreat as R

HR_RATE_TRIM = (0.10, 0.90)  # no-spray primary: pooled 2023-2024 HR rate strictly inside (at most 9 out-weight per HR)
TYPE_VOID = 0.02             # VOID if more than 2% of non-automatic pitches have a pitch type outside GROUP


def load_cells(spray, trim):
    """Frozen matching cells as strings. A cell is floor(exit speed / 2) x floor(launch angle / 3) (x spray bin).
    Its hr_rate in frozen/ is the home-run share among ALL 0-1-out triggers in that cell (home runs plus loud
    outs, 100+ mph, 15-45 degrees, with a spray bin for the spray file), pooled over 2023-2024 and counted BEFORE
    triggers with an empty window are dropped. The files keep 2% < hr_rate < 98%; `trim` keeps HR_RATE_TRIM."""
    c = pd.read_csv(os.path.join(R.FROZEN, "cells_spray.csv" if spray else "cells_nospray.csv"))
    if trim: c = c[(c.hr_rate > HR_RATE_TRIM[0]) & (c.hr_rate < HR_RATE_TRIM[1])]
    return c.cell.astype(str)


def _weights(T, size):
    return R.cell_weights(T._cell.to_numpy(), T.hr.to_numpy(), np.ones(len(T))) * T[size].to_numpy()


def kish_ess(T, size="n_post"):
    """Kish effective sample size of the loud-out arm under the real-sample weights (cell weight x size)."""
    w = _weights(T, size)[T.hr.to_numpy() == 0]
    return float(w.sum() ** 2 / (w ** 2).sum())


def drop_heaviest_outs(T, k=10, size="n_post"):
    """T without the k loud outs with the largest weight (cell weight x size); the caller's estimator then
    recomputes cell weights on what remains."""
    w = np.where(T.hr.to_numpy() == 0, _weights(T, size), -np.inf)
    drop = np.argsort(-w, kind="stable")[:k]
    S = T.drop(index=T.index[drop]).reset_index(drop=True)
    S["_cell"] = pd.factorize(S._cell)[0]
    return S


def cluster_boot(T, fn, B=1000, seed=4, cluster="game_pk"):
    """retreat.game_boot's procedure on any cluster column: numpy.random.default_rng(seed); each draw takes
    rng.integers(0, n_clusters, n_clusters) clusters with replacement, np.bincount turns them into row
    multiplicities, fn(multiplicities) recomputes the cell weights. With cluster="game_pk" it equals game_boot."""
    rng = np.random.default_rng(seed)
    code, uniq = pd.factorize(T[cluster])
    est = fn(np.ones(len(T)))
    draws = np.empty(B)
    for b in range(B):
        cnt = np.bincount(rng.integers(0, len(uniq), len(uniq)), minlength=len(uniq)).astype(float)
        try: draws[b] = fn(cnt[code])
        except (ZeroDivisionError, np.linalg.LinAlgError): draws[b] = np.nan
    lo, hi = np.nanpercentile(draws, [2.5, 97.5])
    return est, lo, hi, draws


def type_check(season, statsapi_dir=None):
    """Share of thrown (non-automatic) regular-season pitches whose pitch type is outside GROUP, and the five
    commonest such codes. Savant: automatic calls are descriptions starting "automatic". Stats API: call codes V
    and A, pitch_n > 0 rows only. Reads only pitch type and call, no outcome."""
    if statsapi_dir or season > 2025:
        fs = sorted(glob.glob(os.path.join(statsapi_dir or R.STATSAPI.format(season), "*.parquet")))
        s = pd.concat([pd.read_parquet(f).reindex(columns=["pitch_n", "pitch_type", "call"]) for f in fs], ignore_index=True)
        s = s[s.pitch_n > 0]
        auto = s.call.isin(["V", "A"]).to_numpy()
    else:
        s = pd.read_parquet(os.path.join(R.SAVANT, f"{season}.parquet"), columns=["game_type", "pitch_type", "description"])
        s = s[s.game_type == "R"]
        auto = s.description.astype(str).str.startswith("automatic").to_numpy()
    thrown = ~auto
    outside = thrown & pd.isna(s.pitch_type.map(R.GROUP)).to_numpy()
    top = pd.Series(s.pitch_type.to_numpy()[outside]).fillna("(none)").astype(str).value_counts().head(5).to_dict()
    return dict(share=float(outside.sum() / max(thrown.sum(), 1)), top=top)
