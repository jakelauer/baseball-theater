from engine import *
d, g, comp = load()
nm = pd.read_csv(SCR/"names.csv").drop_duplicates("key_retro").set_index("key_retro")
nm["name"] = nm.name_first.fillna("") + " " + nm.name_last.fillna("")
# team game index
tg = pd.concat([g[["gid","season","date","number","hometeam"]].rename(columns={"hometeam":"team"}), g[["gid","season","date","number","visteam"]].rename(columns={"visteam":"team"})]).sort_values(["season","team","date","number","gid"])
tg["tgn"] = tg.groupby(["season","team"]).cumcount()
d = d.merge(tg[["gid","team","tgn"]], on=["gid","team"], how="left")
d["played"] = (d.pa > 0) | (d.outs > 0)
# deadline movers
mv = d.groupby(["season","player","team"])[["pa_np","pa","outs","waa_pos","waa_pit"]].sum().reset_index()
mv = mv[mv.season != 2020]
res=[]
for (s,p),x in mv.groupby(["season","player"]):
	if len(x) < 2: continue
	x = x.sort_values("pa_np", ascending=False)
	if x.pa_np.iloc[0] >= 150 and x.pa_np.iloc[1] >= 150:
		x["r"] = x.waa_pos / x.pa * 650
		# order by first game
		fg = d[(d.season==s)&(d.player==p)].groupby("team").tgn.min()
		res.append((s,p,nm.name.get(p),list(x.team),list(x.pa),list(x.r.round(1)), round(abs(x.r.iloc[0]-x.r.iloc[1]),1)))
r = pd.DataFrame(res, columns=["season","player","name","teams","pa","rate","diff"]).sort_values("diff", ascending=False)
print(r.head(14).to_string())
# pitchers moved
res=[]
for (s,p),x in mv.groupby(["season","player"]):
	if len(x) < 2: continue
	x = x.sort_values("outs", ascending=False)
	if x.outs.iloc[0] >= 150 and x.outs.iloc[1] >= 150:
		x["r"] = x.waa_pit / x.outs * 540
		res.append((s,p,nm.name.get(p),list(x.team),list(x.outs),list(x.r.round(1)), round(abs(x.r.iloc[0]-x.r.iloc[1]),1)))
r = pd.DataFrame(res, columns=["season","player","name","teams","outs","rate","diff"]).sort_values("diff", ascending=False)
print(r.head(12).to_string())
# injuries: longest gap (team games) inside a season where he played before and after
res=[]
for (s,p,t),x in d[d.played & (d.season!=2020)].groupby(["season","player","team"]):
	tgn = np.sort(x.tgn.unique())
	if len(tgn) < 20: continue
	gaps = np.diff(tgn) - 1
	i = gaps.argmax()
	if gaps[i] >= 45:
		pre = x[x.tgn <= tgn[i]]; post = x[x.tgn >= tgn[i+1]]
		res.append((s,p,nm.name.get(p),t,int(gaps[i]),int(tgn[i]),pre.pa.sum(),post.pa.sum(),pre.outs.sum(),post.outs.sum(), round(x.waa.sum(),1), round(pre.waa.sum()/max(pre.pa.sum()+pre.outs.sum()/4.0,1)*650,1), round(post.waa.sum()/max(post.pa.sum()+post.outs.sum()/4.0,1)*650,1)))
r = pd.DataFrame(res, columns=["season","player","name","team","gap","after_tgn","pa_pre","pa_post","outs_pre","outs_post","waa","pre_rate","post_rate"]).sort_values("waa", ascending=False)
print(r.head(25).to_string())
