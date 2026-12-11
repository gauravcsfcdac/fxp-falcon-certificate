"""Same-profile comparison of center-error envelopes for the scalar signer."""
import argparse
import csv
from collections import defaultdict
from fractions import Fraction as F
from functools import partial
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from retry_budget import sqrt_upper
from weighted_center_envelope import (
    ENERGY_BUDGET, FUSED_ROTATION_ULPS, U, center_energy,
)

LEAVES = 1024


def uniform_coordinate_energy(levels):
    """Use an absolute sup-norm envelope throughout, then charge every leaf."""
    target, error = F(512), F("5.09e-16")
    rounding, rotation = 4 * U, 2 * U
    for depth, (magnitude, discrepancy) in enumerate(levels):
        size = 512 >> depth
        # Both spectral components are bounded by 135 sqrt(size).
        residual = 192 * sqrt_upper(size)
        draw = target + residual
        merge_error = F(0)
        for _ in range(8 - depth):
            # Ideal internal draw spectra are splits of the final draw
            # and exact split contracts in complex spectral sup norm.
            merge_error = ((2 + rotation) * merge_error
                           + rotation * draw + rounding)
        error = ((1 + magnitude) * error + magnitude * merge_error
                 + discrepancy * residual + rounding)
        target += (magnitude + discrepancy) * residual
        if depth < 8:
            error = (1 + rotation) * error + rotation * target + rounding
    return LEAVES * error**2


def pooled_profile(profiles):
    return [tuple(max(values) for values in zip(*level)) for level in zip(*profiles)]


def read_levels(path):
    by_key = defaultdict(dict)
    for line in Path(path).read_text().splitlines():
        if line.startswith("level,"):
            _, key, depth, magnitude, discrepancy = line.split(",")
            key, depth = int(key), int(depth)
            assert depth not in by_key[key]
            by_key[key][depth] = F(magnitude), F(discrepancy)
    assert by_key and all(sorted(levels) == list(range(9)) for levels in by_key.values())
    return {key: [levels[i] for i in range(9)] for key, levels in sorted(by_key.items())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles")
    parser.add_argument("output")
    parser.add_argument("--fused", action="store_true",
                        help="use the fused signer's rotation envelope")
    parser.add_argument("--repeats", type=int, default=7)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    profiles = read_levels(args.profiles)
    rotation = FUSED_ROTATION_ULPS if args.fused else 2
    shear = partial(center_energy, rotation_ulps=rotation)
    variants = {
        "weighted": shear,
        "weighted-triangle": partial(shear, use_shear_norm=False),
        "uniform-coordinate": uniform_coordinate_energy,
    }
    results = {}
    for name, evaluate in variants.items():
        timings = []
        for _ in range(args.repeats):
            start = perf_counter_ns()
            energies = {key: evaluate(levels) for key, levels in profiles.items()}
            timings.append((perf_counter_ns() - start) / len(energies) / 1000)
        results[name] = energies
        ratios = [float(value / ENERGY_BUDGET) for value in energies.values()]
        print(f"{name}: {sum(value <= ENERGY_BUDGET for value in energies.values())}/{len(ratios)} pass; "
              f"budget fractions min/median/max {min(ratios):.6g}/{median(ratios):.6g}/{max(ratios):.6g}; "
              f"reducer median {median(timings):.1f} us/key")
    pooled = shear(pooled_profile(profiles.values()))
    print(f"Cohort-wide coefficient maxima with weighted reducer: {float(pooled / ENERGY_BUDGET):.6g} of budget.")
    for name in ("weighted-triangle", "uniform-coordinate"):
        ratios = [float(results[name][key] / results["weighted"][key]) for key in profiles]
        print(f"{name}/weighted energy ratio min/median/max: "
              f"{min(ratios):.6g}/{median(ratios):.6g}/{max(ratios):.6g}")
    worst_energy = max(results["weighted"].values())
    print(f"Largest certified center RMS upper bound: {float(sqrt_upper(worst_energy / LEAVES)):.9e}.")
    ratios = [float(results["weighted"][key] / results["weighted-triangle"][key])
              for key in profiles]
    print(f"Shear/triangle energy ratio min/median/max: "
          f"{min(ratios):.6g}/{median(ratios):.6g}/{max(ratios):.6g}.")
    print(f"Center checks only; identical inputs and center budget; rotation envelope {float(rotation):.2f} ulps.")
    print("Reducer time excludes interval profile generation, I/O, and signer admission.")
    print("The ablations are local arithmetic models, not runs of the cited implementations.")
    with open(args.output, "w", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["key", *variants])
        for key in profiles:
            writer.writerow([key, *(f"{float(results[name][key] / ENERGY_BUDGET):.12g}"
                                    for name in variants)])


if __name__ == "__main__":
    main()
