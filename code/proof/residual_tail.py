"""An ideal spectral residual tail bound for recursive center accounting."""
from fractions import Fraction as F

from bounds import exp_neg_interval
from exact_target import pi_interval
from ideal_attempt import SIGMA, ideal_failure

N = 512
REQUESTS = 1 << 64
MIN_SPECTRUM = 510
RADIUS = 135


def tail_bounds():
    pi, _ = pi_interval()
    decay = exp_neg_interval(2 * pi**2 * F("1.25")**2)[1]
    relative = 2 * decay / (1 - decay)
    normalization = ((1 + relative) / (1 - relative)) ** (2 * N)
    # A Fourier-coordinate linear functional on coefficient residuals
    # has Euclidean norm <=sqrt(m). In the subtree Gram inner product,
    # its squared norm is then <=m/min_eigenvalue. Completing the
    # square in each conditional leaf gives the corresponding MGF.
    exponent = F(RADIUS**2 * MIN_SPECTRUM, 2) / SIGMA**2
    per_real_coordinate = 2 * normalization * exp_neg_interval(exponent / 2)[1] ** 2
    # A generous count covers both sides, both components and all levels.
    coordinates_per_attempt = 1 << 16
    norm, coeff, _ = ideal_failure()
    attempt_failure = norm + coeff
    total = REQUESTS * coordinates_per_attempt * per_real_coordinate / (1 - attempt_failure)
    return per_real_coordinate, total


def main():
    per_real_coordinate, total = tail_bounds()
    assert total < F(1, 1 << 150)
    print("Ideal subtree bound: Pr[|one real spectral residual component| > "
          "135*sqrt(subtree coefficient count)].")
    print(f"One component tail <= {float(per_real_coordinate):.9e}")
    print(f"Union over 2^64 ideal compressed requests and geometric retries <= {float(total):.9e}")
    print("Requires the exact subtree Gram eigenvalue floor 510, minimum leaf width 1.25, "
          "and exact orthogonal Gaussian recursion. The finite-precision center propagation "
          "on this event is a separate proof obligation.")


if __name__ == "__main__":
    main()
