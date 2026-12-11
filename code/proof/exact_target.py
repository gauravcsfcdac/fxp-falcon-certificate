"""Verify pinned Q64 FFT twiddles and an integer recovery range envelope."""
from fractions import Fraction as F
from math import factorial
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
S = 1 << 64
U = F(1, S)
N, Q = 512, 12289


def atan_interval(q, n=32):
    terms = [F((-1)**k, (2 * k + 1) * q**(2 * k + 1)) for k in range(n + 1)]
    return sum(terms[:-1]), sum(terms)


def pi_interval():
    a, b = atan_interval(5), atan_interval(239)
    return 16 * a[0] - 4 * b[1], 16 * a[1] - 4 * b[0]


def trig_midpoint(angle, sine):
    offset = int(sine)
    term = angle if sine else F(1)
    total = term
    for k in range(1, 33):
        power = 2 * k + offset
        term *= -angle**2 / (power * (power - 1))
        total += term
    next_power = 66 + offset
    remainder = 4**next_power / F(factorial(next_power))
    return total, remainder


def bitrev(i):
    return int(f"{i:010b}"[::-1], 2)


def check_twiddles():
    source = (ROOT / "upstream/fixed-point-c/fpr.c").read_text()
    body = source.rsplit("const fpr fpr_gm_tab[] = {", 1)[1].split("};")[0]
    raw = re.findall(r"UINT128\((0x[\da-f]+), (0x[\da-f]+)\)", body)
    p_lo, p_hi = pi_interval()
    assert 3 < p_lo <= p_hi < 4
    twiddle_error = F(0)
    for index in range(1, N):
        fraction = F(bitrev(index), 1024)
        midpoint = F(int((p_lo + p_hi) * fraction * (1 << 127)), 1 << 128)
        delta = max(abs(midpoint - p_lo * fraction), abs(p_hi * fraction - midpoint))
        for sine, (hi, lo) in enumerate(raw[2 * index:2 * index + 2]):
            fixed = (int(hi, 16) << 64) + int(lo, 16)
            if fixed >= 1 << 127:
                fixed -= 1 << 128
            ref, rem = trig_midpoint(midpoint, bool(sine))
            err = abs(F(fixed, S) - ref) + delta + rem
            assert err < 2 * U, (index, sine, float(err / U))
            twiddle_error = max(twiddle_error, err)
    return twiddle_error


def main():
    scale, remainder = divmod(S, Q)
    assert scale == (S - 1) // Q and remainder == (S - 1) % Q + 1
    for residue in range(Q):
        correction = residue * remainder + Q // 2
        result = residue * scale + correction // Q
        assert 0 <= correction < 1 << 32 and 0 <= result < S
        assert result == (residue * S + Q // 2) // Q
    print("All 12289 canonical residues give the same Q64 rounding without 128-bit division.")
    twiddle = check_twiddles()
    # Complex Euclidean norm. Each butterfly output in the forward and
    # inverse paths combines two values and one unit-modulus rotation.
    # The magnitude of twiddle error is <=2*twiddle, and an absolute
    # allowance of 4 ulps covers the fixed-point complex product rounding.
    local = 4 * U
    error, magnitude = F(0), F(256)
    for _ in range(8):
        error, magnitude = ((2 + 4 * twiddle) * error + 4 * twiddle * magnitude + local,
                            2 * magnitude)
    forward_error = error
    for _ in range(8):
        error, magnitude = ((2 + 4 * twiddle) * error + 4 * twiddle * magnitude + local,
                            2 * magnitude)
    recovery_error = error / 256 + U
    assert recovery_error < F(1, 2)
    assert 2 * magnitude < 1 << 62
    # Any signed byte input, including -128, is safe in the integer convolution.
    assert N * 128 * (Q - 1) < 1 << 31

    # The exact Q64 ratio has at most one half ulp error per real coefficient.
    error, magnitude = U, F(2)
    for _ in range(8):
        error, magnitude = ((2 + 4 * twiddle) * error + 4 * twiddle * magnitude + local,
                            2 * magnitude)
    print(f"Largest certified twiddle component error < {float(twiddle / U):.6f} ulps")
    print(f"Integer polynomial forward FFT complex error <= {float(forward_error):.6e}")
    print(f"FFT/iFFT integer coefficient recovery error <= {float(recovery_error):.6e}")
    print(f"Fractional residual target complex FFT error <= {float(error):.6e}")
    print("Scope: scalar Q64 FFT/iFFT on signed-byte secret polynomials and exact "
          "residues; excludes LDL and recursive center updates.")


if __name__ == "__main__":
    main()
