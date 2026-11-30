"""field-vs-pitch, stage 0: play-validate-bip's batted-ball stage table for 2023, into THIS agent's scratch.

Same mechanism as war-v2's s3a_stages.py: play-validate-bip's own 01_join.py and 03_stages.py are
imported by file path, unchanged, with only their output folder redirected. 2024 and 2025 are read
from war-v2's scratch (built the same way), so all three seasons share one method.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/field-vs-pitch/s0_stages.py 2023
Writes scratch/bip_2023.parquet and scratch/stages_2023.parquet.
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
	(HERE / "scratch").mkdir(exist_ok=True)
	for y in (sys.argv[1:] or ["2023"]):
		load("01_join").main(int(y))
		load("03_stages").main(int(y))
