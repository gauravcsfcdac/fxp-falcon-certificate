import csv
from collections import defaultdict
from statistics import median, quantiles
import sys

rows = defaultdict(dict)
with open(sys.argv[1], newline="") as handle:
    for row in csv.DictReader(handle):
        mode = row["mode"]
        key = tuple(int(row[field]) for field in ("round", "key", "trial"))
        assert key not in rows[mode]
        rows[mode][key] = tuple(int(row[field]) for field in ("tsc_ticks", "traversals"))
assert rows.keys() == {"guarded", "fixed", "refreshed"}
assert all(entries.keys() == rows["guarded"].keys() for entries in rows.values())
for mode, entries in rows.items():
    values = [elapsed for elapsed, _ in entries.values()]
    p95 = quantiles(values, n=100, method="inclusive")[94]
    retries = sum(attempts > 1 for _, attempts in entries.values())
    print(f"{mode}: n={len(values)}, median={median(values):.0f} TSC ticks, "
          f"p95={p95:.0f} TSC ticks, retry rows={retries}")
for mode in ("fixed", "refreshed"):
    ratios = [rows[mode][key][0] / value[0] for key, value in rows["guarded"].items()]
    print(f"{mode}/guarded median matched-pair ratio: {median(ratios):.4f}")
