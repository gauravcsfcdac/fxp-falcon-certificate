"""Summarize directed Braga tree audits and generate the manuscript CDF."""
import argparse
from bisect import bisect_right
import csv
from fractions import Fraction as F
from pathlib import Path
from statistics import median

from tight_gaussian_moments import normalized_gaussian_coefficients
from weighted_center_budget import transfer_budget
from weighted_center_envelope import ENERGY_BUDGET

MODES = ("upstream", "defined", "projected")
GATE = F("1.05e-15")


def read(path):
    rows = {}
    for line in path.read_text().splitlines():
        kind, *fields = line.split(",")
        if kind in {"arithmetic", "direct-width-lower", "width-energy", "relative-width-max"}:
            key, *values = fields
            rows.setdefault(int(key), {})[kind] = F(values[-1])
    return rows


def charge(energy):
    return transfer_budget(moments=normalized_gaussian_coefficients,
                           width_energy=energy, failure_bound=F("5.224e-5"))(ENERGY_BUDGET)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("count", type=int)
    parser.add_argument("--cdf", type=Path)
    parser.add_argument("--cohort-dir", type=Path, default=Path("build/braga-tree-cohort"))
    args = parser.parse_args()
    root = args.cohort_dir
    modes = {mode: read(root / f"{mode}-{args.count}.log") for mode in MODES}
    assert all(set(rows) == set(range(args.count)) for rows in modes.values())
    with (root / f"filters-{args.count}.csv").open() as stream:
        filter_keys = {int(row["key"]) for row in csv.DictReader(stream)
                       if row["braga_range_checks"] == "1"}
    baseline = charge(F(0))
    for mode, rows in modes.items():
        fails = {key for key, row in rows.items() if row["direct-width-lower"] > GATE}
        passes = sum(row["arithmetic"] <= GATE for row in rows.values())
        print(f"{mode}: {len(fails)}/{args.count} proved over gate, "
              f"{passes}/{args.count} certified within; "
              f"{len(fails & filter_keys)}/{len(filter_keys)} range-pass keys proved over gate.")
        for metric in ("arithmetic", "relative-width-max", "width-energy"):
            values = {key: row[metric] for key, row in rows.items()}
            worst = max(values, key=values.get)
            endpoints = (min(values.values()), median(values.values()), values[worst])
            print(f"  {metric} min / median / max: "
                  f"{' / '.join(f'{float(v):.9e}' for v in endpoints)} (worst key {worst})")
            if metric == "width-energy":
                print("  Width charge at min / median / max upper endpoints: "
                      + " / ".join(f"{float(charge(v) - baseline):.9e}" for v in endpoints)
                      + " bits.")
    if args.cdf:
        original, projected = [
            sorted(row["width-energy"] for row in modes[mode].values())
            for mode in ("upstream", "projected")
        ]
        with args.cdf.open("w") as stream:
            writer = csv.writer(stream)
            writer.writerow(("original", "projected", "cdf"))
            writer.writerow((float(original[0]), float(projected[0]), 0))
            for i, (a, b) in enumerate(zip(original, projected), 1):
                writer.writerow((float(a), float(b), i / args.count))
        with args.cdf.with_name("braga-width-fixtures.csv").open("w") as stream:
            writer = csv.writer(stream)
            writer.writerow(("original", "original_cdf", "projected", "projected_cdf"))
            fixtures = [read(Path(f"bench/braga-tree-{mode}.log")) for mode in ("upstream", "projected")]
            for key in sorted(fixtures[0]):
                a, b = (rows[key]["width-energy"] for rows in fixtures)
                writer.writerow((float(a), bisect_right(original, a) / args.count,
                                 float(b), bisect_right(projected, b) / args.count))


if __name__ == "__main__":
    main()
