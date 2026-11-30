"""Step 8: write results/breakout_table.md, one row per studied player: our shift, the physical record,
what the sources said (family, solidity, outlet, date; URLs are in results/sources.csv) and the stat each cause maps to
with its population result (from s4/s5).  Run:  python3 poc/value-discovery/agents/breakouts/s8_table.py
"""
import pathlib
import pandas as pd

RES = pathlib.Path(__file__).resolve().parent / "results"
P = pd.read_csv(RES / "players.csv")
S = pd.read_csv(RES / "sources.csv").fillna("")
# cause family -> (stat it maps to, population verdict)
MAP = {
	"new_pitch": ("new-pitch flag (8%+ share from under 2%)", "early signal supported; full-season inconclusive"),
	"pitch_mix": ("pitch-mix shift (points of usage moved)", "supported, works through strikeouts and contact"),
	"velocity": ("fastball velocity change", "supported; best early signal"),
	"pitch_shape": ("movement change on kept pitches", "inconclusive"),
	"delivery_mechanics": ("release point / extension change", "release side: weak support; height, extension: null"),
	"arm_slot_or_rubber": ("arm angle and release-side change", "release side: weak support; arm angle: null"),
	"command": ("first-pitch strike and zone rate change", "inconclusive (walk rate itself: strong)"),
	"swing_mechanics": ("launch-angle spread, pulled-air rate, swing tilt, attack angle", "batted-ball side supported; bat-path side null"),
	"stance_setup": ("stance / depth in the box", "untested: not in lab data"),
	"bat_speed_strength": ("bat speed change", "supported in 2024-25 only"),
	"swing_decisions": ("chase and zone-swing rate change", "not supported as a driver of change"),
	"launch_angle_pull": ("pulled-air rate, launch angle", "supported, works through contact quality"),
	"contact_point": ("contact point relative to the body", "null"),
	"health": ("days missed / played-through injury", "untested: no injury data in the lab"),
	"role_change": ("starter share of outs", "not tested separately (velocity carries it)"),
	"coaching_team": ("club effect on its players' changes", "not repeatable (split-half r 0.1-0.2, gone next season)"),
	"equipment": ("none", "not measurable"),
	"mental_other": ("none", "not measurable"),
	"aging_decline": ("age", "not tested"),
	"luck_noise": ("gap between results and expected results on contact", "gains backed by contact quality keep 72% vs 33%"),
}
L = ["| Player, when | Our shift (runs per 600 PA or 180 IP) | Lasted? | Physical record (ours) | What the sources said | Stat suggested: population result |", "| --- | --- | --- | --- | --- | --- |"]
for _, p in P.iterrows():
	s = S[S.name == p.player]
	said, stats = [], []
	for _, r in s.iterrows():
		if r.family == "none_found":
			said.append("nothing open found")
			continue
		d = r.article_date[:10] if r.article_date else "undated"
		said.append(f"**{r.family.replace('_', ' ')}** ({r.solidity}, {r.speaker}; {r.outlet}, {d}): {r.claim}")
		m = MAP.get(r.family)
		if m and f"{m[0]}: {m[1]}" not in stats:
			stats.append(f"{m[0]}: {m[1]}")
	L.append(f"| {p.player} ({p['group']}), {p.when} | {p.rate_before:+.0f} to {p.rate_after:+.0f} ({p['shift']:+.0f}; z {p.z:+.1f}) | {p.persistence} | {p.physical} | {'<br>'.join(said)} | {'<br>'.join(stats)} |")
(RES / "breakout_table.md").write_text("\n".join(L) + "\n")
print(len(L) - 2, "rows")
