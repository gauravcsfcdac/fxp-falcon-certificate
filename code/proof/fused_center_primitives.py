"""Exact local envelope for the fused degree-four split/merge formulas."""
from fractions import Fraction as F
from pathlib import Path
import re
import sys

from z3 import Reals, SolverFor, unsat

from compare_center_certificates import read_levels
from weighted_center_envelope import ENERGY_BUDGET, center_energy

U = F(1, 1 << 64)


def check_q64_primitives():
    # fpr_mul splits signed raw inputs x=S*xh+xl and y=S*yh+yl.
    # Only low*low has discarded bits. Each cross term is in signed
    # 128-bit range, and left shifting the unsigned high*high word
    # implements multiplication by S in the word ring.
    scale = 1 << 64
    high_min, high_max = -(scale // 2), scale // 2 - 1
    assert (scale - 1)**2 + scale // 2 < 1 << 128
    for product in ((scale - 1) * high_min, (scale - 1) * high_max,
                    high_min**2, high_min * high_max, high_max**2):
        assert -(1 << 127) <= product < 1 << 127
    xh, xl, yh, yl = Reals("xh xl yh yl")
    expanded = scale**2 * xh * yh + scale * (xh*yl + yh*xl) + xl*yl
    solver = SolverFor("QF_NRA")
    solver.add((scale*xh+xl)*(scale*yh+yl) != expanded)
    assert solver.check() == unsat
    # The low limb computes floor((xl*yl+S/2)/S). This is the
    # rounded full product modulo 2^128 by the identity above.
    # fpr_half computes floor((x+1)/2) for a signed raw x away
    # from the signed-word endpoint, using arithmetic right shift.
    print("Q64 multiplication expands into in-range limbs and rounds within half an ulp.")
    print("Signed decoding requires the rounded result in range and the target's arithmetic right shift.")


def check_mirror_step():
    # The split of positive spectral values a,b has arithmetic
    # diagonal A, harmonic diagonal H, and coefficient ratio L times
    # a fixed unit phase. For c/a,c/b, the diagonal children are c/H
    # and c/A and the signed coefficient ratio is -L.
    a, b, c, x, y, arithmetic, harmonic, ratio = Reals("a b c x y A H L")
    solver = SolverFor("QF_NRA")
    solver.add(a > 0, b > 0, c > 0, a * x == c, b * y == c)
    solver.add(2 * arithmetic == a + b, harmonic * (a + b) == 2 * a * b,
               ratio * (a + b) == a - b)
    for actual, expected in (
        (harmonic*(x+y), 2*c),
        (arithmetic*2*x*y, c*(x+y)),
        (x-y, -ratio*(x+y)),
    ):
        solver.push()
        solver.add(actual != expected)
        assert solver.check() == unsat
        solver.pop()
    # Repeating the local identity gives the reversed-child mapping at
    # every depth. At paired leaves, sqrt(d)*sqrt(c/d)=sqrt(c)=q.
    print("Exact mirror split: reciprocal diagonals swap children and negate the LDL coefficient (SMT).")


def constant(name):
    path = Path(__file__).resolve().parents[1] / "upstream/fixed-point-c/fpr.h"
    match = re.search(rf"fpr {name} = \{{ UINT128\(0, (0x[0-9a-f]+)\)", path.read_text())
    assert match is not None
    return int(match[1], 16) * U


def main():
    check_q64_primitives()
    check_mirror_step()
    half_ulp = U / 2
    split_error, merge_error = F("0.826") * U, F("0.651") * U
    for name, square, bound in (
        ("fpr_invsqrt8", F(1, 8), split_error),
        ("fpr_invsqrt2", F(1, 2), merge_error),
    ):
        value = constant(name)
        assert (value - bound)**2 <= square <= (value + bound)**2
    # Input norm² = (|a|²+|b|²)/2. The fused split's high branch
    # is (a-b) rotated by [[1,1],[-1,1]] times invsqrt8.
    # ||a-b|| <= 2||input||, so its coefficient error is <= 2*sqrt(2)*split_error.
    split_rotation_squared = 8 * split_error**2
    # In the merge the one rounded rotation is shared by the +/- outputs.
    # Parseval cancels the duplication by 1/2 in the squared norm.
    merge_rotation_squared = 2 * merge_error**2
    rotation_ulps = F("2.34")
    assert split_rotation_squared <= (rotation_ulps * U)**2
    assert merge_rotation_squared <= U**2
    # The four rounded split coordinates each cost <=U/2. For merge,
    # only the two rotated components round before exact additions.
    assert 4 * half_ulp**2 <= U**2 and 2 * half_ulp**2 <= U**2
    print("Pinned invsqrt8 and invsqrt2 errors are below 0.826 and 0.651 Q64 ulps.")
    print("Fused degree-four split/merge operator perturbation <= 2.34 / 1 ulps;")
    print("absolute joined rounding <= 1 ulp, assuming no intermediate overflow.")
    for path in sys.argv[1:]:
        levels = read_levels(path)
        energies = [center_energy(p, rotation_ulps=rotation_ulps) for p in levels.values()]
        print(f"{Path(path).name}: {sum(e <= ENERGY_BUDGET for e in energies)}/{len(energies)} "
              f"pass this arithmetic model; maximum budget fraction {float(max(energies)/ENERGY_BUDGET):.6f}.")
    print("Exact mirror algebra and local rounding only; compiled caller ranges and code alignment remain open.")


if __name__ == "__main__":
    main()
