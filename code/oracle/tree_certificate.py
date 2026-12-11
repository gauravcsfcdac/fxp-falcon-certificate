"""Enclose ideal tree values and compare exact stored Q64 words on test keys."""
import hashlib
import os
import struct
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from math import nextafter, inf
import sys
from time import perf_counter_ns
from types import SimpleNamespace

USE_ARB = os.environ.get("FXP_INTERVAL_BACKEND", "mpmath") == "arb"
if USE_ARB:
    from flint import acb, arb, ctx, fmpz_poly, nmod_poly

    ctx.prec = 192
    iv = SimpleNamespace(mpf=arb, mpc=acb, pi=arb.pi(), cos=arb.cos,
                         sin=arb.sin, sqrt=arb.sqrt, exp=arb.exp)
    lower, upper_endpoint = arb.lower, arb.upper
    SIGN_INTERVAL = arb(0, 1)
else:
    from mpmath import iv

    iv.prec = 192
    lower = lambda x: x.a
    upper_endpoint = lambda x: x.b
    SIGN_INTERVAL = iv.mpf([-1, 1])
N = 512
S = 1 << 64
INV_SIGMA = iv.mpf(0x018B6C2DE64C7CA6) / S


def roots():
    result = [iv.mpc(0)]
    for i in range(1, N):
        angle = iv.pi * int(f"{i:010b}"[::-1], 2) / 1024
        result.append(iv.mpc(iv.cos(angle), iv.sin(angle)))
    return result


GM = roots()


