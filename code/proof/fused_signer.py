"""Check numerical premises of the loaded, schoolbook-target fused signer."""
from fractions import Fraction as F
from pathlib import Path
import re
import sys

from bounds import MAX, MIN
from exact_target import N, Q, S, U, check_twiddles
from reconstruction import transform
from weighted_center_budget import WIDTH_ERROR
from weighted_center_envelope import (
    ENERGY_BUDGET, FUSED_DRAW_LIMIT, FUSED_ROTATION_ULPS, center_energy, fused_range,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
from build_center_allowlist import BASIS_BUDGET, read_profiles
from compare_center_certificates import read_levels

ROOT = Path(__file__).resolve().parents[1]


def check_interface():
    source = (ROOT / "c/admission.h").read_text()
    lower, upper = (int(re.search(rf"FXP_LEAF_{end} UINT64_C\((\d+)\)", source)[1])
                    for end in ("MIN", "MAX"))
    assert MIN <= F(S, upper) <= F(S, lower) <= MAX
    assert F(S, upper) - WIDTH_ERROR > F("1.25")
    assert F(S, lower) + WIDTH_ERROR < F("1.85")
    # 4N working words plus N+N/2+...+8 for the recursive path.
    # The degree-four case uses local variables and arrays only.
    work_words = 4 * N + sum(1 << logn for logn in range(3, 10))
    # Hash target (512 uint16_t) and at most 16 bytes total alignment loss.
    assert 16 * work_words + 2 * N + 16 <= 100 * N + 15
    # Adding any signed-16 square when the accumulator is below 2^31
    # cannot cross 2^32 without first setting bit 31.
    assert (1 << 31) - 1 + (1 << 15)**2 < 1 << 32
    assert (1 << 15)**2 > 34034726


def check_reconstruction(draw_limit):
    fft_twiddle = check_twiddles()
    twiddle = max(U, fft_twiddle)
    basis, _ = transform(F(256), F(0), twiddle)
    # Fused degree-four merge has complex rotation error <1 ulp and
    # rounded product-vector error <1 ulp. The generic butterfly
    # bound therefore covers all eight stages of draw reconstruction.
    draws, draw_error = transform(F(2 * draw_limit), F(0), twiddle)
    target, target_error = transform(F(2), U, fft_twiddle)
    assert target_error <= F("5.09e-16")
    assert N * (Q - 1)**2 < 1 << 63
    # Inverse FFT recovers the signed-byte basis entries used by
    # the schoolbook target constructor. Profiles bound components,
    # so use twice that bound for one complex coefficient.
    basis_error = 2 * BASIS_BUDGET
    _, recovery_error = transform(basis, basis_error, twiddle)
    assert recovery_error / 256 + U < F(1, 2)
    residual, residual_error = draws + target, draw_error + target_error
    magnitude, error = transform(
        2 * basis * residual,
        2 * (basis * residual_error + residual * basis_error
             + basis_error * residual_error + 4 * U), twiddle,
    )
    assert 8 * (magnitude + error) < 1 << 62
    return error / 256 + U


def main():
    sampler = (ROOT / "c/q56_sampler.h").read_text()
    draw_limit = 1 << int(re.search(r"FXP_DRAW_LIMIT = 1 << (\d+)", sampler)[1])
    assert draw_limit == FUSED_DRAW_LIMIT
    check_interface()
    reconstruction_error = check_reconstruction(draw_limit)
    assert reconstruction_error < F("0.001")
    path = Path(sys.argv[1])
    rows, _ = read_profiles(path)
    profiles = read_levels(path)
    admitted = [key for key, (_, _, _, failures) in rows.items() if not failures]
    assert admitted
    peak = max(fused_range(profiles[key], draw_limit) for key in admitted)
    energy = max(center_energy(profiles[key], rotation_ulps=FUSED_ROTATION_ULPS) for key in admitted)
    assert peak < 1 << 62 and energy <= ENERGY_BUDGET
    print(f"{len(admitted)}/{len(rows)} profiles meet the loaded fused allowlist checks.")
    print(f"All-draw center-walk intermediate envelope: {float(peak):.6e} (<2^62).")
    print(f"Largest pre-stop center energy fraction: {float(energy / ENERGY_BUDGET):.6f}.")
    print("Width guard domain, scratch layout and saturation checked.")
    print(f"Reconstruction coefficient envelope evaluates to {float(reconstruction_error):.9e}.")
    print("Fused reconstruction coefficient error < 0.001 before exact integer rounding.")
    print("Schoolbook target, pinned scalar Q64 build, authenticated certified expanded words.")


if __name__ == "__main__":
    main()
