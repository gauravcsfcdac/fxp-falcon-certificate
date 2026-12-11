"""Summarize shared-draw replay energy against directed per-key bounds."""
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
import re
import sys

from compare_center_certificates import read_levels
from weighted_center_envelope import ENERGY_BUDGET, FUSED_ROTATION_ULPS, center_energy


def main():
    directory = Path(sys.argv[1])
    values = defaultdict(list)
    for log in sorted(directory.glob("shard-*.log")):
        rows = re.findall(r"key (\d+), expanded:.*center energy ([0-9.e+-]+),", log.read_text())
        for key, energy in rows:
            values[int(key)].append(Fraction(energy))
    levels = read_levels(directory / "profiles.log")
    assert set(values) == set(levels) == set(range(100))
    assert all(len(energies) >= 100 for energies in values.values())
    bounds = {key: center_energy(levels[key], rotation_ulps=FUSED_ROTATION_ULPS)
              for key in levels}
    worst = max(values, key=lambda key: max(values[key]))
    maximum = max(values[worst])
    assert all(max(values[key]) <= bounds[key] <= ENERGY_BUDGET for key in values)
    print(f"Observed {sum(map(len, values.values()))} complete traversals for 100 keys x 100 requests.")
    print(f"Maximum center-error energy: {float(maximum):.9e}, key {worst}.")
    print(f"Per-key bound for key {worst}: {float(bounds[worst]):.9e}.")
    print(f"That key's bound / observed maximum: {float(bounds[worst] / maximum):.6g}.")
    print(f"Enforced ceiling / observed maximum: {float(ENERGY_BUDGET / maximum):.6g}.")


if __name__ == "__main__":
    main()