def fft(coeffs):
    values = [iv.mpc(a, b) for a, b in zip(coeffs[:N // 2], coeffs[N // 2:])]
    stride = N // 2
    for level in range(1, 9):
        groups = 1 << level
        half = stride // 2
        for i in range(groups // 2):
            w = GM[i + groups]
            for j in range(i * stride, i * stride + half):
                a, b = values[j], values[j + half] * w
                values[j], values[j + half] = a + b, a - b
        stride = half
    return values


def tree(spectrum, logn):
    if logn == 1:
        return [iv.sqrt(spectrum[0]) * INV_SIGMA]
    mean, harmonic, l10 = [], [], []
    for i, (x, y) in enumerate(zip(spectrum[::2], spectrum[1::2])):
        mean.append((x + y) / 2)
        harmonic.append(2 * x * y / (x + y))
        l10.append(GM[(1 << (logn - 1)) + i] * (x - y) / (x + y))
    matrix = [z.real for z in l10] + [z.imag for z in l10]
    return matrix + tree(mean, logn - 1) + tree(harmonic, logn - 1)


def exact_tree(values):
    assert len(values) == 4 * N and all(-128 <= x <= 127 for x in values)
    polys = [values[i::4] for i in range(4)]
    f_coeff, g_coeff, F_coeff, G_coeff = polys
    # Check f is invertible modulo q by evaluating at all roots of X^N+1.
    q = 12289
    if USE_ARB:
        modulus = [1] + [0] * (N - 1) + [1]
        assert nmod_poly(f_coeff, q).gcd(nmod_poly(modulus, q)).degree() == 0
        fz, gz, Fz, Gz = map(fmpz_poly, polys)
        assert (fz * Gz - gz * Fz) % fmpz_poly(modulus) == fmpz_poly([q])
    else:
        primitive = pow(11, 12, q)
        assert pow(primitive, N, q) == q - 1
        for i in range(N):
            root = pow(primitive, 2 * i + 1, q)
            value = 0
            for coefficient in reversed(f_coeff):
                value = (root * value + coefficient) % q
            assert value != 0
        determinant = [0] * N
        for i in range(N):
            for j in range(N):
                term = f_coeff[i] * G_coeff[j] - g_coeff[i] * F_coeff[j]
                if i + j < N:
                    determinant[i + j] += term
                else:
                    determinant[i + j - N] -= term
        assert determinant == [12289] + [0] * (N - 1)
    f, g, F, G = map(fft, polys)
    basis = [getattr(x, component) for poly in (g, [-x for x in f], G, [-x for x in F])
             for component in ("real", "imag") for x in poly]
    diag = [a.real**2 + a.imag**2 + b.real**2 + b.imag**2 for a, b in zip(f, g)]
    l10 = [(G_i * iv.mpc(g_i.real, -g_i.imag) + F_i * iv.mpc(f_i.real, -f_i.imag)) / w
           for G_i, g_i, F_i, f_i, w in zip(G, g, F, f, diag)]
    expected = [z.real for z in l10] + [z.imag for z in l10] + tree(diag, 9)
    # Positive arithmetic and harmonic means stay inside the spectral
    # endpoints. The mirrored subtree starts with q²/diag.
    spectrum_floor = min(lower(x) for x in diag + [12289**2 / x for x in diag])
    widths, leaves = [], []

    def leaf_widths(offset, size):
        if size == 1:
            leaves.append(offset)
            inverse = expected[offset]
            widths.extend((1 / inverse, inverse / (12289 * INV_SIGMA**2)))
            return offset + 1
        middle = leaf_widths(offset + size, size // 2)
        return leaf_widths(middle, size // 2)

    assert leaf_widths(N, N // 2) == len(expected)
    width_floor = min(lower(x) for x in widths)
    tail_domain = spectrum_floor >= 510 and width_floor >= iv.mpf("1.25")
    # The walker uses each of these direct/mirrored leaf widths twice.
    # Bound the log range of the product of conditional normalizers.
    log_span = iv.mpf(0)
    for width in widths:
        decay = iv.exp(-2 * iv.pi**2 * lower(width)**2)
        eps = upper_endpoint(2 * decay / (1 - decay))
        assert eps < 1
        # log((1+eps)/(1-eps)) <= 2*eps/(1-eps).
        log_span += 4 * eps / (1 - eps)
    return expected, basis, leaves, tail_domain, upper_endpoint(log_span)


def q64(hi, lo):
    return iv.mpf(hi - S if hi >= S // 2 else hi) + iv.mpf(lo) / S


def width_error(actual, expected, leaves, include_energy=False):
    u = iv.mpf(1) / S
    inv_sigma = 0x018B6C2DE64C7CA6
    mirror_constant = 12289 * ((inv_sigma**2 + S // 2) // S) * u
    mirror_constant_exact = 12289 * INV_SIGMA**2
    error = direct_lower = iv.mpf(0)
    energy_lower = energy_upper = iv.mpf(0)
    relative_energy = iv.mpf(0)
    relative_max_lower = relative_max_upper = iv.mpf(0)
    for i in leaves:
        left = actual[i]
        assert lower(left) >= iv.mpf("0.5")
        # The defined scalar divider bounds inv(left) by (6/left+2) ulps.
        mirror_error = (6 / left + 2) * u * mirror_constant + u / 2
        mirror = mirror_constant / left + SIGN_INTERVAL * upper_endpoint(mirror_error)
        direct_width = 1 / expected[i]
        mirror_width = expected[i] / mirror_constant_exact
        direct_error = abs(1 / left - direct_width)
        direct_lower = max(direct_lower, lower(direct_error))
        mirror_error = abs(1 / mirror - mirror_width)
        for interval, exact_width in ((direct_error, direct_width), (mirror_error, mirror_width)):
            lo, hi = max(0, lower(interval)), upper_endpoint(interval)
            error = max(error, hi)
            # Each stored and mirrored inverse width is used for both
            # scalar coordinates at its degree-two leaf pair.
            if include_energy:
                energy_lower += 2 * iv.mpf(lo)**2
                energy_upper += 2 * iv.mpf(hi)**2
                relative = interval / exact_width
                relative_energy += 2 * relative**2
                relative_max_lower = max(relative_max_lower, lower(relative))
                relative_max_upper = max(relative_max_upper, upper_endpoint(relative))
    relative_rms = iv.sqrt(relative_energy / (4 * len(leaves)))
    return (error, direct_lower, lower(energy_lower), upper_endpoint(energy_upper),
            (relative_max_lower, relative_max_upper), (lower(relative_rms), upper_endpoint(relative_rms)))


def upper(bound):
    return Decimal.from_float(bound).quantize(Decimal("1e-25"), rounding=ROUND_CEILING)


def complex_bounds(values, offset, size):
    return [abs(iv.mpc(values[offset + i], values[offset + i + size // 2]))
            for i in range(size // 2)]


def level_bounds(actual, expected):
    # Root and all stored left-subtree nodes share the expanded-key format.
    # A mirrored exact/hatted coefficient has the same norm and discrepancy
    # under the corresponding permutation and sign change.
    result = [(0.0, 0.0) for _ in range(9)]
    errors = [a - b for a, b in zip(actual, expected)]

    def visit(offset, size, depth):
        if size == 1:
            return offset + 1
        mag = max(nextafter(float(upper_endpoint(x)), inf) for x in complex_bounds(actual, offset, size))
        err = max(nextafter(float(upper_endpoint(x)), inf) for x in complex_bounds(errors, offset, size))
        a, b = result[depth]
        result[depth] = max(a, mag), max(b, err)
        if depth == 0:
            return visit(offset + size, size // 2, depth + 1)
        middle = visit(offset + size, size // 2, depth + 1)
        return visit(middle, size // 2, depth + 1)

    assert visit(0, N, 0) == len(actual)
    return result


def main():
    print(f"interval-backend,{'arb' if USE_ARB else 'mpmath'}")
    completed = 0
    position = None
    for line in sys.stdin:
        kind, *rest = line.strip().split(",")
        words = list(map(int, rest))
        if kind == "B":
            assert position is None
            key = words[0]
            profile_start = perf_counter_ns()
            expected, basis, leaves, tail_domain, log_span = exact_tree(words[1:])
            position = 0
            actual_words = []
            basis_count = 0
            digest = hashlib.shake_256(b"fxp-falcon center certificate v1")
            root = inner = basis_error = 0.0
        elif kind == "P":
            assert position == 0 and basis_count < 2048
            hi, lo = words
            digest.update(struct.pack("<QQ", lo, hi))
            basis_error = max(basis_error, nextafter(float(
                upper_endpoint(abs(q64(hi, lo) - basis[basis_count]))), inf))
            basis_count += 1
        elif kind == "T":
            assert position is not None
            assert basis_count in (0, 2048)
            hi, lo = words
            digest.update(struct.pack("<QQ", lo, hi))
            actual = q64(hi, lo)
            actual_words.append(actual)
            error = nextafter(float(upper_endpoint(abs(actual - expected[position]))), inf)
            if position < N:
                root = max(root, error)
            else:
                inner = max(inner, error)
            position += 1
            if position == len(expected):
                print(f"key {key}: root component error <= {upper(root)}, "
                      f"stored subtree component error <= {upper(inner)}", flush=True)
                for depth, (mag, err) in enumerate(level_bounds(actual_words, expected)):
                    print(f"level,{key},{depth},{upper(mag)},{upper(err)}")
                if basis_count:
                    include_energy = "--width-energy" in sys.argv[2:]
                    width_upper, direct_lower, energy_lo, energy_hi, relative_max, relative_rms = width_error(
                        actual_words, expected, leaves, include_energy,
                    )
                    width = upper(nextafter(float(width_upper), inf))
                    direct = Decimal.from_float(nextafter(float(direct_lower), -inf)).quantize(
                        Decimal("1e-25"), rounding=ROUND_FLOOR)
                    basis_bound = upper(basis_error)
                    print(f"arithmetic,{key},{basis_bound},{width}")
                    print(f"direct-width-lower,{key},{max(Decimal(0), direct)}")
                    if include_energy:
                        lo = Decimal.from_float(nextafter(float(energy_lo), -inf))
                        hi = Decimal.from_float(nextafter(float(energy_hi), inf))
                        unit = Decimal("1e-47")
                        print(f"width-energy,{key},{max(Decimal(0), lo.quantize(unit, rounding=ROUND_FLOOR))},"
                              f"{hi.quantize(unit, rounding=ROUND_CEILING)}")
                        for metric, (lo, hi) in (("max", relative_max), ("rms", relative_rms)):
                            lo = Decimal.from_float(nextafter(float(lo), -inf))
                            hi = nextafter(float(hi), inf)
                            print(f"relative-width-{metric},{key},"
                                  f"{max(Decimal(0), lo.quantize(Decimal('1e-25'), rounding=ROUND_FLOOR))},"
                                  f"{upper(hi)}")
                    print(f"normalizer-span,{key},{upper(nextafter(float(log_span), inf))}")
                    print(f"tail-domain,{key},{int(tail_domain)}")
                    print(f"digest,{key},{digest.hexdigest(32)}")
                    print(f"profile-ns,{key},{max(0, perf_counter_ns() - profile_start)}")
                position = None
                completed += 1
        elif kind == "R":
            assert position is None and len(words) == 1
            print(f"rejected,{words[0]},expanded-preflight")
            completed += 1
        elif kind != "X":
            raise ValueError(kind)
    expected_keys = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    assert position is None and completed == expected_keys
    print(f"192-bit directed interval calculations on {completed} keys, with all stored tree positions paired.")


if __name__ == "__main__":
    main()
