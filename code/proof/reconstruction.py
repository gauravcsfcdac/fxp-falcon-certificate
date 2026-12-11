"""A scalar Q64 rounding envelope for the exact-target reconstruction."""
from fractions import Fraction as F
from pathlib import Path
import re

from exact_target import U, check_twiddles

ROOT = Path(__file__).resolve().parents[1]


def transform(magnitude, error, twiddle, stages=8):
    for _ in range(stages):
        error = (2 + 4 * twiddle) * error + 4 * twiddle * magnitude + 4 * U
        magnitude *= 2
    return magnitude, error


def main():
    radius = int(re.search(r"FXP_DRAW_LIMIT = 1 << (\d+)",
        (ROOT / "c/q56_sampler.h").read_text())[1])
    draw_limit = 1 << radius
    twiddle = max(check_twiddles(), U)
    invsqrt2 = 0xB504F333F9DE6485 * U
    assert (invsqrt2 - U)**2 < F(1, 2) < (invsqrt2 + U)**2

    basis, basis_error = transform(F(256), F(0), twiddle)
    draws, draws_error = transform(F(2 * draw_limit), F(0), twiddle)
    target, target_error = transform(F(2), U, twiddle)
    residual, residual_error = draws + target, draws_error + target_error

    # Two complex products and an exact addition per output spectrum.
    magnitude = 2 * basis * residual
    error = 2 * (basis * residual_error + residual * basis_error
                 + basis_error * residual_error + 4 * U)
    magnitude, error = transform(magnitude, error, twiddle)
    assert 8 * (magnitude + error) < 1 << 63
    coefficient_error = error / 256 + U
    assert coefficient_error < F(1, 2)
    assert 32767**2 > 34034726

    print(f"Enforced absolute draw bound: {draw_limit}")
    print(f"Maximum reconstruction stage magnitude (including guard factor): "
          f"{float(8 * (magnitude + error)):.8e}")
    print(f"Q64 reconstruction coefficient error <= {float(coefficient_error):.8e}")
    print("Exact integer rounding follows when modular targets and basis identities hold.")
    print("Research exact-target code rejects coefficients outside the signed 16-bit range "
          "before casting; such coefficients already violate the Falcon-512 norm limit.")
    print("Scope: scalar reconstruction of bounded integer draws, separately from recursive center accuracy.")


if __name__ == "__main__":
    main()
