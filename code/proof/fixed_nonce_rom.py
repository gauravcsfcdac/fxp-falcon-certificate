"""Numerical terms in the classical ROM reduction for the fixed-nonce game."""
from fractions import Fraction as F
from math import isqrt

from bounds import exp_neg_interval, ln2_interval
from exact_target import pi_interval
from ideal_attempt import N, NORM_SQUARED_LIMIT
from lattice_bridge import SPAN_BUDGET
from retry_budget import REQUESTS

FAILURE = F("5e-5")


def main():
    pi_lower, _ = pi_interval()
    min_width = F("1.25")
    decay = exp_neg_interval(2 * pi_lower**2 * min_width**2)[1]
    epsilon = 2 * decay / (1 - decay)
    assert 2 * pi_lower * min_width**2 * (1 - epsilon)**2 > 9
    ln2_lower, _ = ln2_interval()
    normalization = 1 + SPAN_BUDGET / (1 - SPAN_BUDGET)
    assert normalization - 1 < F("3e-12")
    coset_failure = FAILURE * normalization
    assert coset_failure < F("0.000051")
    max_atom = 1 / ((1 - coset_failure) * 3**(2 * N))
    assert max_atom < F(1, 1 << 1622)

    nonce_collision = F(REQUESTS * (REQUESTS - 1), 2 * (1 << 320))
    assert nonce_collision < F(1, 1 << 193)
    square = 4 * NORM_SQUARED_LIMIT
    norm = isqrt(square) + 1
    assert (norm - 1)**2 < square < norm**2

    # log Z_t has range at most r. Restricting to the acceptance set
    # adds a log acceptance whose range is at most -log(1-coset_failure).
    span = SPAN_BUDGET + coset_failure / (1 - coset_failure)
    assert span < F("5.001e-5")
    # Even with just the signing inputs, the generic transcript transfer
    # using this span offers no concrete tightness at the stated scale.
    loose_bits = REQUESTS * span / ln2_lower
    print(f"SIS relation norm < {norm} (squared norm <= {square}).")
    print("Hidden programmed preimage max atom < 2^-1622.")
    print("Signing nonce collision probability < 2^-193.")
    print(f"Available accepted-syndrome log-span upper bound: {float(span):.9e}.")
    print(f"Pointwise transcript loss bound at 2^64 programmed inputs: {float(loose_bits):.9e} bits.")
    target = F("2e-11")
    order = 256
    target_loss = F(128, order) + REQUESTS * (order - 1) * target**2 / (8 * ln2_lower)
    assert target_loss < 1
    print(f"Span <= 2e-11 would cost <= {float(target_loss):.9f} bits at order 256 "
          "for a 2^-128 programmed-game event and 2^64 distinct inputs.")
    # Reserve 0.01 bit for the additive nonce and hidden-preimage terms
    # at a 2^-128 short-relation premise. Their normalized contribution
    # is below 2^-65 + 2^-1494, smaller than the reserved margin.
    failure_margin = F(1, 1 << 65) + F(1, 1 << 1494)
    assert failure_margin < F(1, 201)
    per_input_loss = (order - 1) * span**2 / (8 * ln2_lower)
    restricted_queries = (F("0.99") - F(128, order)) // per_input_loss
    assert restricted_queries >= 4_000_000
    print(f"With the existing span, the one-bit ROM budget holds for at most "
          f"{restricted_queries:,} distinct inputs at this order and reserve.")
    print("This gives a conditional lattice-game bound <= 2^-127 at that input budget, "
          "assuming a 2^-128 short-relation success bound.")
    # For this budget the fixed-nonce lattice event is at most 2^-127.
    # Recompute the other two transcript losses at the same input count.
    lattice_order = 1 << 16
    lattice_loss = (F(127, lattice_order)
        + restricted_queries * (lattice_order - 1) * SPAN_BUDGET**2 / (8 * ln2_lower))
    assert lattice_loss < F("0.002")
    c_loss = F(127, 256) + F("1.49") * restricted_queries / REQUESTS
    assert lattice_loss + c_loss + F("0.01") < F("0.51")
    print("Composed certified-signer bound <= 2^-126.49 plus signing RNG advantages "
          "at the restricted input budget and short-relation premise.")
    print("A tighter accepted-syndrome bound and hardness on the admitted key law are required.")


if __name__ == "__main__":
    main()
