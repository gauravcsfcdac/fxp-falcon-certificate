"""Measure sorted Q64 leaf widths against an independent 256-bit FFT tree."""
import sys
from collections import defaultdict
from pathlib import Path

import mpmath as mp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "upstream/fxp-falcon-py/experiments"))
from _precision_ref import _mp_fft

N = 512
S = 1 << 64
INV_SIGMA = mp.mpf(0x018B6C2DE64C7CA6) / S


def exact_leaves(spectrum):
    if len(spectrum) == 2:
        assert abs(spectrum[0] - spectrum[1]) < mp.mpf("1e-65")
        return [spectrum[0]]
    pairs = list(zip(spectrum[::2], spectrum[1::2]))
    arithmetic = [(a + b) / 2 for a, b in pairs]
    harmonic = [2 * a * b / (a + b) for a, b in pairs]
    return exact_leaves(arithmetic) + exact_leaves(harmonic)


def ground_truth(coefficients):
    ff = _mp_fft(coefficients[::2])
    gg = _mp_fft(coefficients[1::2])
    spectrum = [abs(a)**2 + abs(b)**2 for a, b in zip(ff, gg)]
    diagonals = exact_leaves(spectrum) + exact_leaves([12289**2 / x for x in spectrum])
    assert len(diagonals) == N
    full = sorted(mp.sqrt(x) * INV_SIGMA for x in diagonals for _ in range(2))
    left = sorted(mp.sqrt(x) * INV_SIGMA for x in diagonals[:N // 2])
    return full, left


def main():
    result = defaultdict(list)
    modes = ("dynamic", "expanded")
    active = None
    local_errors = defaultdict(list)
    left_values = []
    left_errors = []
    for line in sys.stdin:
        kind, *values = line.rstrip().split(",")
        if kind == "K":
            assert active is None
            key = int(values[0])
            exact, exact_left = ground_truth(list(map(int, values[1:])))
        elif kind in ("N", "R", "D"):
            a_hi, a_lo, b_hi, b_lo = map(int, values)
            a, b = mp.mpf(a_hi) + mp.mpf(a_lo) / S, mp.mpf(b_hi) + mp.mpf(b_lo) / S
            local = mp.sqrt(a) * INV_SIGMA if kind != "R" else 12289 * INV_SIGMA**2 / a
            local_errors[kind].append(abs(b - local))
            if kind == "N":
                left_values.append(b)
                if len(left_values) == N // 2:
                    left_errors.append(max(abs(x - y) for x, y in zip(sorted(left_values), exact_left)))
                    left_values.clear()
        elif kind == "X":
            print(f"Nonzero-imaginary LDL fallback calls: {int(values[0])}")
        elif kind == "M":
            assert active is None
            active = modes[int(values[0])]
            observed = []
        elif kind == "W":
            assert active is not None
            hi, lo = map(int, values)
            observed.append(mp.mpf(hi) + mp.mpf(lo) / S)
            if len(observed) == 2 * N:
                errors = [abs(a - b) for a, b in zip(sorted(observed), exact)]
                sigma_error = max(abs(1 / a - 1 / b) for a, b in zip(sorted(observed), exact))
                result[active].append((key, max(errors),
                                       mp.sqrt(mp.fsum(e**2 for e in errors) / (2 * N)),
                                       sigma_error))
                active = None
        else:
            raise ValueError(kind)
    assert active is None
    for mode in modes:
        rows = result[mode]
        assert len(rows) == 12
        key, worst, _, _ = max(rows, key=lambda row: row[1])
        print(f"{mode}: {len(rows)} keys, {2 * N * len(rows)} sorted leaf widths, "
              f"max error {mp.nstr(worst, 8)} (key {key}), "
              f"max per-key isigma RMSE {mp.nstr(max(row[2] for row in rows), 8)}, "
              f"max sigma error {mp.nstr(max(row[3] for row in rows), 8)}")
    if local_errors:
        assert len(left_errors) == 12
        print(f"Expanded stored widths: max sorted isigma error {mp.nstr(max(left_errors), 8)}")
        descriptions = {"N": "expanded normalization", "R": "mirror reconstruction",
                        "D": "dynamic normalization"}
        for kind, description in descriptions.items():
            print(f"{description}: {len(local_errors[kind])} evaluations, maximum local isigma "
                  f"error {mp.nstr(max(local_errors[kind]), 8)}")
    print("Sorted-width diagnostics only; pairing does not certify per-position errors.")


if __name__ == "__main__":
    main()
