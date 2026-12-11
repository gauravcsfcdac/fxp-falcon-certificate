"""Replay observed integer draws in a 256-bit FFT signer on research inputs."""
import os
import sys
from collections import defaultdict
from functools import cache
from pathlib import Path
from types import SimpleNamespace

import mpmath as mp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "upstream/fxp-falcon-py/experiments"))
import _precision_ref as precision
from _precision_ref import _mp_adj, _mp_ffldl_fft, _mp_fft, _mp_merge_fft, _mp_split_fft

if os.environ.get("FXP_CENTER_BACKEND") == "arb":
    from flint import acb, arb, ctx

    ctx.prec = 256

    def nearest_integer(value):
        result = (value + arb("0.5")).floor().unique_fmpz()
        assert result is not None
        return int(result)

    mp = SimpleNamespace(mpf=arb, mpc=acb, sqrt=lambda value: value.sqrt(),
                         conj=lambda value: value.conjugate(), fsum=sum,
                         nint=nearest_integer,
                         nstr=lambda value, digits: value.str(digits, radius=False))
    precision.mpmath = mp

# The reference routines treat roots as read-only. Memoize the roots at
# their fixed 256-bit working precision across target replays.
precision._mp_roots = cache(precision._mp_roots)

Q = 12289
S = 1 << 64
INV_SIGMA = mp.mpf(0x018B6C2DE64C7CA6) / S


def ifft(values):
    if len(values) == 2:
        left, right = values
        return [(left + right).real / 2, (left - right).imag / 2]
    a, b = map(ifft, _mp_split_fft(values))
    return [v for pair in zip(a, b) for v in pair]


def subtree(diagonal):
    a, b = _mp_split_fft(diagonal)
    return _mp_ffldl_fft([[a, b], [_mp_adj(b), a]])


def key_tree(coefficients):
    f, g, F, G = (_mp_fft(coefficients[i::4]) for i in range(4))
    diagonal = [abs(a)**2 + abs(b)**2 for a, b in zip(f, g)]
    cross = [a * mp.conj(b) + c * mp.conj(d) for a, b, c, d in zip(G, g, F, f)]
    low = [a / b for a, b in zip(cross, diagonal)]
    tree = [low, subtree(diagonal), subtree([Q * Q / a for a in diagonal])]
    return f, F, tree


def target(key, hashed, fractional):
    f, F, _ = key
    h = _mp_fft(hashed)
    pair = ([-a * b / Q for a, b in zip(h, F)], [a * b / Q for a, b in zip(h, f)])
    if not fractional:
        return pair
    result = []
    for poly in pair:
        coeffs = [x * Q for x in ifft(poly)]
        ints = [int(mp.nint(x)) for x in coeffs]
        assert max(abs(x - y) for x, y in zip(coeffs, ints)) < mp.mpf("1e-60")
        result.append(_mp_fft([mp.mpf(x % Q) / Q for x in ints]))
    return tuple(result)


def walk(tree, t0, t1, draw):
    low, left, right = tree
    if len(t0) == 2:
        def leaf(center, diag):
            width = mp.sqrt(diag[0].real) * INV_SIGMA
            z = mp.mpc(draw(center[0].real, width), draw(center[0].imag, width))
            return [z, mp.conj(z)]

        z1 = leaf(t1, right)
        corrected = [a + (b - c) * d for a, b, c, d in zip(t0, t1, z1, low)]
        z0 = leaf(corrected, left)
    else:
        z1 = _mp_merge_fft(*walk(right, *_mp_split_fft(t1), draw))
        corrected = [a + (b - c) * d for a, b, c, d in zip(t0, t1, z1, low)]
        z0 = _mp_merge_fft(*walk(left, *_mp_split_fft(corrected), draw))
    return z0, z1


def convolve(a, b):
    n = len(a)
    result = [0] * n
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            k = i + j
            if k < n:
                result[k] += x * y
            else:
                result[k - n] -= x * y
    return result


