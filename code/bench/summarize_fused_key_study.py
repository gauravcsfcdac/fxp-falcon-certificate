"""Report the prospective fused arithmetic gate on completed profile shards."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
from statistics import median, quantiles
import sys
from time import perf_counter_ns

from build_center_allowlist import BASIS_BUDGET, WIDTH_BUDGET
from compare_center_certificates import read_levels
from lattice_bridge import SPAN_BUDGET
from weighted_center_envelope import ENERGY_BUDGET, FUSED_ROTATION_ULPS, center_energy, fused_range


def main():
    directory, expected = Path(sys.argv[1]), int(sys.argv[2])
    shard_paths = sorted(directory.glob("*.log"))
    failures = Counter()
    seen = set()
    times, reducer_times = defaultdict(list), defaultdict(list)
    energies = []
    spans = {}
    for path in shard_paths:
        lines = [line.split(",") for line in path.read_text().splitlines()]
        if any(line[0] == "level" for line in lines):
            levels = read_levels(path)
        else:
            levels = {}
        backend = next((row[1] for row in lines if row[0] == "interval-backend"), "mpmath")
        domain = {int(row[1]): row[2] == "1" for row in lines if row[0] == "tail-domain"}
        assert domain.keys() == levels.keys()
        shard_spans = {int(row[1]): F(row[2]) for row in lines if row[0] == "normalizer-span"}
        assert shard_spans.keys() == levels.keys() and not spans.keys() & shard_spans.keys()
        spans.update(shard_spans)
        for row in lines:
            if row[0] in ("profile-ns", "rejected"):
                key = int(row[1])
                assert key not in seen and 0 <= key < expected
                seen.add(key)
                if row[0] == "profile-ns":
                    times[backend].append(int(row[2]))
                else:
                    failures["runtime preflight"] += 1
        for row in (row for row in lines if row[0] == "arithmetic"):
            key, basis, width = int(row[1]), F(row[2]), F(row[3])
            started = perf_counter_ns()
            ratio = center_energy(levels[key], rotation_ulps=FUSED_ROTATION_ULPS) / ENERGY_BUDGET
            range_ok = fused_range(levels[key]) < 1 << 62
            reducer_times[backend].append(max(0, perf_counter_ns() - started))
            energies.append(ratio)
            gates = {
                "basis": basis <= BASIS_BUDGET,
                "width": width <= WIDTH_BUDGET,
                "center": ratio <= 1,
                "all-draw range": range_ok,
                "tail domain": domain[key],
            }
            if not all(gates.values()):
                failures["interval/reducer"] += 1
                failures.update(gate for gate in gates if not gates[gate])
    print(f"Completed keys: {len(seen)}/{expected}.")
    passed = len(seen) - failures["runtime preflight"] - failures["interval/reducer"]
    print(f"Prospective fused implementation-hop arithmetic gate: {passed}/{len(seen)} passed.")
    print("Failed checks:", dict(failures))
    if passed == len(seen) and passed:
        lower = int(10**6 * 0.05**(1 / passed))
        assert F(lower, 10**6)**passed <= F(1, 20) < F(lower + 1, 10**6)**passed
        print(f"One-sided 95% exact binomial lower limit: {lower / 10**6:.6f} (IID key law).")
    for backend, values in sorted(times.items()):
        ms = [t / 1e6 for t in values]
        p95 = quantiles(ms, n=100, method="inclusive")[94] if len(ms) > 1 else ms[0]
        print(f"{backend} interval profile wall time: median {median(ms):.3f} ms, "
              f"p95 {p95:.3f} ms ({len(ms)} profiles); "
              f"reducer median {median(reducer_times[backend]) / 1e6:.3f} ms.")
    if energies:
        print(f"Largest fused energy fraction: {float(max(energies)):.6f}.")
    span_passed = sum(0 <= span <= SPAN_BUDGET for span in spans.values())
    print(f"Separate normalizer-span check at {float(SPAN_BUDGET):.1e}: "
          f"{span_passed}/{len(spans)} passed.")
    print("Prospective gate excludes the span check, digest provisioning and KAT equivalence.")


if __name__ == "__main__":
    main()
