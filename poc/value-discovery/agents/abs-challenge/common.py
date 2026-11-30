"""Loaders shared by the analysis scripts."""
import pathlib, numpy as np, pandas as pd
H = pathlib.Path(__file__).resolve().parent
OUT = H / "out"; OUT.mkdir(exist_ok=True)

def count_prices():
    """The lab's count price (zone-model step 3): mean Savant delta_run_exp of a ball minus that of a called strike,
    by count, from 2025 regular-season called pitches. Runs a strike call is worth to the defence."""
    y = pd.read_parquet(H / "scratch/called2025.parquet", columns=["balls", "strikes", "orig_strike", "delta_run_exp"])
    t = y.groupby(["balls", "strikes", "orig_strike"]).delta_run_exp.mean().unstack()
    return (t[0] - t[1]).rename("price")

def load2026():
    d = pd.read_parquet(H / "scratch/called2026.parquet")
    d = d[d.abs_game].copy()
    p = count_prices()
    d["price"] = p.reindex(pd.MultiIndex.from_arrays([d.balls, d.strikes])).values
    days = sorted(d.game_date.unique()); d["half"] = d.game_date.map({x: i % 2 for i, x in enumerate(days)})  # odd / even game days
    d["fixed"] = ((d.chal == 1) & (d.ot == 1)).astype(int); d["fail"] = ((d.chal == 1) & (d.ot == 0)).astype(int)
    d["ing"] = pd.cut(d.inning, [0, 3, 6, 8, 99], labels=["1-3", "4-6", "7-8", "9+"]).astype(str)
    return d