def exact_signature(coefficients, target_pair, draws):
    left, right = [
        [int(mp.nint(Q * (a - b))) for a, b in zip(ifft(t), ifft(z))]
        for t, z in zip(target_pair, draws)
    ]
    f, g, F, G = (coefficients[i::4] for i in range(4))
    first_product = convolve(left, g)
    other_product = convolve(right, G)
    neg_f = convolve(left, f)
    neg_F = convolve(right, F)
    s1 = [a + b for a, b in zip(first_product, other_product)]
    s2 = [-a - b for a, b in zip(neg_f, neg_F)]
    assert all(x % Q == 0 for x in s1 + s2)
    return [x // Q for x in s1], [x // Q for x in s2]


def replay(key, hashed, samples, mode):
    errors, width_errors, width_squared = [], [], []
    tape = iter(samples)

    def draw(mu, isigma):
        observed_mu, observed_width, out = next(tape)
        errors.append(abs(observed_mu - mu))
        width_errors.append(abs(observed_width - isigma))
        width_squared.append((1 / observed_width - 1 / isigma)**2)
        return out

    targets = target(key, hashed, mode == "expanded")
    draws = walk(key[2], *targets, draw)
    assert len(errors) == 1024 and next(tape, None) is None
    center_energy = mp.fsum(e**2 for e in errors)
    weighted = 11 * center_energy + 132 * mp.fsum(width_squared)
    return max(errors), max(width_errors), weighted, center_energy, targets, draws


def main():
    results = defaultdict(list)
    reconstructed = 0
    rejected = 0
    expanded_only = len(sys.argv) >= 2
    expected_keys = int(sys.argv[1]) if expanded_only else 4
    targets_per_key = int(sys.argv[2]) if len(sys.argv) == 3 else 1
    expected_count = expected_keys * targets_per_key
    max_energy = mp.mpf(0)
    replayed_keys = set()
    for line in sys.stdin:
        kind, *rest = line.strip().split(",")
        values = list(map(int, rest))
        if kind == "B":
            key_id, *coefficients = values
            key = key_tree(coefficients)
        elif kind == "M":
            mode = ("dynamic", "expanded")[values[0]]
        elif kind == "H":
            hashed, samples = values, []
        elif kind == "C":
            hi, lo, width, out = values
            hi -= S if hi >= S // 2 else 0
            samples.append((mp.mpf(hi) + mp.mpf(lo) / S, mp.mpf(width) / S, out))
            if len(samples) == 1024:
                center, width, weighted, center_energy, targets, draws = replay(key, hashed, samples, mode)
                results[mode].append((key_id, center, width, weighted))
                if os.environ.get("FXP_CENTER_HOP_WITNESS") == "1":
                    # The stored width is the reciprocal of the observed word.
                    assert all(mp.mpf("0.5") <= inverse <= 1 / mp.mpf("1.2")
                               for _, inverse, _ in samples)
                    rms = mp.sqrt(center_energy / 1024)
                    assert rms > mp.mpf("2.6e-12")
                    print(f"key {key_id}: center RMS {mp.nstr(rms, 12)}, "
                          "strictly above 2.6e-12; candidate widths in [1.2, 2]")
                samples = []
                replayed_keys.add(key_id)
                max_energy = max(max_energy, center_energy)
                print(f"key {key_id}, {mode}: center {mp.nstr(center, 9)}, "
                      f"isigma {mp.nstr(width, 9)}, center energy {mp.nstr(center_energy, 12)}, "
                      f"mean weighted squared error "
                      f"{mp.nstr(weighted / 1024, 9)}", flush=True)
        elif kind == "S":
            assert mode == "expanded"
            norm, *parts = values
            if targets_per_key > 1:
                continue
            expected = exact_signature(coefficients, targets, draws)
            observed = (parts[::2], parts[1::2])
            if expected != observed:
                spans = [max(abs(a - b) for a, b in zip(x, y))
                         for x, y in zip(expected, observed)]
                negated = [max(abs(a + b) for a, b in zip(x, y))
                           for x, y in zip(expected, observed)]
                squared = [sum(a * a for a in v) for v in (*expected, *observed)]
                raise ValueError(f"reconstruction mismatch: direct {spans}, negated {negated}, "
                                 f"squared norms {squared}, reported left norm {norm}")
            assert norm == sum(x * x for x in expected[0])
            reconstructed += 1
        elif kind == "R":
            assert expanded_only and values == [key_id]
            rejected += 1
            print(f"key {key_id}: width preflight rejected", flush=True)
        elif kind != "X":
            raise ValueError(kind)
    for mode in (("expanded",) if expanded_only else ("dynamic", "expanded")):
        rows = results[mode]
        if targets_per_key == 1:
            assert len(rows) + rejected == expected_count and rows
        else:
            assert len(rows) >= expected_count - rejected and rows
            assert len(replayed_keys) == expected_keys
        _, center, _, _ = max(rows, key=lambda row: row[1])
        width = max(row[2] for row in rows)
        print(f"{mode}: {len(rows)} common-output replays; maximum center error {mp.nstr(center, 9)}, "
              f"maximum per-position isigma error {mp.nstr(width, 9)}, maximum mean weighted "
              f"squared error {mp.nstr(max(row[3] for row in rows) / 1024, 9)}")

    if reconstructed:
        assert reconstructed == len(results["expanded"])
        print("Exact integer reconstruction matched both signature parts and the "
              f"left norm accumulator on all {reconstructed} expanded replays.")
    if expanded_only:
        print(f"Expanded keys: {expected_keys}, requested targets per key: {targets_per_key}, "
              f"preflight rejections: {rejected}.")
        ceiling = mp.mpf("7.603194e-24")
        print(f"Maximum observed center energy: {mp.nstr(max_energy, 12)}. "
              f"Enforced ceiling / observed maximum: {mp.nstr(ceiling / max_energy, 8)}.")


if __name__ == "__main__":
    main()
