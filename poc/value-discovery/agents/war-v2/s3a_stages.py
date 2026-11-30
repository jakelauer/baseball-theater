"""WAR v2, stage 3a: build play-validate-bip's batted-ball stage table for a Statcast season
into THIS agent's scratch folder.

This runs play-validate-bip's own code unchanged (its 01_join.py joins the Savant pitch file to
the prior study's plays; its 03_stages.py fits the cross-fitted contact and out-chance tables),
imported by file path with only the output folder redirected, so nothing is written into that
agent's folder. Author of the method and code: agent play-validate-bip (see its RESULT.md).

Run from the worktree root:  python3 -I poc/value-discovery/agents/war-v2/s3a_stages.py 2024
Writes scratch/bip_<season>.parquet and scratch/stages_<season>.parquet (about 2 minutes a season).
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE.parent / "play-validate-bip"


def load(name: str):
	spec = importlib.util.spec_from_file_location("pvb_" + name.split("_")[0], SRC / f"{name}.py")
	m = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(m)
	m.SCR = HERE / "scratch"
	return m


if __name__ == "__main__":
	for y in (sys.argv[1:] or ["2024"]):
		load("01_join").main(int(y))
		load("03_stages").main(int(y))
