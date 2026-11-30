"""Small feasibility probes for the hidden-contributions brainstorm.

Run from the worktree root: python3 -I poc/value-discovery/agents/brain-hidden/explore.py
Reads Retrosheet 2016-2019 play-by-play (read-only), prints base rates and
odd/even-game split-half reliabilities. No fitting; nothing is tuned.
Split: games are assigned by a seeded hash of gid, so the split is fixed.
"""
import zipfile, zlib
import numpy as np, pandas as pd

W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/retrosheet"
COLS = ["gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "pitches", "nump", "pa",
        "single", "double", "triple", "hr", "walk", "k", "hbp", "ground", "bip", "gdp", "roe", "sh",
        "outs_pre", "br1_pre", "br2_pre", "br3_pre", "br1_post", "br2_post", "br3_post",
        "run_b", "run1", "run2", "run3", "f2", "f9", "f8", "f7", "loc", "event", "date", "gametype",
        "sb2", "cs2", "pko1", "wp", "pb", "e1", "e2", "e3", "e4", "e5", "e6", "bathand", "lp"]

def load(y):
    with zipfile.ZipFile(f"{W}/{y}plays.zip") as z:
        with z.open(f"{y}plays.csv") as f:
            d = pd.read_csv(f, usecols=COLS, dtype=str, low_memory=False)
    d = d[d.gametype == "regular"]
    for c in ["inning", "nump", "pa", "single", "double", "triple", "hr", "walk", "k", "hbp", "ground", "bip",
              "gdp", "roe", "sh", "outs_pre", "sb2", "cs2", "pko1", "wp", "pb", "lp"] + [f"e{i}" for i in range(1, 7)]:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0)
    d["season"] = y
    return d

def half(g):
    return g.map(lambda s: zlib.crc32(s.encode()) & 1)

def splitr(df, key, num, den, mind):
    """Split-half r of num/den per key between odd and even games (by hash)."""
    a = df.groupby([key, "h"])[[num, den]].sum().unstack("h").fillna(0)
    ok = (a[(den, 0)] >= mind) & (a[(den, 1)] >= mind)
    a = a[ok]
    r0 = a[(num, 0)] / a[(den, 0)]
    r1 = a[(num, 1)] / a[(den, 1)]
    return len(a), np.corrcoef(r0, r1)[0, 1]

d = pd.concat([load(y) for y in (2016, 2017, 2018, 2019)], ignore_index=True)
d["h"] = half(d.gid)
d["pitches"] = d.pitches.fillna("")
print("rows", len(d))

def occ(c):
    return d[c].notna() & (d[c] != "")

on1 = occ("br1_pre"); on2 = occ("br2_pre"); on3 = occ("br3_pre")

# Strip pitch modifiers that are not pitches. Retrosheet pitch codes: 1/2/3 pickoff throw by pitcher,
# +1 etc catcher pickoff, P pitchout, F foul, etc. '.' marks a non-batter play.
ps = d.pitches
d["pko_thr"] = ps.str.count(r"(?<!\+)[1]")          # pitcher throws to first
d["pitchout"] = ps.str.count("P")
d["n_pitch"] = ps.str.replace(r"[^A-Z]", "", regex=True).str.replace("N", "").str.len()

# 1) Runner on first, second open: throws over per PA, by runner and by pitcher
m = on1 & ~on2
sub = d[m].copy(); sub["one"] = sub.pa  # opportunities = PAs; throws/attempts summed over all rows incl. non-PA steal rows
sub["runner"] = sub.br1_pre
print("\n[1] runner on 1st, 2nd open, per PA: throws to first %.3f, pitchouts %.4f, PAs %d" % (sub.pko_thr.sum()/sub.one.sum(), sub.pitchout.sum()/sub.one.sum(), sub.one.sum()))
print("    split-half r throws/PA by runner (>=40 PA each half): n=%d r=%.2f" % splitr(sub, "runner", "pko_thr", "one", 40))
print("    split-half r throws/PA by pitcher (>=40): n=%d r=%.2f" % splitr(sub, "pitcher", "pko_thr", "one", 40))
# steal attempts per PA with runner on 1st 2nd open, by pitcher (attempt suppression)
sub["att"] = ((sub.sb2 + sub.cs2) > 0).astype(int)
print("    attempt rate %.3f; split-half r attempts/PA by pitcher: n=%d r=%.2f" % ((sub.att.sum()/sub.one.sum(),) + splitr(sub, "pitcher", "att", "one", 40)))
print("    split-half r attempts/PA by catcher: n=%d r=%.2f" % splitr(sub, "f2", "att", "one", 80))
# does batter do better with heavy throw-over? batter wOBA-ish proxy by throws
sub["onbase"] = ((sub.single + sub.double + sub.triple + sub.hr + sub.walk + sub.hbp) > 0).astype(int)
print("    batter on-base rate by throws in PA:", sub[sub.pa==1].groupby(sub.pko_thr.clip(upper=3)).onbase.agg(["mean", "size"]).round(3).to_dict())

