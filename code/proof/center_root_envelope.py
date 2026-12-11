"""Diagnostic scalar envelope for the root correction on residual-bounded paths."""
from fractions import Fraction as F

U = F(1, 1 << 64)


def main():
    target_error = F("5.09e-16")
    center_budget = F("8.65e-14")
    # Each complex residual has two real components, both bounded by
    # 135*sqrt(512). The exact initial target has coefficients in [0,1).
    residual = 4320
    exact_sample_spectrum = 512 + residual
    # Parent FFT merges are additions and a unit rotation. Each exact
    # child spectrum is obtained by splitting the parent, a contraction
    # in spectral sup norm. Its magnitude is therefore bounded here.
    merge_error = F(0)
    for _ in range(8):
        merge_error = (2 + 2 * U) * merge_error + 2 * U * exact_sample_spectrum + 4 * U
    print(f"Right sampled-polynomial merge envelope: {float(merge_error):.9e}")

    # Illustrative assumptions only: the L discrepancy rounds up the
    # complex discrepancy on the four checked keys, and |L_hat|<=25.
    # They are not a certificate for all admitted keys.
    l_error = F("6e-18")
    coefficient_term = residual * l_error
    corrected_target_error = (target_error + 25 * (target_error + merge_error)
                              + coefficient_term + 4 * U)
    print(f"Root L-coefficient term under the illustrative bound: {float(coefficient_term):.9e}")
    print(f"Corrected-target envelope before downstream splits: {float(corrected_target_error):.9e}")
    print(f"Ratio to the sufficient uniform leaf center allowance: "
          f"{float(corrected_target_error / center_budget):.2f}")
    remaining = (center_budget - target_error - 25 * target_error
                 - coefficient_term - 4 * U) / 25
    assert remaining > 0
    print(f"Merge allowance if the root is allocated the entire leaf budget: "
          f"{float(remaining):.9e}")
    print("The scalar sup-norm envelope does not certify the needed center bound.")
    print("The largest term is propagated FFT merge roundoff under this envelope, "
          "not a measured error or a lower bound.")


if __name__ == "__main__":
    main()
