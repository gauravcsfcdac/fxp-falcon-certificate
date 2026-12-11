"""Exact joint law of byte count and decision in a lazy 64-bit comparison."""
from fractions import Fraction as F


def joint(cutoff):
    digits = cutoff.to_bytes(8, "big")
    for k, digit in enumerate(digits, 1):
        # Previous bytes must equal the cutoff prefix. The last byte
        # decides, with equality at byte eight counted as rejection.
        yield F(digit, 256**k), F(255 - digit + (k == 8), 256**k)


def main():
    midpoint = 1 << 56
    low, middle, high = (list(joint(t)) for t in (midpoint - 1, midpoint, midpoint + 1))
    for cutoff, rows in zip((midpoint - 1, midpoint, midpoint + 1), (low, middle, high)):
        assert sum(a for a, _ in rows) == F(cutoff, 1 << 64)
        assert all(a + r == F(255 + (k == 8), 256**k)
                   for k, (a, r) in enumerate(rows, 1))
    # A random, equal mixture of the adjacent cutoffs has the same
    # aggregate acceptance rate as the midpoint, and the same length
    # marginal. Its joint probability of first-byte success differs.
    assert sum(a for a, _ in middle) == (sum(a for a, _ in low) + sum(a for a, _ in high)) / 2
    assert middle[0][0] == F(1, 256)
    assert (low[0][0] + high[0][0]) / 2 == F(1, 512)
    print("Read-length marginal: P(L >= k) = 256^-(k-1) for k=1,...,8.")
    print("Joint acceptance at length k: cutoff byte k / 256^k.")
    print("Equal accept and length marginals can give first-byte acceptance 1/256 versus 1/512.")
    print("The witness compares abstract cutoffs and does not estimate leakage of actual Q56 inputs.")


if __name__ == "__main__":
    main()
