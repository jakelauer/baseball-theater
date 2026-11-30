"""Arrieta 2015 extras: per-start table (our credit and the box-score runs) and the context (RE24) pitching credit by month,
so a reader can see how much of 'what happened' the sequencing-neutral version flattens."""
from lib import *
import pyarrow.parquet as pq
RES = HERE / "results"
b = Baselines()
phi, kappa = load_phi(), load_kappa()
f = build(b, by=["season", "team", "player"])
tc = f.groupby(["season", "team"])[["t_pot", "t_bip"]].first()
p = b.pit[(b.pit.season == 2015)]
p = p.join(tc, on=["season", "team"])
team_rate = (p.t_pot / p.t_bip.replace(0, np.nan)).fillna(0.0)
p["pit_ctx"] = p.ctx_base_raa + p.pot_raa - phi * p.bip * team_rate
rpw = p.season.map(b.rpw)
gshare = p.season.map(b.ngames) / 2430.0
raw = (SP_REP * p.sp_outs + RP_REP * p.rp_outs) / 27.0
p["rep_pit"] = 1000 * (1 - REP_SHARE_POS) * gshare * raw / raw.groupby(p.season).transform("sum")
p["war_pit_ctx"] = kappa * p.pit_ctx / rpw + p.rep_pit
# exact check against build() for every 2015 pitcher-team
chk = p.groupby(["season", "team", "player"]).war_pit_ctx.sum() - f[f.season == 2015].set_index(["season", "team", "player"]).war_pit_ctx
print("ctx per-game check max abs diff", float(chk.abs().max()))
a = p[p.player == "arrij001"].merge(b.g[["gid", "date", "number", "site", "hometeam", "visteam"]], on="gid")
cols = ["gid", "date", "outs", "bf", "runs", "starter", "lw_def_raa", "pit_ctx", "war_pit_ctx"]
a = a.sort_values(["date", "number"])
d = pd.read_parquet(SCR / "pergame_2015_2025.parquet")
d = d[(d.player == "arrij001") & (d.season == 2015)][["gid", "waa_pit", "war_pit", "waa", "war"]]
a = a.merge(d, on="gid")
a["opp"] = np.where(a.hometeam == "CHN", a.visteam, a.hometeam)
a["start_no"] = (a.starter == 1).cumsum().where(a.starter == 1)
a["half"] = np.where(a.date <= 20150714, "1st", "2nd")
a[["start_no", "date", "opp", "half", "outs", "bf", "runs", "waa_pit", "war_pit", "war", "pit_ctx", "war_pit_ctx"]].round(3).to_csv(RES / "arrieta_2015_per_game.csv", index=False)
a["m"] = (a.date // 100 % 100).clip(upper=9)
m = a.groupby("m")[["outs", "runs", "waa_pit", "war_pit", "war_pit_ctx"]].sum()
m["cum_war_seq_pit"] = m.war_pit.cumsum(); m["cum_war_ctx_pit"] = m.war_pit_ctx.cumsum()
m.index = m.index.map({4: "Apr", 5: "May", 6: "Jun", 7: "Jul", 8: "Aug", 9: "Sep/Oct"})
m.round(3).to_csv(RES / "arrieta_2015_monthly_seq_vs_ctx.csv"); print(m.round(2).to_string())
h = a.groupby("half")[["outs", "runs", "waa_pit", "war_pit", "war_pit_ctx"]].sum(); h["runs_per9"] = h.runs / h.outs * 27
print(h.round(2).to_string()); h.round(3).to_csv(RES / "arrieta_2015_halves_runs_ctx.csv")
print(a[a.starter == 1][["start_no", "date", "opp", "half", "outs", "runs", "waa_pit", "war_pit_ctx"]].round(2).to_string(index=False))
