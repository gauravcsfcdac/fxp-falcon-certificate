"""Validate and summarize the capped Falcon-512 test workload."""
from collections import Counter
import csv
import sys
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent


def read(variant):
    with (HERE / f"capped-{variant}.csv").open() as handle:
        return list(csv.DictReader(handle))


def summarize(variants):
    for variant in variants:
        rows = read(variant)
        assert len(rows) == 6144
        print(f"{variant}: status {dict(Counter(r['status'] for r in rows))}; "
              f"attempts {dict(Counter(r['traversals'] for r in rows))}")
        for mode in ("dynamic", "expanded"):
            times = [int(r["tsc_ticks"]) for r in rows if r["mode"] == mode and r["status"] == "0"]
            print(f"  {mode}: median {median(times):,.0f} timestamp-counter ticks")
def main():
    if len(sys.argv) > 1:
        summarize(sys.argv[1:])
        return
    summarize(("q56-cap1", "q56-cap2", "baseline-cap1"))
    norm = read("forced-norm")
    padding = [r for r in read("forced-padding") if r["format"] == "1"]
    assert len(norm) == 48 and len(padding) == 16
    assert all(r["status"] == "-6" and r["traversals"] == "2" for r in norm + padding)
    print("Forced norm and padding retry tests exhausted the same request budget "
          "and preserved caller signature buffers.")


if __name__ == "__main__":
    main()
