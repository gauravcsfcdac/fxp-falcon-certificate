"""Summarize repeat-level timing and the measured precision trade-off."""
import csv
import random
import statistics as stats
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent
BOUNDS = {
    "binary32d8": 1.453134169e-6,
    "binary48d12": 2.070363873e-11,
    "binary56d16": 3.993316818e-14,
    "segmented56": 4.343500346e-14,
}


def batches(path):
    groups = defaultdict(list)
    with path.open() as handle:
        for row in csv.DictReader(handle):
            groups[row["variant"], int(row["stratum"])].append(row)
    return groups


def summarize(groups):
    rng = random.Random(199)
    for (variant, stratum), rows in sorted(groups.items()):
        latency = [float(row["ns"]) / int(row["samples"]) for row in rows]
        if len(latency) < 2:
            raise ValueError("Need at least two repetitions for a spread")
        bootstrap = [stats.median(rng.choices(latency, k=len(latency))) for _ in range(2000)]
        q1, _, q3 = stats.quantiles(latency, n=4, method="inclusive")
        lo, hi = stats.quantiles(bootstrap, n=40, method="inclusive")[0::38]
        p95 = stats.quantiles(latency, n=20, method="inclusive")[-1]
        yield {
            "variant": variant, "stratum": stratum, "reps": len(rows),
            "median_ns": round(stats.median(latency), 3),
            "iqr_ns": round(q3 - q1, 3), "p95_ns": round(p95, 3),
            "bootstrap_ci_low_ns": round(lo, 3), "bootstrap_ci_high_ns": round(hi, 3),
            "rng_requested_bytes_per_sample": round(stats.mean(
                int(row["rng_bytes"]) / int(row["samples"]) for row in rows), 4),
            "attempts_per_sample": round(stats.mean(
                int(row["attempts"]) / int(row["samples"]) for row in rows), 5),
        }


def plot(rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7.4, 4.2), layout="constrained")
    for label, marker in (("gcc-O3-native", "o"), ("gcc-O3-limb", "s"),
                          ("clang-O3-native", "^")):
        relevant = sorted((BOUNDS[r["variant"]], r["median_ns"])
                          for r in rows if r["run"] == label and r["stratum"] == 3
                          and r["variant"] in BOUNDS)
        frontier = []
        best = float("inf")
        line, = ax.plot(*zip(*relevant), marker, linestyle="none", label=label)
        for bound, ns in relevant:
            if ns < best:
                frontier.append((bound, ns))
                best = ns
        ax.plot(*zip(*frontier), color=line.get_color(), alpha=0.65)
    ax.set_xscale("log")
    ax.set_xlabel("Uniform one-sample TV upper bound")
    ax.set_ylabel("Median ns per accepted sample")
    ax.grid(alpha=0.22)
    ax.legend()
    fig.savefig(BASE / "frontier.png", dpi=150)


def main():
    all_rows = []
    for path in sorted([*BASE.glob("*-native.csv"), *BASE.glob("*-limb.csv")]):
        for row in summarize(batches(path)):
            all_rows.append({"run": path.stem, **row})
    with (BASE / "summary.csv").open("w") as output:
        writer = csv.DictWriter(output, fieldnames=list(all_rows[0]))
        writer.writeheader()
        writer.writerows(all_rows)
    plot(all_rows)


if __name__ == "__main__":
    main()
