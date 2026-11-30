"""Shared helpers for the r3-test-choices scripts (run from the worktree root)."""
import json
import numpy as np, pandas as pd

AG = "poc/value-discovery/agents/r3-test-choices"
SCR = AG + "/scratch"
RES = AG + "/results"
W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
SEED = 20261130
FIT = list(range(1998, 2015))
TEST = [y for y in range(2015, 2026) if y != 2020]
NL = {"ARI", "ATL", "CHN", "CIN", "COL", "LAN", "MIA", "FLO", "MIL", "NYN", "PHI", "PIT", "SDN", "SFN", "SLN", "WAS", "MON"}


def load(cols, years=range(1998, 2026)):
	"""Concatenate the slim play tables (build.py) for the given seasons and columns."""
	return pd.concat([pd.read_parquet(f"{SCR}/plays_{y}.parquet", columns=cols) for y in years], ignore_index=True)


def is_nl(team, season):
	"""League of a batting team in a season (Houston moved to the AL in 2013, Milwaukee to the NL in 1998)."""
	t = np.asarray(team, dtype=object); s = np.asarray(season)
	return np.isin(t, list(NL)) | ((t == "HOU") & (s <= 2012))


def add_re(d):
	"""Season run-expectancy table (mean runs to the end of the half inning by base-out state) and each row's RE24 change `dre`."""
	re = d.groupby(["season", "s_pre"]).rte.mean().rename("re").reset_index()
	d = d.merge(re, on=["season", "s_pre"], how="left")
	post = re.rename(columns={"s_pre": "s_post", "re": "re_post"})
	d = d.merge(post, on=["season", "s_post"], how="left")
	d["re_post"] = d.re_post.fillna(0.0)
	d.loc[d.s_post == 24, "re_post"] = 0.0
	d["dre"] = d.runs + d.re_post - d.re
	return d


def boot_mean(x, n=1000, seed=SEED):
	"""Mean with a 95% bootstrap interval over the rows of x (rows should be the independent units)."""
	x = np.asarray(x, float); x = x[np.isfinite(x)]
	rng = np.random.default_rng(seed)
	bs = x[rng.integers(0, len(x), (n, len(x)))].mean(1) if len(x) * n < 4e7 else np.array([x[rng.integers(0, len(x), len(x))].mean() for _ in range(n)])
	return [round(float(x.mean()), 5), round(float(np.percentile(bs, 2.5)), 5), round(float(np.percentile(bs, 97.5)), 5), int(len(x))]


def boot_stat(f, n_units, n=500, seed=SEED):
	"""95% bootstrap interval of f(idx) over resampled unit indices."""
	rng = np.random.default_rng(seed)
	bs = np.array([f(rng.integers(0, n_units, n_units)) for _ in range(n)])
	return [round(float(f(np.arange(n_units))), 5), round(float(np.nanpercentile(bs, 2.5)), 5), round(float(np.nanpercentile(bs, 97.5)), 5)]


def corr(a, b):
	a = np.asarray(a, float); b = np.asarray(b, float); ok = np.isfinite(a) & np.isfinite(b)
	return float(np.corrcoef(a[ok], b[ok])[0, 1]) if ok.sum() > 2 else float("nan")


def dump(name, obj):
	with open(f"{RES}/{name}.json", "w") as f:
		json.dump(obj, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
