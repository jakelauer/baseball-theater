"""R02 attack A4 (dev seasons only): the lead beyond the +-4 cap, a clean within-game shuffle, and cold/early/late season.
Run from the worktree root: python3 poc/analytics-team/verify/R02/attack/a4_lead_night.py 2024"""
import sys
sys.path.insert(0, "poc/analytics-team/pocs/R02")
import numpy as np, pandas as pd
import r02 as R

yr = int(sys.argv[1]); assert yr in (2023, 2024)
SAV = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
d, _ = R.speed_quality(R.load_extract(R.extract_dir(yr)))
S = R.build(d)
P = S["pin"].copy()
sc = R.half_scores(d)
P = P.merge(sc[["game_pk", "inning", "top", "lead_fld"]].rename(columns={"lead_fld": "lead_raw"}), on=["game_pk", "inning", "top"], how="left")
L, Sh = R.arms(P.sit.values)
cf = R.cells(P, True)


def show(lab, r, k=1.0, u=" mph"):
    print("  %-62s %s" % (lab, R.fmt(r, k, u)))


base = (P.inning.clip(upper=7).astype(str) + "_" + (P["first"] // 15).clip(upper=6).astype(str) + "_" + (P.prev_npit // 8).clip(upper=4).astype(int).astype(str))
print("  long arm: share with |lead| >= 5: %.3f, short arm: %.3f" % ((P.lead_raw[L].abs() >= 5).mean(), (P.lead_raw[Sh].abs() >= 5).mean()))
for cap in (4, 8, 99):
    c = (base + "_" + P.lead_raw.fillna(0).clip(-cap, cap).astype(int).astype(str)).values
    show(f"primary with the lead capped at +-{cap}", R.matched_diff(P, "mid_p1", L, Sh, c))
for lab, m in (("lead <= -3", P.lead_raw <= -3), ("lead -2..+2", P.lead_raw.abs() <= 2), ("lead >= +3", P.lead_raw >= 3),
               ("lead +3..+4 only", P.lead_raw.between(3, 4)), ("tied", P.lead_raw == 0)):
    m = m.values
    show(f"by lead at his first pitch: {lab}", R.matched_diff(P, "mid_p1", L & m, Sh & m, cf))
# the sit's own runs: scoreless (S3), 1 run, 2+ runs
for lab, m in (("sit runs 0 (S3)", P.sit_runs == 0), ("sit runs 1", P.sit_runs == 1), ("sit runs 2+", P.sit_runs >= 2)):
    m = m.values
    show(f"by runs in the sit: {lab}", R.matched_diff(P, "mid_p1", L & m, Sh & m, cf))
# does a lead (not a sit) move pitch 1? lead_raw slope among SHORT sits only, within inning x pitch count cells
m = Sh & np.isfinite(P.mid_p1.values)
for lab, mm in (("short sits, lead >= +5", P.lead_raw >= 5), ("short sits, lead 0..+2", P.lead_raw.between(0, 2))):
    print("  %-62s mean pitch-1 deviation %+.3f (n %d)" % (lab, P.mid_p1[m & mm.values].mean(), (m & mm.values).sum()))

# clean within team-game shuffle: a derangement-like shuffle, rows that keep their own sit are dropped
rng = np.random.default_rng(5)
grp = P.groupby(["game_pk", "top"]).indices
vv = P.mid_p1.values; ok = np.isfinite(vv)
ests = []
for _ in range(40):
    sp = P.sit.values.astype(float).copy(); src = np.arange(len(P))
    for idx in grp.values():
        if len(idx) > 1:
            pi = rng.permutation(idx); sp[idx] = P.sit.values[pi]; src[idx] = pi
    sp[src == np.arange(len(P))] = np.nan
    l_, s_ = R.arms(sp)
    w, kt = R.cellw(cf[l_ & ok], cf[s_ & ok])
    ests.append(vv[l_ & ok][kt].mean() - np.sum(vv[s_ & ok] * w) / w.sum())
print("  sit shuffled within team-game, own sit excluded (40 shuffles): mean %+.3f, sd %.3f" % (np.mean(ests), np.std(ests)))

# season timing (cold April/May and September) and park
s = pd.read_parquet(f"{SAV}{yr}.parquet", columns=["game_type", "game_pk", "game_date", "home_team"])
s = s[s.game_type == "R"].drop_duplicates("game_pk")
s["mon"] = pd.to_datetime(s.game_date).dt.month
P = P.merge(s[["game_pk", "mon", "home_team"]], on="game_pk", how="left")
for lab, m in (("Mar-May", P.mon <= 5), ("Jun-Aug", P.mon.between(6, 8)), ("Sep-Oct", P.mon >= 9)):
    m = m.values
    show(f"by month: {lab}", R.matched_diff(P, "mid_p1", L & m, Sh & m, cf))
print("  long-sit share of pitcher-innings by month bucket:", P.assign(l=L).groupby(pd.cut(P.mon, [0, 5, 8, 12])).l.mean().round(3).to_dict())
DOME = {"TB", "TOR", "MIL", "HOU", "ARI", "SEA", "MIA", "TEX"}
for lab, m in (("roofed parks", P.home_team.isin(DOME)), ("open-air parks", ~P.home_team.isin(DOME))):
    m = m.values
    show(f"by park: {lab}", R.matched_diff(P, "mid_p1", L & m, Sh & m, cf))
cm = np.char.add(cf.astype(str), "_" + pd.cut(P.mon, [0, 5, 8, 12], labels=["a", "b", "c"]).astype(str).values)
show("+ month bucket in the cell", R.matched_diff(P, "mid_p1", L, Sh, cm))
