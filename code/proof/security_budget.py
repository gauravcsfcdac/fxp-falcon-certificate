"""Count the assumptions needed for a numerical refreshed-signer claim."""
from fractions import Fraction as F

from bounds import ln2_interval
from fixed_nonce_rom import FAILURE
from lattice_bridge import SPAN_BUDGET
from randomness_budget import ATTEMPTS
from refreshed_nonce_rom import ADVERSARY_HASH_QUERIES, ORDER
from retry_budget import REQUESTS


def main():
    ln2_lower, _ = ln2_interval()
    inputs = ADVERSARY_HASH_QUERIES + ATTEMPTS * REQUESTS + 1
    failure = FAILURE / (1 - SPAN_BUDGET) + F(1, 1 << 1622)
    rom_moment = inputs * (ORDER - 1) * SPAN_BUDGET**2 / (8 * ln2_lower)
    extraction = failure / ((1 - failure) * ln2_lower)
    lattice_order = 1536
    lattice_moment = (REQUESTS * (lattice_order - 1) * (2 * SPAN_BUDGET)**2
                      / (8 * ln2_lower))
    for baseline in (112, 120, 123, 128):
        # Bounding each Hölder loss at the initial exponent is conservative.
        # The two 0.01-bit reserves cover the nonce/cap and stopped-tail terms.
        loss = (F(baseline, ORDER) + F(baseline, lattice_order) + F(baseline, 256)
                + rom_moment + extraction + lattice_moment + F("1.49") + F("0.02"))
        ordinary_loss = loss + F(1, 7) / ln2_lower
        assert ordinary_loss < F("2.75")
        print(f"Input bound 2^-{baseline}: certified exponent >= "
              f"{float(baseline-loss):.4f} (admitted) or "
              f"{float(baseline-ordinary_loss):.4f} (ordinary, if p >= 7/8), before RNG advantages.")
    # 2^(-1/4) <= 1/(1 + ln(2)/4) <= 8/9.
    assert ln2_lower > F(1, 2)
    assert F(8, 9) + F(1, 16) < 1
    print("For a 2^-120 total target, sufficient conditions are an ordinary-key solver "
          "bound <= 2^-123, p >= 7/8, and combined RNG advantage <= 2^-124.")
    print("These are sufficient assumptions, not concrete estimates of the open terms.")


if __name__ == "__main__":
    main()
