"""Toy checks for C06's exposure count, fading prior and plan instrument. Run: python3 poc/analytics-team/pocs/C06/test_c06.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import c06


def toy():
    # one game, one pitcher, one batter, three PAs; types by index (0, 1)
    rows = []
    for ab, seq in [(1, [0, 0, 1]), (5, [0, 0]), (9, [1, 0, 1])]:
        for n, t in enumerate(seq, 1):
            rows.append(dict(game_pk=1, pitcher=10, batter=20, at_bat=ab, pitch_n=n, ti=t))
    d = pd.DataFrame(rows)
    d["ti"] = d.ti.astype(np.int8)
    d["bpg"] = 0; d["pa"] = d.groupby("at_bat").ngroup()
    return d


def test_exposure():
    d = toy(); P, A = c06.exposure(d, 2)
    # PA 3 first pitch (type 1): earlier PAs showed type0 x4, type1 x1; nothing earlier in this PA
    i = 5
    assert P[i].tolist() == [4, 1] and A[i].tolist() == [0, 0], (P[i], A[i])
    # PA 3 third pitch (type 1): earlier in PA one type1, one type0
    assert P[7].tolist() == [4, 1] and A[7].tolist() == [1, 1]
    # PA 2 first pitch: earlier PA showed 2 of type0, 1 of type1
    assert P[3].tolist() == [2, 1] and A[3].tolist() == [0, 0]


def test_ew_prior():
    who = np.array([1, 1, 1, 2, 2]); X = np.array([[1.0], [2.0], [4.0], [5.0], [7.0]])
    S = c06.ew_prior(who, X, hl=1.0)   # weight halves each earlier day
    assert np.allclose(S[:, 0], [0, 1, 2 + 0.5, 0, 5]), S[:, 0]


def test_plan_instrument():
    d = toy(); U = np.full((len(d), 2), 0.5, np.float32)
    z = c06.plan_instrument(d, U)
    # PA 3 first pitch: 5 earlier-PA pitches, each 50% this type -> 0.5**5
    assert abs(z[5] - 0.5 ** 5) < 1e-6 and abs(z[0] - 1.0) < 1e-6


def test_cls_from_call_desc():
    call = ["S", "X", "F", None, "??", None, None, None, "T"]
    desc = ["", "", "", "Swinging Strike (Blocked)", "Foul Tip", "In play, run(s)", "Foul Bunt", "Ball In Dirt", ""]
    assert c06.cls_from_call_desc(call, desc).tolist() == ["whiff", "inplay", "foul", "whiff", "whiff", "inplay", "foul", "ball", "whiff"]
    assert c06.cls_from_desc("Bunt Foul Tip") == "foul" and c06.cls_from_desc("Called Strike") == "called"


def test_neighbour_dose():
    # pitcher faces A (ab1: types 0,0; ab3: type 1) then B (ab2: type 1; ab4: types 0, 1)
    rows = [(1, 0, 1, 0), (1, 0, 1, 0), (2, 1, 1, 1), (3, 0, 2, 1), (4, 1, 2, 0), (4, 1, 2, 1)]
    d = pd.DataFrame(rows, columns=["at_bat", "bpg", "trip", "ti"]); d["pg"] = 0
    nb = c06.neighbour_dose(d, 2)
    assert np.isnan(nb[:2]).all() and np.isnan(nb[3])          # A is the first hitter faced: no neighbour
    assert nb[2] == 0 and nb[4] == 2 and nb[5] == 0, nb         # B trip 2: A saw type0 x2, type1 x0 in trip 1


if __name__ == "__main__":
    test_exposure(); test_ew_prior(); test_plan_instrument(); test_cls_from_call_desc(); test_neighbour_dose(); print("test_c06: all passed")
