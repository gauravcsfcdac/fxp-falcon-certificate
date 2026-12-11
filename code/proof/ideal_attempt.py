"""Chernoff bounds for an exact FFT/Gaussian Falcon-512 attempt."""
from fractions import Fraction as F
from math import isqrt

from bounds import exp_neg_interval
from exact_target import pi_interval

Q = 12289
N = 512
SIGMA = F(1 << 64, 0x018B6C2DE64C7CA6)
NORM_SQUARED_LIMIT = 34034726


def ideal_failure():
    # Poisson summation on a one-dimensional Gaussian gives the real
    # zero-frequency normalizer, with a relative error at most eps for
    # every center. The geometric bound also applies to wider widths
    # in the quadratic exponential tilt.
    pi, _ = pi_interval()
    e = exp_neg_interval(2 * pi**2 * F("1.25")**2)[1]
    eps = 2 * e / (1 - e)
    normalizer = ((1 + eps) / (1 - eps)) ** (2 * N)
    t = F(1, 12)
    norm = normalizer * (1 - 2 * t) ** (-N)
    norm *= exp_neg_interval(t * NORM_SQUARED_LIMIT / SIGMA**2)[1]
    # An orthonormal Gram-Schmidt expansion gives a linear
    # sub-Gaussian bound on each output coordinate.
    coefficient = 2 * N * normalizer * exp_neg_interval(F(2048**2, 2) / SIGMA**2)[1]
    # A sufficient total compressed size bound from Cauchy-Schwarz,
    # conditional on passing the norm and per-coordinate checks.
    square = N * NORM_SQUARED_LIMIT
    ceil_sqrt = isqrt(square) + (isqrt(square) ** 2 < square)
    bits = 9 * N + ceil_sqrt // 128
    assert bits <= 8 * (752 - 41)
    return norm, coefficient, bits


def main():
    norm, coefficient, bits = ideal_failure()
    print("Ideal exact-Arithmetic Falcon-512 attempt, conditional on key and hashed target.")
    print("Assumes all conditional Gaussian widths >= 1.25, exact orthogonal norm identity, "
          "and fresh ideal leaf randomness.")
    print(f"Norm-rejection probability <= {float(norm):.9e}")
    print(f"Probability of any s2 coordinate outside [-2047,2047] <= {float(coefficient):.9e}")
    print(f"Compressed payload if both checks pass: at most {bits} bits (capacity 5688 bits).")
    assert norm + coefficient < F("0.01")
    print("Uniform ideal compressed-attempt failure budget < 0.01 under the stated model.")


if __name__ == "__main__":
    main()
