"""Uniform Q56 leaf moments and a conditional adaptive-transcript budget."""
from fractions import Fraction as F
from math import factorial
from pathlib import Path
import re

from bounds import D, MAX, MIN, U, exp_neg_interval, ln2_interval, proposal_error

ROOT = Path(__file__).resolve().parents[1]


def half_gaussian():
    """Enclose ideal half-Gaussian probabilities and validate the pinned C table."""
    weights = [exp_neg_interval(D * j * j) for j in range(20)]
    tail = weights[19][1] / (1 - exp_neg_interval(D * 39)[1])
    low_norm = sum(lo for lo, _ in weights[:19])
    high_norm = sum(hi for _, hi in weights[:19]) + tail
    source = (ROOT / "upstream/fixed-point-c/sign.c").read_text()
    body = re.search(r"static const uint32_t dist\[\] = \{(.*?)\}", source, re.S)[1]
    limbs = [int(x) for x in re.findall(r"(\d+)u", body)]
    cuts = [1 << 72] + [
        (hi << 48) | (mid << 24) | lo
        for hi, mid, lo in zip(limbs[::3], limbs[1::3], limbs[2::3])
    ] + [0]
    assert len(cuts) == 20
    python_source = (ROOT / "upstream/fxp-falcon-py/fxp/samplerz_fxp.py").read_text()
    python_table = re.search(r"RCDT_FLOOR = \[(.*?)\]", python_source, re.S)[1]
    assert cuts[1:-1] == [int(x) for x in re.findall(r"\d+", python_table)]
    entries = [
        (F(cuts[j] - cuts[j + 1], 1 << 72), lo / high_norm, hi / low_norm)
        for j, (lo, hi) in enumerate(weights[:19])
    ]
    return entries, tail / low_norm


def leaf_moment():
    _, ln_hi = ln2_interval()
    polynomial = ln_hi**17 / factorial(17) + 34 * 2 * U
    absolute = 2 * U
    entries, tail = half_gaussian()
    normalizer_lo = F(0)
    components = [F(0), F(0), F(0)]
    chi_unnormalized = F(0)
    raw_ratio = F(1)
    for j, (empirical, q_lo, q_hi) in enumerate(entries):
        exponent = (j * j + j + 1) * (F(1, 1 << 56) + 10 * U)
        # The unshifted fractional exponential lies in [1/2, 1].
        # Four times the kernel/scale absolute error plus twice the
        # exponent error bounds their combined multiplicative error.
        relative = 2 * exponent + 4 * (polynomial + 5 * U)
        x_max = (j + 1)**2 / (2 * MIN**2) - D * j * j
        p_lo = MIN / MAX * exp_neg_interval(x_max)[0]
        proposal = max(abs(empirical - q_lo), abs(empirical - q_hi))
        # (a*p + b)^2 / (q*p) = (a^2*p + 2*a*b + b^2/p)/q.
        # The sum over the two signs cancels the proposal's factor of 1/2.
        a = empirical * relative + proposal
        b = empirical * absolute
        normalizer_lo += q_lo * p_lo
        terms = (a * a / q_lo, 2 * a * b / q_lo, b * b / (p_lo * q_lo))
        components = [x + y for x, y in zip(components, terms)]
        chi_unnormalized += sum(terms)
        raw_ratio = max(raw_ratio, empirical / q_lo * (1 + relative))
    # Use the established uniform L1 envelope to control normalization.
    worst_exponent = F(343, 1 << 56) + 4096 * U
    l1 = worst_exponent + polynomial + 5 * U + proposal_error()
    assert l1 < normalizer_lo
    normalizer_factor = 1 / (1 - l1 / normalizer_lo)
    z_lo = 2 * sum(exp_neg_interval(j * j / (2 * MIN**2))[0] for j in range(1, 8))
    tail_gaussian = 2 * exp_neg_interval(D * 19**2)[1] / (1 - exp_neg_interval(D * 39)[1])
    missing_mass = min(tail / normalizer_lo, tail_gaussian / z_lo)
    chi_on_support = (
        normalizer_factor**2 * chi_unnormalized / normalizer_lo
        + (normalizer_factor**2 - 1) * missing_mass
    )
    ratio = raw_ratio * normalizer_factor
    # Keep the subsequent high-order powers small while rounding outwards.
    grid = 10**12
    ratio = F(-(-ratio * grid // 1), grid)
    print(f"Ideal attempt normalizer lower bound: {float(normalizer_lo):.9f}")
    print("Unnormalized supported second-moment terms (arithmetic+RCDT, cross, cutoff): "
          + ", ".join(f"{float(v):.6e}" for v in components))
    return chi_on_support, ratio, missing_mass


def main():
    chi, ratio, missing = leaf_moment()
    print("Direction: Q56 implementation || ideal infinite Gaussian, identical encoded inputs.")
    print(f"Uniform chi-square over proposal support: {float(chi):.9e}")
    print(f"Uniform full leaf chi-square upper bound: {float(chi + missing):.9e}")
    print(f"Upper bound on the normalized likelihood ratio: {float(ratio):.12f}")
    print(f"Ideal accepted mass outside proposal support: <= {float(missing):.9e}")
    calls = (1 << 64) * 1024
    print("Illustration: 2^64 requests, one 1024-leaf traversal per request.")
    for alpha in (2, 16, 32, 64, 128, 256):
        # Taylor around likelihood ratio 1; the first-order term averages to zero.
        leaf = missing + F(alpha, 2) * max(1, ratio ** (alpha - 2)) * chi
        transcript = calls * leaf
        loss = 128 / alpha + float(transcript) * (alpha - 1) / alpha / log2_e_denom()
        print(f"  order {alpha:3}: D_leaf <= {float(leaf):.6e}, "
              f"D_transcript <= {float(transcript):.6e}, illustrative bit loss <= {loss:.6f}")
    alpha = 256
    leaf = missing + F(alpha, 2) * ratio ** (alpha - 2) * chi
    for traversals in (1, 2, 4):
        loss = 128 / alpha + float(calls * traversals * leaf) * (alpha - 1) / alpha / log2_e_denom()
        print(f"  order 256, cap {traversals} traversals/request: "
              f"illustrative bit loss <= {loss:.6f}")
    threshold = 64 * ln2_interval()[1]
    narrow = F(1 << 64, 14435950560918633888)
    x = F(19**2, 2) / narrow**2 - D * 18**2
    assert x > threshold + F(1, 100)
    print("Reverse direction on full support: infinite (allowed r=0, narrowest width, "
          "j=18 and b=1 have a zero cutoff but positive ideal mass).")


def log2_e_denom():
    # A lower enclosure is conservative for the conversion from nats to bits.
    return float(ln2_interval()[0])


if __name__ == "__main__":
    main()
