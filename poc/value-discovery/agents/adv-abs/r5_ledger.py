"""Adversarial check (5): walk the target's five-step conserving rule over every 2026 challenged pitch and every called
pitch, and assert the identities numerically.
  p = expected strike chance (cell means over inches-to-edge x region x batter side x count group, 2026 original calls)
  P = lab count price.  Defence 'call piece' and batter 'call piece' as the target's RESULT section 5 describes.
Two readings of the batting side on a defence-won challenge are tested:
  (R1) as written: batter's call piece stays on the ORIGINAL call, the -P goes on the batter's challenge line
  (R2) symmetric:  batter's call piece is recomputed on the FINAL call (mirror of step 2), no challenge-line debit
Scarcity (step 4): charge COST per lost challenge to the challenger; refund price x s1 to teammates who later face a wrong
call with none left (s1 = price-weighted share fixed by teams holding one, by inning group).
Run: nice -n 19 python3 poc/value-discovery/agents/adv-abs/r5_ledger.py"""
import pathlib, numpy as np, pandas as pd
ME = pathlib.Path("poc/value-discovery/agents/adv-abs")
d = pd.read_parquet(ME / "scratch/pitch26.parquet")
r = 1.45 / 12; hx = 8.5 / 12
dx = np.abs(d.plate_x) - hx; dzt = d.plate_z - d.sz_top; dzb = d.sz_bot - d.plate_z; dz = np.maximum(dzt, dzb)
out = np.hypot(np.maximum(dx, 0), np.maximum(dz, 0)); ins = np.minimum(np.maximum(dx, dz), 0)
d["eb"] = np.floor(((np.where(out > 0, out, ins) - r) * 12).clip(-6, 6) / 0.25).astype(int)
d["reg"] = np.select([(dx > 0) & (dz > 0), dx >= dz, dzt >= dzb], [0, 1, 2], 3); d["cg"] = np.select([d.strikes == 2, d.balls == 3], [0, 1], 2)
d["p"] = d.groupby(["eb", "reg", "stand", "cg"]).orig.transform(lambda s: (s.sum() + 0.5) / (len(s) + 1))
P = d.price.values; p = d.p.values; orig = d.orig.values; fin = d.final.values
bat_won = ((d.chal == 1) & (d.ot == 1) & (d.orig == 1)).values; def_won = ((d.chal == 1) & (d.ot == 1) & (d.orig == 0)).values
assert np.all(fin[bat_won] == 0) and np.all(fin[def_won] == 1)
# defence
D_call = np.where(bat_won, (0 - p) * P, (orig - p) * P)              # step 2 (exception for batter wins)
D_chal = np.where(def_won, P, 0.0)                                   # step 3, catcher / pitcher wins
# batting side, R1 and R2
B_call_R1 = -(orig - p) * P; B_chal_R1 = np.where(bat_won, P, 0.0) - np.where(def_won, P, 0.0)
B_call_R2 = np.where(def_won, -(1 - p) * P, -(orig - p) * P); B_chal_R2 = np.where(bat_won, P, 0.0)
truth = (fin - p) * P                                                 # what the final call is worth to the defence vs expectation
ch = d.chal.values == 1
print(f"challenged pitches walked: {ch.sum()} (batter wins {bat_won.sum()}, defence wins {def_won.sum()}); all called pitches: {len(d)}")
for nm, Bc, Bh in (("R1 as written", B_call_R1, B_chal_R1), ("R2 symmetric", B_call_R2, B_chal_R2)):
    mirror = np.abs((D_call + D_chal) + (Bc + Bh)).max()
    final_ok = np.abs((D_call + D_chal) - truth).max()
    comp_call = (D_call + Bc)[ch]; comp_chal = (D_chal + Bh)[ch]
    print(f"\n{nm}: max |defence + batting| per pitch = {mirror:.2e}; max |defence total - (final call - p) x P| = {final_ok:.2e}")
    print(f"   component mirror on challenged pitches: call pieces sum to {comp_call.sum():+.1f} runs, challenge lines to {comp_chal.sum():+.1f} (league)")
    print(f"   challenge-line totals: batters {Bh.sum():+.1f}, defences {D_chal.sum():+.1f};  batters debited on challenges they did not make: {(-np.minimum(Bh,0)).sum():.1f} runs")
# catcher-won: framing debit + challenge credit = same as the umpire calling the strike (no double count)?
cw = def_won
print(f"\ncatcher/pitcher wins: defence call piece + challenge line - (1-p)P: max abs {np.abs((D_call + D_chal - (1 - p) * P)[cw]).max():.2e}  (0 = no double count)")
# Savant's way (per the target): catcher framing kept on the ORIGINAL call even when a batter overturns it
sav = (orig - p) * P
print(f"Savant-style framing on batter-won pitches would credit {sav[bat_won].sum() - D_call[bat_won].sum():+.1f} runs of strikes that did not stand (target's rule removes them)")

# ---- scarcity charges vs refunds
COST = 0.029
d["ig"] = pd.cut(d.inning, [0, 3, 6, 8, 99], labels=False)
w = d[d.wrong == 1]
s1 = w[w.left == 1].groupby("ig").apply(lambda z: (z.fixed * z.price).sum() / z.price.sum(), include_groups=False)
d["refund"] = np.where((d.wrong == 1) & (d.left == 0), d.price * d.ig.map(s1), 0.0)
d["charge"] = np.where(d.fail == 1, COST, 0.0)
print(f"\nscarcity: league charges {d.charge.sum():.1f} runs, league refunds {d.refund.sum():.1f} runs (rule says equal by construction)")
tg = d.groupby(["game_pk", "team"])[["charge", "refund"]].sum(); ts = d.groupby("team")[["charge", "refund"]].sum()
gap = ts.charge - ts.refund
print(f"   per team-season charges - refunds: mean {gap.mean():+.2f}, SD {gap.std():.2f}, range {gap.min():+.2f} to {gap.max():+.2f} runs")
print(f"   per team-game: {((tg.charge > 0) & (tg.refund == 0)).mean():.1%} of team-games have a charge but no refund; {((tg.refund > 0) & (tg.charge == 0)).mean():.1%} the reverse (impossible: refunds need a prior failure)")
# the 'caution' part of the cost (teams holding their last challenge fix less) is charged but has no refund target in the rule
s2 = w[w.left == 2].groupby("ig").apply(lambda z: (z.fixed * z.price).sum() / z.price.sum(), include_groups=False)
caution = np.where((d.wrong == 1) & (d.left == 1), d.price * (d.ig.map(s2) - d.ig.map(s1)), 0).sum()
print(f"   'caution' runs inside the 0.029 cost (holding the last one): {caution:.1f}; with it refunded to teammates at 1 left, refunds would total {d.refund.sum()+caution:.1f}")
# a balanced alternative: within each team-game, scale the charge so it equals that game's refunds
print(f"   balanced per team-game (charge each failure its game's later refunds / its failures): sums equal per team-game by construction; mean charge {tg.refund.sum()/max(tg.charge.sum()/COST,1):.3f} runs per failure")
