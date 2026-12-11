"""Run independent pinned schedules; combine within-core class contrasts."""
from contextlib import ExitStack
import csv
from math import sqrt
from pathlib import Path
from statistics import mean, median, variance
import subprocess
import sys
from tempfile import TemporaryDirectory


def screen(binary, keys_path, case, samples, cpus, output):
    assert 0 < len(cpus) <= 256 and len(set(cpus)) == len(cpus)
    output = Path(output)
    with TemporaryDirectory(prefix=f"{output.name}.", dir=output.parent) as tmp:
        work = Path(tmp)
        with ExitStack() as stack:
            shards = []
            for index, cpu in enumerate(cpus):
                raw = work / f"{index}.csv"
                child = stack.enter_context(subprocess.Popen(
                    ["taskset", "-c", cpu, binary, case, str(index), str(len(cpus))],
                    stdin=stack.enter_context(open(keys_path, "rb")),
                    stdout=stack.enter_context(raw.open("w")),
                ))
                shards.append((cpu, raw, child))
            statuses = [child.wait() for _, _, child in shards]
            if any(statuses):
                raise RuntimeError(f"{case}: failed timing shards {statuses}")
        strata = []
        with output.open("w", newline="") as joined:
            writer = csv.writer(joined)
            writer.writerow(["cpu", "class", "key", "ticks"])
            for cpu, raw, _ in shards:
                groups = [[], []]
                with raw.open(newline="") as rows:
                    for row in csv.DictReader(rows):
                        writer.writerow([cpu, row["class"], row["key"], row["ticks"]])
                        groups[int(row["class"])].append(int(row["ticks"]))
                strata.append((cpu, groups))
    assert sum(sum(map(len, groups)) for _, groups in strata) == samples
    print("Fixed loaded key: all-zero versus random 32-byte messages." if case == "timing-message"
          else "Fixed loaded key versus three other keys; randomized messages.")
    print(f"{samples:,} verified calls; independent signing seeds. Affinity pinned, clocks uncontrolled.")
    effect, squared_se = 0.0, 0.0
    for cpu, groups in strata:
        n = sum(map(len, groups))
        difference = mean(groups[0]) - mean(groups[1])
        squared = sum(variance(group) / len(group) for group in groups)
        weight = n / samples
        effect += weight * difference
        squared_se += weight**2 * squared
        print(f"CPU {cpu}: n={len(groups[0])}/{len(groups[1])}, "
              f"median TSC ticks={median(groups[0]):.0f}/{median(groups[1]):.0f}, "
              f"Welch t={difference / sqrt(squared):.3f}.")
    print(f"Sample-weighted within-CPU mean difference: {effect:.1f} TSC ticks; "
          f"stratified Welch statistic: {effect / sqrt(squared_se):.3f}.")
    print("The contrast is class 0 minus class 1. Clock and scheduler variability can lower power.")


if __name__ == "__main__":
    screen(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5].split(","), sys.argv[6])
