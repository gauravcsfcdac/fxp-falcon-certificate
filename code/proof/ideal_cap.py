"""Couple capped and uncapped ideal compressed-signature games."""
from fractions import Fraction as F

from ideal_attempt import ideal_failure
from retry_budget import REQUESTS


def main():
    norm, coefficient, _ = ideal_failure()
    failure = F("0.00005")
    assert norm + coefficient < failure
    threshold = F(1, 1 << 160)
    cap = 1
    while REQUESTS * failure**cap > threshold:
        cap += 1
    assert cap == 16
    print(f"Uniform ideal attempt rejection envelope: <= {float(failure):.9e}")
    print(f"At {REQUESTS} requests the cap-{cap} coupling failure is <= "
          f"{float(REQUESTS * failure**cap):.9e} < 2^-160.")
    print(f"The cap-2 union bound is {float(REQUESTS * failure**2):.9e} (vacuous).")
    print("Conditional on the ideal compressed predicate and fresh attempts.")
    print("This comparison is between the ideal games; the separate weighted Rényi")
    print("argument is needed to compare the capped C signer with the capped ideal game.")


if __name__ == "__main__":
    main()
