"""Per-season counts of the pitch-string markers (scorer coverage check)."""
from lib import load
print("season pitches thr1/1000p blk/1000p going/1000p wp pb")
for y in range(1998, 2026):
	s = load([y], ["thr1", "blk", "going", "npit", "wp", "pb"]).sum()
	print(y, int(s.npit), round(1000 * s.thr1 / s.npit, 1), round(1000 * s.blk / s.npit, 1), round(1000 * s.going / s.npit, 1), int(s.wp), int(s.pb))
