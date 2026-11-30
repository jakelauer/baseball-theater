from engine import *
d, g, comp = load(); g = g[g.season != 2020]; d = d[d.season != 2020]
hm = pd.Series(assign_chrono(g), index=g.gid)
x = d.assign(half=d.gid.map(hm)).groupby(["season", "player", "half"])[["pa", "pa_np", "outs", "waa_pos", "waa_pit"]].sum().unstack("half").fillna(0)
x.columns = [f"{a}_{b}" for a, b in x.columns]
H = x[(x.pa_np_0 >= 150) & (x.pa_np_1 >= 150)]; dh = (H.waa_pos_1 / H.pa_1 - H.waa_pos_0 / H.pa_0) * 650
P = x[(x.outs_0 >= 150) & (x.outs_1 >= 150)]; dp = (P.waa_pit_1 / P.outs_1 - P.waa_pit_0 / P.outs_0) * 540
for name, ser, key in (("Buxton 2017", dh, (2017, "buxtb001")), ("Soler 2021", dh, (2021, "solej001")), ("Arrieta 2015 (league-median cut)", dp, (2015, "arrij001"))):
	v = ser.loc[key]; print(name, round(v, 2), "share of qualified with |delta| >= his:", round((ser.abs() >= abs(v)).mean(), 3), "n", len(ser))
r = x.loc[(2015, "arrij001")]; print(r.to_dict())
