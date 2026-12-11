"""Bound the resources of the stopped SHAKE/ChaCha hybrid."""
from fractions import Fraction as F
from math import factorial

from bounds import D, MAX, MIN, U, exp_neg_interval, ln2_interval, proposal_error
from retry_budget import REQUESTS, TRAVERSAL
from signer_budget import half_gaussian

ATTEMPTS = 16
PROPOSALS = 600


def acceptance_envelope():
    # Reuse the Q56 leaf-law normalizer and its unnormalized L1 error.
    # Their difference lower-bounds acceptance under fresh random bytes.
    entries, _ = half_gaussian()
    ideal_acceptance = sum(
        lower * MIN / MAX * exp_neg_interval(F((j + 1)**2, 2) / MIN**2 - D * j * j)[0]
        for j, (_, lower, _) in enumerate(entries)
    )
    ln2_hi = ln2_interval()[1]
    l1 = (F(343, 1 << 56) + 4096 * U + ln2_hi**17 / factorial(17)
          + 39 * 2 * U + proposal_error())
    assert ideal_acceptance - l1 > F(1, 4)
    return ideal_acceptance, l1


def main():
    ideal_acceptance, l1 = acceptance_envelope()
    # At most 11 reader calls per proposal. Each can trigger at most
    # one eight-block refill, including a read that discards padding.
    blocks_per_stream = 8 * (1 + TRAVERSAL * PROPOSALS * 11)
    streams = REQUESTS * ATTEMPTS
    xof_bytes = REQUESTS * (40 + ATTEMPTS * 56)
    tail = streams * TRAVERSAL * F(3, 4)**PROPOSALS
    assert blocks_per_stream < 1 << 26
    assert streams * blocks_per_stream < 1 << 94
    assert xof_bytes < 1 << 74
    assert tail < F(1, 1 << 171)

    print(f"Fresh-byte acceptance lower bound: {float(ideal_acceptance - l1):.9f}")
    print(f"At {PROPOSALS} proposals per leaf, truncation probability < 2^-171 "
          f"({float(tail):.9e}) over {REQUESTS} requests.")
    print(f"Resource limits: at most {streams} streams, {blocks_per_stream} ChaCha blocks "
          f"per stream, {streams * blocks_per_stream} blocks total, and {xof_bytes} RNG XOF bytes.")
    print("Concrete transfer adds the stopped hybrid distinguishing advantages and its truncation gap.")
    print("No numerical security bound is assigned to either concrete primitive.")


if __name__ == "__main__":
    main()
