"""Exact rational binary-kernel bounds and a local SMT range obligation."""
from fractions import Fraction as F
from math import factorial
from pathlib import Path
import re

from z3 import Ints, Or, Solver, unsat

ROOT = Path(__file__).resolve().parents[1]
U = F(1, 1 << 64)
MIN = F("1.2778336969128335860256340575729042")
MAX = F("1.8205")
D = 1 / (2 * MAX**2)


def ln2_interval(terms=64):
    # ln(2) = 2 atanh(1/3). Bound the tail by a geometric series.
    lower = sum(F(2, (2 * n + 1) * 3 ** (2 * n + 1)) for n in range(terms))
    return lower, lower + F(9, 4 * 3 ** (2 * terms + 1))


def exp_neg_interval(x):
    # Alternating Taylor on x/128, then seven outward-rounded squarings.
    assert 0 <= x <= 128
    scale = 1 << 192
    x /= 128
    term = total = F(1)
    for k in range(1, 41):
        term *= -x / k
        total += term
    lower = int((total - term * x / 41) * scale)
    upper = -(-total * scale // 1)
    for _ in range(7):
        lower = lower * lower // scale
        upper = -(-upper * upper // scale)
    return F(lower, scale), F(upper, scale)


def proposal_error():
    body = (ROOT / "upstream/fxp-falcon-py/fxp/samplerz_fxp.py").read_text()
    body = re.search(r"RCDT_FLOOR = \[(.*?)\]", body, re.S)[1]
    boundaries = [int(n) for n in re.findall(r"\d+", body)]
    weights = [exp_neg_interval(D * j * j) for j in range(20)]
    # For j>=19, w(j+1)/w(j) <= exp(-39d).
    q = exp_neg_interval(D * 39)[1]
    tail = weights[19][1] / (1 - q)
    lower_norm = sum(w[0] for w in weights[:19])
    upper_norm = sum(w[1] for w in weights[:19]) + tail
    errors = []
    for i, observed in enumerate(boundaries, 1):
        lo = sum(w[0] for w in weights[i:19]) / upper_norm
        hi = (sum(w[1] for w in weights[i:19]) + tail) / lower_norm
        sampled = F(observed, 1 << 72)
        errors.append(max(abs(lo - sampled), abs(hi - sampled)))
    # Adjacent survival differences give L1 <= 2 sum boundary
    # errors, including the zero empirical survival at j=19.
    return 2 * (sum(errors) + tail / lower_norm)


def certify_segments(low, high):
    table = (ROOT / "c/constants.h").read_text().split("segmented[32][7]")[1]
    coeffs = [int(x, 16) for x in re.findall(r"0x[0-9a-f]+", table)]
    assert len(coeffs) == 32 * 7
    for segment in range(32):
        lower = exp_neg_interval(high * segment / 32)[0]
        upper = exp_neg_interval(low * segment / 32)[1]
        row = coeffs[7 * segment:7 * segment + 7]
        for n, c in enumerate(row):
            assert c <= (1 << 62) * lower * low**n / factorial(n)
            assert (1 << 62) * upper * high**n / factorial(n) < c + 1
            if n:
                assert c <= row[n - 1]
    return (high / 32)**7 / factorial(7) + F(14, 1 << 62)


def main():
    low, high = ln2_interval()
    taylor = (ROOT / "c/constants.h").read_text().split("};")[0]
    coeffs = [int(x, 16) for x in re.findall(r"0x[0-9a-f]+", taylor)]
    for n, c in enumerate(coeffs):
        assert c <= (1 << 63) * low**n / factorial(n)
        assert (1 << 63) * high**n / factorial(n) < c + 1
        if n:
            assert c <= coeffs[n - 1]
    assert abs(F(0x269F178307778416) * U - D) < U
    assert abs(F(0x147201BF1F7A74A9C) * U - MIN) < U
    inv = 0x171547652B82FE178 * U
    assert max(abs(inv - 1 / low), abs(inv - 1 / high)) < U

    j, a, b, c = Ints("j a b c")
    for bits in (16, 32, 48, 56):
        m = 1 << bits
        # Conservative bounds in base 2; also contain natural-domain coefficients.
        assert (1 / (2 * MIN**2) - D) / low + 5 * U < F(1, 4)
        assert (1 / MIN**2) / low + 9 * U < 1
        assert (1 / (2 * MIN**2)) / low + 6 * U < F(1, 2)
        for proposal in range(19):
            solver = Solver()
            solver.add(j == proposal, 0 <= a, a < m // 4,
                       0 <= b, b < m, 0 <= c, c < m // 2)
            expanded = a * proposal**2 + b * proposal + c
            horner = (a * proposal + b) * proposal + c
            solver.add(Or(expanded != horner, expanded < 0, expanded + m >= 1 << 64))
            assert solver.check() == unsat

    # j=0 has two signs with total proposal mass > 1/3.
    # c > 2/3 and exp(-x) > 1-x >= 2/3 for both signs.
    # Therefore A > 4/27 > 1/8 on the finite ideal-with-RCDT comparator.
    assert 1 - F(3024686241123004913666, 1 << 72) > F(1, 3)
    assert MIN / MAX > F(2, 3)
    assert 1 / (2 * MIN**2) < F(1, 3)
    proposal = proposal_error()
    print(f"RCDT vs infinite half-Gaussian L1 <= {float(proposal):.9e}")
    for bits, degree in ((32, 8), (48, 12), (56, 16)):
        # 4096 Q64 units cover all input/preparation rounding after amplification.
        exponent = F(343, 1 << bits) + 4096 * U
        approximation = high**(degree + 1) / factorial(degree + 1)
        evaluation = F(2 * degree + 2, 1 << 63)
        acceptance = exponent + approximation + evaluation + 5 * U
        print(f"binary{bits}d{degree}: acceptance <= {float(acceptance):.9e}, "
              f"finite-law TV <= {float(8 * acceptance):.9e}, "
              f"infinite-law TV <= {float(8 * (acceptance + proposal)):.9e}")
    segmented_error = F(343, 1 << 56) + 4096 * U + certify_segments(low, high) + 5 * U
    print(f"segmented56: acceptance <= {float(segmented_error):.9e}, "
          f"infinite-law TV <= {float(8 * (segmented_error + proposal)):.9e}")
    print("Verified: exact Taylor coefficient floors, constant envelopes, "
          "and Q16/Q32/Q48/Q56 Horner/expanded range for j=0..18.")


if __name__ == "__main__":
    main()
