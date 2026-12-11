"""Full-budget classical ROM calculation for nonce refresh on every attempt."""
from fractions import Fraction as F

from bounds import ln2_interval
from fixed_nonce_rom import FAILURE
from lattice_bridge import SPAN_BUDGET
from randomness_budget import ATTEMPTS
from retry_budget import REQUESTS

ADVERSARY_HASH_QUERIES = 1 << 64
ORDER = 544


def main():
    ln2_lower, _ = ln2_interval()
    inputs = ADVERSARY_HASH_QUERIES + ATTEMPTS * REQUESTS + 1
    signing_nonces = ATTEMPTS * REQUESTS
    reuse = F(signing_nonces * (signing_nonces - 1), 2 * (1 << 320))
    assert reuse < F(1, 1 << 185)

    # The hidden preimage at the forged input must itself be short
    # and distinct from the forgery for short-relation extraction.
    coset_failure = FAILURE / (1 - SPAN_BUDGET)
    extraction_failure = coset_failure + F(1, 1 << 1622)
    extraction_bits = extraction_failure / ((1 - extraction_failure) * ln2_lower)
    rom_loss = (F(128, ORDER) + extraction_bits
                + inputs * (ORDER - 1) * SPAN_BUDGET**2 / (8 * ln2_lower))
    assert rom_loss + F("0.01") < F("0.4")
    assert REQUESTS * coset_failure**ATTEMPTS < F(1, 1 << 160)

    # A 2^-127.6 bound on the uncapped lattice game, followed by the
    # exact walker comparison and then the implementation comparison.
    # The nonce varies across attempts, so the joint log range is 2r.
    lattice_order = 1536
    lattice_loss = (F("127.6") / lattice_order
        + REQUESTS * (lattice_order - 1) * (2 * SPAN_BUDGET)**2 / (8 * ln2_lower))
    c_loss = F("1.49") + F("127.6") / 256
    assert lattice_loss + c_loss + F("0.01") < F("2.2")
    assert ATTEMPTS * REQUESTS * (40 + 56) < 1 << 75

    print(f"At most {inputs} programmed inputs including signing attempts and final verification.")
    print(f"Order {ORDER} ROM loss <= {float(rom_loss):.9f} bits before the nonce/cap reserve.")
    print("Uncapped refreshed-nonce lattice game <= 2^-127.6 at a 2^-128 short-relation premise.")
    print(f"Joint nonce/signature walker transfer loss <= {float(lattice_loss):.9f} bits.")
    print("Conditional composed bound <= 2^-125.4 plus signing RNG advantages "
          "for the source model that matches the refreshed-nonce game.")
    # Conditioning an ordinary-key short-relation success bound on
    # admission multiplies it by at most 1/p, without testing admission
    # in the solver. The numerical estimate below assumes p >= 7/8.
    admission_loss = F(1, 7) / ln2_lower
    assert rom_loss + admission_loss + F("0.01") < F("0.6")
    print("If p >= 7/8 and the ordinary-key short-relation bound is 2^-128, "
          "the lattice bound is <= 2^-127.4.")
    # The walker and C moment charges are independent of event size,
    # and using a smaller baseline exponent reduces the Hölder losses.
    print("With those premises the refreshed signer bound is <= 2^-125.2 "
          "plus signing RNG advantages.")
    print("Applies to certified-refreshed. The fixed-nonce certified build has a different budget.")


if __name__ == "__main__":
    main()
