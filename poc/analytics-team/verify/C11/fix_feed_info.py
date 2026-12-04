"""Proposed replacement for zone.feed_info / the flip rule, tested on the three 2024 sample feeds only (never 2026).
Run from the worktree root: python3 poc/analytics-team/verify/C11/fix_feed_info.py

Differences from the frozen zone.feed_info:
1. Reads PLAY-level reviewDetails too (and additionalReviews at both levels). A challenge of a plate-appearance-ending pitch
   (called strike three, ball four) is stored on the play, not on the pitch (game 752239, atBatIndex 10), and the extract's
   `review` flag (bool of the PITCH's reviewDetails) is False there. It is attributed to the play's last isPitch event.
2. Keeps reviewType, so the flip rule can flip only ABS challenges ("MJ"); any other overturned review on a take
   (e.g. a hit-by-pitch overturned to a ball) is marked unknown instead of being flipped to a strike.
3. Returns gameData.absChallenges so the judge can reconcile parsed challenges with the feed's own count.
"""
import copy
import gzip
import json
import os
import sys

ABS_TYPES = {"MJ"}


def feed_info_fixed(f):
    ld = f["liveData"]
    ump = next((o.get("official", {}).get("id") for o in ld.get("boxscore", {}).get("officials", []) if o.get("officialType") == "Home Plate"), None)
    rev = []
    for play in ld["plays"]["allPlays"]:
        ab = play.get("about", {}).get("atBatIndex")
        ps = [e for e in play.get("playEvents", []) if e.get("isPitch")]
        for i, e in enumerate(ps):
            rd = e.get("reviewDetails")
            for r in ([rd] + list(rd.get("additionalReviews", []))) if rd else []:
                rev.append({"at_bat": ab, "pitch_n": i + 1, "ot": int(bool(r.get("isOverturned"))), "rtype": r.get("reviewType"),
                            "team": r.get("challengeTeamId"), "call": e.get("details", {}).get("call", {}).get("code"), "level": "pitch"})
        prd = play.get("reviewDetails")
        if prd and ps:
            for r in [prd] + list(prd.get("additionalReviews", [])):
                if r.get("reviewType") in ABS_TYPES:      # a ball/strike challenge on the play = its last pitch
                    rev.append({"at_bat": ab, "pitch_n": len(ps), "ot": int(bool(r.get("isOverturned"))), "rtype": r.get("reviewType"),
                                "team": r.get("challengeTeamId"), "call": ps[-1].get("details", {}).get("call", {}).get("code"), "level": "play"})
    return {"game_pk": f["gameData"]["game"]["pk"], "ump": ump, "reviews": rev, "abs_summary": f["gameData"].get("absChallenges")}


def flip_rule(r):
    """(flip, known) for one reviewed take: flip only an overturned ABS challenge; an overturned review of another type is unknown."""
    if r["ot"] and r["rtype"] in ABS_TYPES:
        return True, True
    if r["ot"]:
        return False, False
    return False, True


def reconcile(info):
    """Parsed ABS challenges against the feed's own summary (None when the feed has no summary)."""
    s = info["abs_summary"]
    if not s or not s.get("hasChallenges"):
        return None
    used = sum(s[t].get("usedSuccessful", 0) + s[t].get("usedFailed", 0) for t in ("away", "home"))
    won = sum(s[t].get("usedSuccessful", 0) for t in ("away", "home"))
    mj = [r for r in info["reviews"] if r["rtype"] in ABS_TYPES]
    return {"summary_used": used, "parsed": len(mj), "summary_successful": won, "parsed_overturned": sum(r["ot"] for r in mj), "ok": used == len(mj) and won == sum(r["ot"] for r in mj)}


if __name__ == "__main__":
    D = "poc/analytics-team/round2/scratch/data/feeds"
    sys.path.insert(0, "poc/analytics-team/pocs/C11")
    import zone
    ok = True
    for pk in (745083, 746870, 752239):
        f = json.load(gzip.open(f"{D}/{pk}.json.gz"))
        old = zone.feed_info(f"{D}/{pk}.json.gz")
        new = feed_info_fixed(f)
        print(pk, "frozen:", [(r["at_bat"], r["pitch_n"], r["ot"], r["rtype"]) for r in old["reviews"]])
        print(pk, "fixed: ", [(r["at_bat"], r["pitch_n"], r["ot"], r["rtype"], r["level"]) for r in new["reviews"]], "reconcile:", reconcile(new))
        if pk == 752239:
            ok &= reconcile(new)["ok"] and any(r["level"] == "play" and r["at_bat"] == 10 and r["pitch_n"] == 5 for r in new["reviews"])
            # injected: the play-level challenge on atBatIndex 10 overturned (as a strike-three or ball-four overturn would be stored)
            g = copy.deepcopy(f)
            pl = next(p for p in g["liveData"]["plays"]["allPlays"] if p["about"]["atBatIndex"] == 10)
            pl["reviewDetails"]["isOverturned"] = True
            got = [r for r in feed_info_fixed(g)["reviews"] if r["at_bat"] == 10]
            tmp = "poc/analytics-team/verify/C11/scratch/inj.json.gz"
            with gzip.open(tmp, "wt") as fh:
                json.dump(g, fh)
            frozen_got = [r for r in zone.feed_info(tmp)["reviews"] if r["at_bat"] == 10]
            os.remove(tmp)
            print("  injected play-level overturn: fixed ->", [(r["pitch_n"], r["ot"], flip_rule(r)) for r in got], "| frozen ->", frozen_got)
            ok &= got == [got[0]] and got[0]["pitch_n"] == 5 and flip_rule(got[0]) == (True, True) and frozen_got == []
        # injected: a non-ABS review overturned on the first ball (a hit-by-pitch overturned to a ball has this shape)
        g = copy.deepcopy(f)
        for p in g["liveData"]["plays"]["allPlays"]:
            ps = [e for e in p["playEvents"] if e.get("isPitch")]
            hit = [i for i, e in enumerate(ps) if e["details"].get("call", {}).get("code") == "B" and not e.get("reviewDetails")]
            if hit:
                ps[hit[0]]["reviewDetails"] = {"isOverturned": True, "reviewType": "MH", "challengeTeamId": 1}
                want = (p["about"]["atBatIndex"], hit[0] + 1)
                break
        r = next(r for r in feed_info_fixed(g)["reviews"] if (r["at_bat"], r["pitch_n"]) == want)
        print("  injected non-ABS overturn on a ball", want, "-> (flip, known) =", flip_rule(r), "; the frozen flip_from_feeds would flip it to a strike")
        ok &= flip_rule(r) == (False, False)
    print("FIX TEST", "OK" if ok else "FAILED")
