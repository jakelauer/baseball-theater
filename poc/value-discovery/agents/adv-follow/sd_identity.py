"""Adversarial check of swing-decisions: re-derive the five-way per-pitch identity and the
ownership-model conservation from swing-decisions' saved ledger (read-only), with my own arithmetic.
Run from the worktree root: python3 -I poc/value-discovery/agents/adv-follow/sd_identity.py"""
import numpy as np
import pandas as pd

SD = "poc/value-discovery/agents/swing-decisions/scratch/"
d = pd.read_parquet(SD + "ledger_2025.parquet")
print("rows", len(d), "v notna", d.v.notna().sum(), "model_ok", d.model_ok.sum())
rng = np.random.default_rng(7)
s = d[d.v.notna()].sample(50000, random_state=7)
parts = ["ex", "dec", "xs", "call", "bip", "unm"]
print("NaN counts in parts:", s[parts].isna().sum().to_dict())
tot = s[parts].fillna(0).sum(axis=1)
print("identity max |v-sum| on 50k sample:", float((s.v - tot).abs().max()))
m = s[s.model_ok]
# check each piece against its own definition from ps, es, et (before recentring the means move into ex)
ex_raw = m.ps * m.es + (1 - m.ps) * m.et
dec_raw = np.where(m.is_swing, (m.es - m.et) * (1 - m.ps), -(m.es - m.et) * m.ps)
print("dec - definition: mean %.5f sd %.5f (sd should be ~0 apart from count recentring)" % ((m.dec - dec_raw).mean(), (m.dec - dec_raw).std()))
# recentring is a constant per fold x count: check residual sd within fold x count
r = (m.dec - dec_raw).groupby([m.fold, m.cnt]).std().max()
print("max within fold x count sd of (dec - definition):", float(r))
r = (m.ex - ex_raw).groupby([m.fold, m.cnt]).std().max()
print("max within fold x count sd of (ex - definition):", float(r))
sw = m[m.is_swing]
r = ((sw["xs"] - (sw.vq - sw.es)).groupby([sw.fold, sw.cnt]).std().max())
print("max within fold x count sd of (xs - (vq - Es)) on swings:", float(r))
tk = m[~m.is_swing]
r = ((tk.call - (tk.v - tk.et)).groupby([tk.fold, tk.cnt]).std().max())
print("max within fold x count sd of (call - (v - Et)) on takes:", float(r))
print("xs nonzero on takes:", int((tk["xs"].fillna(0) != 0).sum()), " call nonzero on swings:", int((sw.call.fillna(0) != 0).sum()), " bip nonzero on takes:", int((tk.bip.fillna(0) != 0).sum()))
# swing and take shares: E[dec] at a location under league behaviour is zero by construction
print("league mean dec per pitch (all): %.2e" % d.dec.mean())
# PA telescoping on full data
pa = d[d.v.notna()].groupby("pa").agg(v=("v", "sum"), lw=("lw_pa", "first"))
c = pa.lw - pa.v
print("PA: LW - sum(v) mean %.6f sd %.2e n %d" % (c.mean(), c.std(), len(pa)))
# ownership conservation
sh = pd.read_parquet(SD + "shares_2025.parquet")
L = d.loc[sh.index] if sh.index.isin(d.index).all() else None
print("shares index subset of ledger:", L is not None, len(sh))
for slice_, cols in (("dec", ["dec_pitcher", "dec_batter"]), ("xs", ["xs_pitcher", "xs_batter"]), ("ex", ["ex_batter", "ex_pitcher"]), ("call", ["call_catcher", "call_pitcher", "call_batter", "call_ump"])):
	e = (sh[cols].sum(axis=1) - L[slice_].fillna(0)).abs()
	print(f"ownership {slice_}: max |sum of owners - slice| = {e.max():.2e}; owners sum {sh[cols].sum().sum():.1f} vs slice {L[slice_].fillna(0).sum():.1f}")
# a player's ownership share does not leak: batter dec share plus pitcher dec share per team
print("pitches in ledger with model_ok but missing from shares:", int(d.model_ok.sum() - len(sh)))
