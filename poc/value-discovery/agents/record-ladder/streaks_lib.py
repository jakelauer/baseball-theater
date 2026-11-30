"""Exact probability of a run of at least k successes in n Bernoulli(p) trials (dynamic programming over the current run length)."""
import numpy as np


def p_run_at_least(n, p, k):
	st = np.zeros(k); st[0] = 1.0; hit = 0.0
	for _ in range(n):
		new = np.zeros(k); new[0] = (1 - p) * st.sum()
		new[1:] = p * st[:-1]; hit += p * st[-1]; st = new
	return hit