# 2) Right-side hole: ground-ball hits to right side with runner held (on1, 2nd open) vs bases empty, LHB/RHB
gb = d[(d.ground == 1) & (d.bip == 1)].copy()
gb["hit"] = ((gb.single + gb.double + gb.triple) > 0).astype(int)
gb["held"] = (on1 & ~on2)[gb.index]
gb["emp"] = (~on1 & ~on2 & ~on3)[gb.index]
gb["right"] = gb["loc"].fillna("").str.match(r"^(3|4|34|3D|4D|34D|4M|3S|4S|34S)")
for hand in "LR":
    g = gb[gb.bathand == hand]
    print("\n[2] %sHB grounders: hit rate held=%.3f (n=%d) empty=%.3f (n=%d); share hit right side held=%.3f empty=%.3f" % (
        hand, g[g.held].hit.mean(), g.held.sum(), g[g.emp].hit.mean(), g.emp.sum(), g[g.held].right.mean(), g[g.emp].right.mean()))

# 3) Outfield arm freeze: single, runner on 1st, 2nd open, to RF (loc starts with 9): runner reaches 3rd or scores?
print("    loc filled share: %.2f" % (d["loc"].fillna("") != "").mean())
s9 = d[(d.single == 1) & on1 & ~on2 & d.event.fillna("").str.match(r"^S9") & (d.outs_pre < 2)].copy()
r1 = s9.br1_pre
s9["adv"] = ((s9.br3_post == r1) | (s9.run1.fillna("") == r1)).astype(int)
s9["one"] = 1
print("\n[3] single to RF, runner on 1st, <2 out: first-to-third rate %.3f, n=%d" % (s9.adv.mean(), len(s9)))
print("    split-half r by RF (>=12 chances each half): n=%d r=%.2f" % splitr(s9, "f9", "adv", "one", 25))

# 4) Two-strike foul-offs per PA by batter, and pitches per PA reliability
def twostrike_fouls(s):
    s = s.replace("N", "")
    st = 0; f2 = 0
    for ch in s:
        if ch in "CSKMLOQT":
            st = min(st + 1, 2) if ch not in "LOT" else st + 1
        elif ch in "FR":
            if st >= 2: f2 += 1
            else: st += 1
    return f2
pa = d[d.pa == 1].copy()
pa["f2"] = pa.pitches.map(twostrike_fouls)
pa["one"] = 1
print("\n[4] PA: pitches/PA %.2f; two-strike fouls/PA %.3f" % (pa.n_pitch.mean(), pa.f2.mean()))
print("    split-half r pitches/PA by batter (>=150 PA each half): n=%d r=%.2f" % splitr(pa, "batter", "n_pitch", "one", 150))
print("    split-half r 2-strike fouls/PA by batter: n=%d r=%.2f" % splitr(pa, "batter", "f2", "one", 150))

# 5) Starter exit: per game-side, pitches seen by the batting team in innings 1-5 vs innings the starter lasted
pa["inn"] = pa.inning.astype(int)
first = pa.groupby(["gid", "top_bot"]).pitcher.transform("first")
pa["vs_starter"] = (pa.pitcher == first).astype(int)
g = pa.groupby(["gid", "top_bot"]).agg(pitches=("n_pitch", "sum"), pa_vs_st=("vs_starter", "sum"), pa=("one", "sum"))
pa["early"] = pa.inn <= 3
gg = pa[pa.early].groupby(["gid", "top_bot"]).agg(p3=("n_pitch", "sum"), pa3=("one", "sum"))
g = g.join(gg)
g["ppa3"] = g.p3 / g.pa3
print("\n[5] game-side: corr(pitches/PA in innings 1-3, share of PA faced vs starter) = %.2f, n=%d" % (np.corrcoef(g.ppa3, g.pa_vs_st / g.pa)[0, 1], len(g)))

# 6) catcher: WP+PB per pitch with runners on, reliability
ro = d[(on1 | on2 | on3)].copy()
ro["wpb"] = ro.wp + ro.pb
print("\n[6] WP+PB per event w/ runners on: %.4f" % ro.wpb.mean())
ro["npc"] = ro.n_pitch
print("    split-half r (WP+PB)/pitch by catcher (>=1500 pitches each half): n=%d r=%.2f" % splitr(ro, "f2", "wpb", "npc", 1500))
print("    split-half r (WP+PB)/pitch by pitcher (>=600): n=%d r=%.2f" % splitr(ro, "pitcher", "wpb", "npc", 600))

# 7) Throwing errors induced by batter-runner on grounders to SS/3B/2B
gbi = gb[gb["loc"].fillna("").str.match(r"^(5|6|56|4)")].copy()
gbi["te"] = gb.event.fillna("").str.contains(r"E[3-6]/TH|E[3-6]/T").astype(int)[gbi.index] if False else gbi.event.fillna("").str.contains(r"/TH").astype(int)
gbi["one"] = 1
print("\n[7] IF grounders: throwing-error rate %.4f n=%d" % (gbi.te.mean(), len(gbi)))
print("    split-half r by batter (>=60 grounders each half): n=%d r=%.2f" % splitr(gbi, "batter", "te", "one", 60))
print("    split-half r IF infield-hit rate by batter: n=%d r=%.2f" % splitr(gbi, "batter", "hit", "one", 60))
