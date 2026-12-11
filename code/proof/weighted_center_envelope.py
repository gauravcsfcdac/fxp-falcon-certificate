"""Level-wise center energy under a normalized split/merge model.

The arithmetic premises describe separate split, merge and shear operations.
The certified scalar signer uses this operation order.
"""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import sys

from retry_budget import sqrt_upper

U = F(1, 1 << 64)
ENERGY_BUDGET = F("7.603194e-24")
FUSED_ROTATION_ULPS = F("2.34")
FUSED_DRAW_LIMIT = 1 << 20


def fused_range(levels, draw_limit=FUSED_DRAW_LIMIT):
    """Bound the Q64 center walk even after the analytical residual stop."""
    assert len(levels) == 9
    # Draws occupy at most 1024 coefficient slots. Each joined merge
    # costs less than a factor two and one unit in normalized norm.
    sample = (32 * draw_limit + 1) << 8
    target = F(33)
    peak = F(0)
    for magnitude, _ in levels:
        # Parseval converts each normalized coefficient norm to a
        # spectral component bound with factor <=sqrt(512)<24.
        # Sums/differences in split and three-product shear and the
        # additions combining products cost at most a further factor 8.
        peak = max(peak, 192 * (target + sample + 1) * (magnitude + 1))
        # Exact subtraction is followed by a rounded complex product
        # and exact addition. One unit covers joined product rounding.
        target = 2 * ((1 + magnitude) * target + magnitude * sample + 1) + 1
    return peak


def center_energy(levels, *, use_shear_norm=True, rotation_ulps=2):
    # Parseval weights each size-m spectrum by 1/sqrt(m); split and
    # merge become isometries in the joint coefficient 2-norm.
    target = F(32)
    # Two initial target polynomials, each with a complex FFT sup
    # error at most 5.09e-16. Parseval removes the dimension factor.
    error = F("7.20e-16")
    assert error**2 >= 2 * F("5.09e-16")**2
    # One right residual per active node, with n/2 complex entries
    # (conjugates implicit). Each component is <=135*sqrt(n).
    # Sum the squared normalized norms across all nodes of the level.
    residual = F(4320)
    # A three-product complex multiply has component rounding errors
    # <= U and <= 1.5U. Split's extra half-rounds and duplicate merge
    # outputs are covered by 4U per coefficient before aggregation.
    assert F(1)**2 + F(3, 2)**2 < 4
    rounding = 4 * U * 32
    rotation = rotation_ulps * U
    for depth, (magnitude, coefficient_error) in enumerate(levels):
        # The completed right draw polynomial is the transform of fixed
        # integer outputs. In normalized coordinates a rounded rotation
        # perturbs the merge by <=2U in operator norm. Bound its internal
        # ideal norm by the final norm, using exact partial isometries.
        z_norm = target + residual
        z_error = F(0)
        for _ in range(8 - depth):
            z_error = (1 + rotation) * z_error + rotation * z_norm + rounding
        shear = ((sqrt_upper(4 + magnitude**2) + magnitude) / 2
                 if use_shear_norm else 1 + magnitude)
        error = (shear * error + magnitude * z_error
                 + coefficient_error * residual + rounding)
        target += (magnitude + coefficient_error) * residual
        assert 128 * (target + residual + 1) * (magnitude + 1) < 1 << 62
        if depth < 8:
            error = (1 + rotation) * error + rotation * target + rounding
    assert target + error + 20 < 1 << 20
    assert error < F("5e-7")
    return error**2


def main():
    root = Path(__file__).resolve().parents[1]
    profiles = defaultdict(dict)
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "bench/generic-tree-coefficients.log"
    for line in path.read_text().splitlines():
        if line.startswith("level,"):
            _, key, depth, magnitude, discrepancy = line.split(",")
            profiles[int(key)][int(depth)] = F(magnitude), F(discrepancy)
    assert profiles
    passed = 0
    for key, entries in sorted(profiles.items()):
        assert sorted(entries) == list(range(9))
        energy = center_energy([entries[i] for i in range(9)])
        passed += energy <= ENERGY_BUDGET
        print(f"key {key}: modeled center energy <= {float(energy):.9e}, "
              f"{float(energy / ENERGY_BUDGET):.3f} times the conditional budget")
    print(f"{passed}/{len(profiles)} trees meet the modeled weighted-energy allowance.")
    print("Finite-key arithmetic model. No all-key or fused-code certificate is asserted.")


if __name__ == "__main__":
    main()
