from engine import *
d, g, comp = load()
nm = pd.read_csv(SCR/"names.csv").drop_duplicates("key_retro").set_index("key_retro")
nm["name"] = nm.name_first.fillna("") + " " + nm.name_last.fillna("")
half = assign_chrono(g); hm = pd.Series(half, index=g.gid)
x = d.assign(half=d.gid.map(hm), cut=0)
ps = x.groupby(["season", "player", "half"])[["pa", "pa_np", "outs", "war_pos", "war_pit", "waa_pos", "waa_pit"]].sum().unstack("half")
ps.columns = [f"{a}_{b}" for a, b in ps.columns]
ps = ps.fillna(0).reset_index()
ps["name"] = ps.player.map(nm.name)
# hitters: >=150 non-pitcher PA in each half. pitchers: >=60 IP (180 outs) per half?? use >=120 outs each half
H = ps[(ps.pa_np_0 >= 150) & (ps.pa_np_1 >= 150) & (ps.season != 2020)].copy()
H["r0"] = H.waa_pos_0 / H.pa_0 * 650; H["r1"] = H.waa_pos_1 / H.pa_1 * 650; H["dr"] = H.r1 - H.r0
print("hitters n", len(H)); print(H.dr.describe())
cols = ["season", "name", "player", "pa_0", "pa_1", "r0", "r1", "dr"]
print(H.sort_values("dr", ascending=False).head(15)[cols].round(2).to_string())
print(H.sort_values("dr").head(15)[cols].round(2).to_string())
P = ps[(ps.outs_0 >= 150) & (ps.outs_1 >= 150) & (ps.season != 2020)].copy()
P["r0"] = P.waa_pit_0 / P.outs_0 * 540; P["r1"] = P.waa_pit_1 / P.outs_1 * 540; P["dr"] = P.r1 - P.r0
print("pitchers n", len(P)); print(P.dr.describe())
cols = ["season", "name", "player", "outs_0", "outs_1", "r0", "r1", "dr"]
print(P.sort_values("dr", ascending=False).head(12)[cols].round(2).to_string())
print(P.sort_values("dr").head(12)[cols].round(2).to_string())
