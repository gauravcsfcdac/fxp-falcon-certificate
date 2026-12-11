"""Check sample moments and summarize timing screens and batch costs."""
import csv
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean, median, variance

ROOT = Path(__file__).resolve().parent


def load(name):
    with (ROOT / name).open() as file:
        return list(csv.DictReader(file))


def main():
    histograms = defaultdict(dict)
    for row in load("histograms.csv"):
        key = row["variant"], int(row["stratum"]), int(row["seed"])
        histograms[key][int(row["outcome"])] = int(row["count"])
    assert len(histograms) == 108
    print("Sample mean/variance deviations (standard errors) versus ideal Gaussian")
    worst = defaultdict(lambda: [0.0, 0.0])
    lower = 1.277833696912833586 + 2**-40
    upper = 1.8205 - 2**-40
    for (variant, stratum, _), histogram in histograms.items():
        mu = stratum * 128 / 257
        sigma = lower + (upper - lower) * stratum / 2
        weights = {z: math.exp(-((z - mu) / sigma)**2 / 2) for z in range(-18, 20)}
        normalizer = sum(weights.values())
        moments = [sum((z - mu)**power * w for z, w in weights.items()) / normalizer
                   for power in (1, 2, 4)]
        count = sum(histogram.values())
        assert count == 100000
        observed = [sum((z - mu)**power * n for z, n in histogram.items()) / count
                    for power in (1, 2)]
        sem = math.sqrt((moments[1] - moments[0]**2) / count)
        sev = math.sqrt((moments[2] - moments[1]**2) / count)
        deviations = (abs(observed[0] - moments[0]) / sem,
                      abs(observed[1] - moments[1]) / sev)
        worst[variant] = list(map(max, worst[variant], deviations))
    for variant, z in sorted(worst.items()):
        print(f"{variant:14} mean {z[0]:.2f} variance {z[1]:.2f}")

    print("\nTiming groups Welch t statistic (cutoff batches only)")
    groups = defaultdict(lambda: defaultdict(list))
    for row in load("timing-screen.csv"):
        groups[row["variant"]][row["group"]].append(float(row["ns"]))
    for variant, group in sorted(groups.items()):
        a, b = group["0"], group["1"]
        stat = (mean(a) - mean(b)) / math.sqrt(variance(a) / len(a) + variance(b) / len(b))
        print(f"{variant:14} t={stat:.2f}")

    print("\nThreshold batch medians in ns per fresh threshold")
    batches = defaultdict(list)
    for row in load("threshold-batch.csv"):
        batches[int(row["bits"])].append(row)
    for bits, rows in sorted(batches.items()):
        print(f"F={bits}", end="")
        for field in ("generate_ns", "compare_ns"):
            value = median(float(r[field]) / int(r["thresholds"]) for r in rows)
            print(f" {field}={value:.2f}", end="")
        print()


if __name__ == "__main__":
    main()
