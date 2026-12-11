"""Forward Rényi budget for a signing loop that retries whole FFT attempts.

This is a conditional composition calculation. It requires the same success
predicate in the reference and candidate attempt games, ideal fresh randomness,
and uniform bounds over the admitted keys, messages, salts and histories.
"""
from fractions import Fraction as F
from math import isqrt

from bounds import ln2_interval
from fft_budget import gaussian_moments
from signer_budget import leaf_moment
from ideal_attempt import ideal_failure

TRAVERSAL = 1024
REQUESTS = 1 << 64


def sqrt_upper(x):
    scale = 1 << 128
    numerator = -(-x.numerator * scale**2 // x.denominator)
    return F(isqrt(numerator) + 1, scale)


def leaf_divergence(order, chi, ratio, missing, center_error, width_error):
    second, fourth = gaussian_moments()
    beta = 2 * order - 1
    assert beta <= 1023
    # The extrapolated Gaussian remains between widths 1 and 2, with a
    # tilt of less than .003, under the Gaussian moment envelope.
    domain = F(1, 2_000_000)
    assert max(center_error, width_error) <= domain
    assert 1 / (2 * F("1.85")**2) - beta * domain > F(1, 8)
    assert 1 / (2 * F("1.25")**2) + beta * domain < F(1, 2)
    assert 4 * beta * domain < F("0.003")
    q56 = missing + order * ratio ** (2 * order - 2) * chi
    fft = beta * (second * center_error**2 + fourth * width_error**2)
    return F(2 * order - 1, 2 * (order - 1)) * q56 + fft


def main():
    chi, ratio, tail = leaf_moment()
    alpha = 256
    center = F("1e-15")
    width = F("1.05e-15")
    log_m = (alpha - 1) * TRAVERSAL * leaf_divergence(alpha, chi, ratio, tail, center, width)
    log_m_high = (2 * alpha - 1) * TRAVERSAL * leaf_divergence(
        2 * alpha, chi, ratio, tail, center, width)
    assert 0 < log_m < 1 and 0 < log_m_high < 1
    excess = log_m / (1 - log_m)
    print("Illustration: exact-target Q56, assumed uniform center error <= 1e-15 and width error <= 1.05e-15.")
    print("Order 256, 2^64 requests, ideal capped or retrying game event probability <= 2^-128.")
    print("The failure probability bound is for the ideal one-attempt comparator.")
    lower_ln2, _ = ln2_interval()
    norm, coefficient, _ = ideal_failure()
    exact_model_failure = norm + coefficient
    print(f"Exact compressed comparator failure bound (under its hypotheses): "
          f"{float(exact_model_failure):.9e}")
    for failure in [F(0), exact_model_failure, *map(F, ("0.01", "0.1", "0.25", "0.5", "0.75", "0.9"))]:
        tilted = sqrt_upper(failure / (1 - log_m_high))
        assert tilted < 1
        for cap in (1, 2, 4, None):
            accumulation = (1 if cap == 1 else
                            (1 - tilted**cap) / (1 - tilted) if cap else 1 / (1 - tilted))
            divergence = REQUESTS * excess * accumulation / (alpha - 1)
            loss = F(128, alpha) + (alpha - 1) * divergence / (alpha * lower_ln2)
            cap_label = str(cap) if cap else "unbounded"
            print(f"  failure <= {float(failure):.6g}, cap {cap_label:9}: "
                  f"conditional bit-loss upper bound {float(loss):.6f}")
    def unbounded_loss(center_bound):
        lo = (alpha - 1) * TRAVERSAL * leaf_divergence(alpha, chi, ratio, tail,
                                                       center_bound, width)
        hi = (2 * alpha - 1) * TRAVERSAL * leaf_divergence(2 * alpha, chi, ratio,
                                                         tail, center_bound, width)
        tilted = sqrt_upper(exact_model_failure / (1 - hi))
        divergence = REQUESTS * lo / ((1 - lo) * (1 - tilted) * (alpha - 1))
        return F(128, alpha) + (alpha - 1) * divergence / (alpha * lower_ln2)

    lower, upper = F(0), F("1e-12")
    for _ in range(32):
        middle = (lower + upper) / 2
        if unbounded_loss(middle) <= 2:
            lower = middle
        else:
            upper = middle
    assert unbounded_loss(lower) <= 2 < unbounded_loss(upper)
    print(f"Certified sufficient uniform center allowance for 2-bit loss with unbounded "
          f"retries, under the other hypotheses: {float(lower):.9e}")
    print(f"2^64 times the cap-2 abort bound at ideal failure 1e-2: "
          f"{float(REQUESTS * F('0.01')**2):.6e} (vacuous as a coupling to an uncapped game).")
    print("The assumed uniform parameter errors and alignment of the ideal and implemented games are open.")


if __name__ == "__main__":
    main()
