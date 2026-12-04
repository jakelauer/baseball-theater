"""R03 attack a4: the judge's column assumptions, from parquet SCHEMA and FOOTER metadata only.

  python3 poc/analytics-team/verify/R03/attack/a4_schema.py

For 2025 this reads no values: only the Arrow schema (names and types) and, from the footer, the row count and each
needed column's null count. It never prints footer min/max statistics. 2023 and 2024 get the same footer read, so
the 2025 null shares can be compared with the development files.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "pocs", "R03"))
import pyarrow.parquet as pq
import r03 as R

NEED = R.COLS + R.C04_COLS
schemas, nulls, rows = {}, {}, {}
for y in (2023, 2024, 2025):
    p = os.path.join(R.SAVANT, f"{y}.parquet")
    pf = pq.ParquetFile(p); md = pf.metadata
    schemas[y] = {f.name: str(f.type) for f in pf.schema_arrow}
    rows[y] = md.num_rows
    idx = {md.schema.column(i).name: i for i in range(md.num_columns)}
    nn = {}
    for c in ("launch_speed", "zone", "pitch_type", "description", "bat_speed", "intercept_ball_minus_batter_pos_y_inches", "game_type"):
        tot = 0; ok = True
        for rg in range(md.num_row_groups):
            st = md.row_group(rg).column(idx[c]).statistics
            if st is None or not st.has_null_count: ok = False; break
            tot += st.null_count
        nn[c] = tot / md.num_rows if ok else None
    nulls[y] = nn
    print(f"{y}: rows {rows[y]:,}, row groups {md.num_row_groups}, columns {md.num_columns}; missing needed: "
          f"{[c for c in NEED if c not in schemas[y]]}")
print("\ntype differences in needed columns, 2025 vs 2023/2024:")
for c in NEED:
    t = {y: schemas[y].get(c) for y in schemas}
    if len(set(t.values())) > 1: print(f"  {c}: {t}")
print("  (none above means every needed column has the same Arrow type in all three seasons)")
print("\nnull share over ALL rows (footer null counts; not restricted to fouls or regular season):")
for c in nulls[2025]:
    print(f"  {c:45s} " + "  ".join(f"{y}: {nulls[y][c]:.3f}" if nulls[y][c] is not None else f"{y}: n/a" for y in nulls))
