"""Summarize fresh-key admission using the production allowlist checks."""
from collections import Counter
from fractions import Fraction as F
from math import comb
import sys

from build_center_allowlist import read_profiles


def lower_confidence(successes, trials):
    """One-sided 95% Clopper–Pearson lower limit, rounded down."""
    grid = 10**6
    low, high = 0, grid
    while low + 1 < high:
        mid = (low + high) // 2
        p = F(mid, grid)
        tail = sum(comb(trials, k) * p**k * (1 - p)**(trials - k)
                   for k in range(successes, trials + 1))
        if tail <= F(1, 20):
            low = mid
        else:
            high = mid
    return F(low, grid)


def main():
    rows, rejected = read_profiles(sys.argv[1])
    assert rows.keys() | rejected == set(range(64))
    admitted = [margins for _, _, margins, failures in rows.values() if not failures]
    reasons = Counter(gate for _, _, _, failures in rows.values() for gate in failures)
    print(f"Fresh host-entropy Falcon-512 keys: {len(admitted)}/64 passed complete admission.")
    print(f"Expanded-tree and leaf-width preflight: {len(rows)}/64 passed.")
    for gate, count in sorted(reasons.items()):
        print(f"Certificate gate {gate}: {count} failed among preflight passes.")
    print(f"One-sided 95% lower confidence limit: {float(lower_confidence(len(admitted), 64)):.6f}.")
    if admitted:
        for gate in admitted[0]:
            ratios = [row[gate] for row in admitted]
            print(f"Admitted {gate} fraction of budget: {float(min(ratios)):.6f}–{float(max(ratios)):.6f}.")


if __name__ == "__main__":
    main()
