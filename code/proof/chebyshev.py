"""Certify the quantized degree-12 polynomial on the full unit interval."""
from fractions import Fraction as F
from math import comb, factorial
from pathlib import Path
import re

from bounds import U, ln2_interval

ROOT = Path(__file__).resolve().parents[1]


def subdivision(coefficients):
    left = [coefficients[0]]
    right = [coefficients[-1]]
    row = coefficients
    while len(row) > 1:
        row = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(row, row[1:])]
        left.append(row[0])
        right.append(row[-1])
    return left, right[::-1]


def main():
    body = (ROOT / "c/chebyshev12.h").read_text()
    coeff = [int(value, 16) for value in re.findall(r"0x[0-9a-f]+", body)]
    assert len(coeff) == 13 and all(a >= b for a, b in zip(coeff, coeff[1:]))
    degree = 24
    ln_lo, ln_hi = ln2_interval()
    # Dyadic enclosures keep subdivision inexpensive.
    scale = 1 << 192
    powers = []
    for i in range(degree + 1):
        c = F(coeff[i], 1 << 63) if i < len(coeff) else F(0)
        lo = c - ln_hi**i / factorial(i)
        hi = c - ln_lo**i / factorial(i)
        if i % 2:
            lo, hi = -hi, -lo
        powers.append((F(lo * scale // 1, scale), F(-(-hi * scale // 1), scale)))
    bernstein = []
    for j in range(degree + 1):
        intervals = [(F(comb(j, i), comb(degree, i)), powers[i]) for i in range(j + 1)]
        bernstein.append(tuple(sum(c * e[side] for c, e in intervals) for side in (0, 1)))

    target = F(2, 10**18)
    remainder = ln_hi**(degree + 1) / factorial(degree + 1)
    pending = [(bernstein, 0)]
    certified, maximum = 0, F(0)
    while pending:
        points, depth = pending.pop()
        error = max(max(abs(a), abs(b)) for a, b in points) + remainder
        if error <= target:
            certified += 1
            maximum = max(maximum, error)
            continue
        assert depth < 10
        left, right = subdivision(points)
        pending.extend(((left, depth + 1), (right, depth + 1)))
    print(f"Degree-12 quantized Chebyshev polynomial sup error <= {float(maximum):.9e}")
    print(f"Bernstein enclosure used {certified} subintervals.")
    assert coeff[0] == 1 << 63
    # Nonnegative Horner intermediates follow from monotonic coefficient
    # magnitudes and 0<=fraction<1. Each multiply floor adds at most 2U,
    # including final scaling. Reuse the earlier conservative Q56 budget.
    assert maximum + 26 * U <= ln_hi**17 / factorial(17) + 68 * U
    print("Including Horner and scaling floors, this is within the prior Q56 kernel budget.")


if __name__ == "__main__":
    main()
