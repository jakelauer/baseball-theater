"""R02 attack A2 (dev seasons only): write perturbed copies of the emulated extract, each one way the real 2026 Stats API
extract could differ from the emulation, for the FROZEN judge to read with --extract-dir.
  nospeedrows  - automatic balls/strikes not carried as pitch rows at all
  firstpitcher - matchup.pitcher means the PA's FIRST pitcher, not the last
  fcsl         - live classifier puts each pitcher-game's slowest cutters (< median - 1.0) in SL and fastest sliders
                 (> median + 1.0, SL only) in FC: speed-dependent FC/SL boundary
  ffsi5        - 5% of FF/SI pitches swap label (for pitchers who throw both that game), at random
  fa3          - 3% of fastballs coded FA (generic fastball, not in R02's FB set), at random
  slowfa       - the slowest 3% of each pitcher-game's fastballs (by deviation from his type mean) coded FA:
                 the worst case, a classifier dropping slow fastballs
  miss5        - 5% of tracked pitches lose their speed at random
  outage       - 20% of games lose speed on one contiguous run of 8% of their pitches
  speedscale   - speed x 0.995 + 0.3 (startSpeed measured at a different point)
  rbi_noerr    - 7% of run-scoring PAs carry rbi 0 and the rest keep one less run when > 1 (RBI under-count)
  dup1         - 1% of pitch rows duplicated in place (e.g. a challenge logged as a second pitch event)
Run from the worktree root: python3 poc/analytics-team/verify/R02/attack/a2_perturb.py 2024"""
import os, sys
import numpy as np, pandas as pd

yr = int(sys.argv[1]); assert yr in (2023, 2024)
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = f"poc/analytics-team/pocs/R02/scratch/statsapi_emul_{yr}/all.parquet"
SAV = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
base = pd.read_parquet(SRC)
rng = np.random.default_rng(2024)


def write(name, x):
    d = os.path.join(HERE, "scratch", f"emul_{yr}_{name}")
    os.makedirs(d, exist_ok=True)
    x.to_parquet(os.path.join(d, "all.parquet"))
    print("wrote", name, len(x))


write("nospeedrows", base[base.speed.notna()])

s = pd.read_parquet(f"{SAV}{yr}.parquet", columns=["game_type", "game_pk", "at_bat_number", "pitch_number", "pitcher"])
s = s[s.game_type == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
assert len(s) == len(base) and (s.game_pk.values == base.game_pk.values).all()
x = base.copy(); x["pitcher"] = s.groupby(["game_pk", "at_bat_number"]).pitcher.transform("first").values
write("firstpitcher", x)

x = base.copy()
g = x.groupby(["game_pk", "pitcher", "pitch_type"]).speed.transform("median")
x.loc[(x.pitch_type == "FC") & (x.speed < g - 1.0), "pitch_type"] = "SL"
x.loc[(x.pitch_type == "SL") & (x.speed > g + 1.0), "pitch_type"] = "FC"
print("fcsl relabelled", int((x.pitch_type != base.pitch_type).sum()))
write("fcsl", x)

x = base.copy()
both = x[x.pitch_type.isin(["FF", "SI"])].groupby(["game_pk", "pitcher"]).pitch_type.nunique().rename("nb").reset_index()
x = x.merge(both, on=["game_pk", "pitcher"], how="left")
m = (x.nb == 2) & x.pitch_type.isin(["FF", "SI"]) & (rng.random(len(x)) < 0.05)
x.loc[m, "pitch_type"] = np.where(x.loc[m, "pitch_type"] == "FF", "SI", "FF")
write("ffsi5", x.drop(columns="nb"))

x = base.copy()
m = x.pitch_type.isin(["FF", "SI", "FC"]) & (rng.random(len(x)) < 0.03)
x.loc[m, "pitch_type"] = "FA"
write("fa3", x)

x = base.copy()
fb = x.pitch_type.isin(["FF", "SI", "FC"]) & x.speed.notna()
dev = x.speed - x.groupby(["game_pk", "pitcher", "pitch_type"]).speed.transform("mean")
q = dev[fb].groupby([x.game_pk[fb], x.pitcher[fb]]).transform(lambda v: v.quantile(0.03))
m = pd.Series(False, index=x.index); m[fb] = dev[fb] <= q
x.loc[m, "pitch_type"] = "FA"
print("slowfa relabelled", int(m.sum()))
write("slowfa", x)

x = base.copy()
x.loc[x.speed.notna() & (rng.random(len(x)) < 0.05), "speed"] = np.nan
write("miss5", x)

x = base.copy()
games = x.game_pk.unique()
hit = set(rng.choice(games, int(0.2 * len(games)), replace=False))
pos = x.groupby("game_pk").cumcount(); n = x.groupby("game_pk").game_pk.transform("size")
start = x.game_pk.map({gp: rng.random() * 0.92 for gp in hit})
m = x.game_pk.isin(hit) & (pos >= start * n) & (pos < (start + 0.08) * n)
x.loc[m, "speed"] = np.nan
write("outage", x)

x = base.copy(); x["speed"] = x.speed * 0.995 + 0.3
write("speedscale", x)

x = base.copy()
pa = x.drop_duplicates(["game_pk", "at_bat"])[["game_pk", "at_bat", "rbi"]].copy()
z = (pa.rbi > 0) & (rng.random(len(pa)) < 0.07)
pa.loc[z, "rbi"] = 0
pa.loc[~z & (pa.rbi > 1) & (rng.random(len(pa)) < 0.3), "rbi"] -= 1
x = x.drop(columns="rbi").merge(pa, on=["game_pk", "at_bat"], how="left")
write("rbi_noerr", x)

x = base[base.pitch_n > 0]
dup = x[rng.random(len(x)) < 0.01]
x = pd.concat([base, dup]).sort_values(["game_pk", "at_bat", "pitch_n"], kind="mergesort")
write("dup1", x)
