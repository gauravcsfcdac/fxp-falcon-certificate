"""Exact Falcon-512 cutoff boundary and sufficient leaf-error budgets."""
import csv
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SCALE = 1 << 64
LOGN = 9


def fixed_constant(text, name):
    declaration = re.search(rf"static const fpr {name}\[\] = \{{(.*?)\}};", text, re.S)
    entries = re.findall(r"UINT128\((0x[\da-f]+|\d+), (0x[\da-f]+|\d+)\)", declaration[1])
    hi, lo = (int(x, 0) for x in entries[LOGN])
    return hi * SCALE + lo


def main():
    upstream = ROOT / "upstream/fixed-point-c"
    header = (upstream / "fpr.h").read_text().split("#elif FALCON_FXP")[-1]
    sigma_min = fixed_constant(header, "fpr_sigma_min")
    inv_sigma = fixed_constant(header, "fpr_inv_sigma")

    def ccs(raw):
        return (sigma_min * raw + SCALE // 2) // SCALE

    onset = (SCALE**2 - SCALE // 2 + sigma_min - 1) // sigma_min
    last_equal = (SCALE**2 + SCALE // 2 - 1) // sigma_min
    assert ccs(onset - 1) < SCALE == ccs(onset) == ccs(last_equal) < ccs(last_equal + 1)
    print(f"First isigma encoding with ccs >= 1: {onset}")
    print(f"Exact ccs = 1 encodings: [{onset}, {last_equal}]")
    guard = (ROOT / "c/admission.h").read_text()
    lo = int(re.search(r"FXP_LEAF_MIN UINT64_C\((\d+)\)", guard)[1])
    hi = int(re.search(r"FXP_LEAF_MAX UINT64_C\((\d+)\)", guard)[1])
    sigma_lower = Fraction("1.2778336969128335860256340575729042")
    sigma_upper = Fraction("1.8205")
    assert lo == -((-SCALE) // sigma_upper)
    assert hi == onset - 1
    assert 0 < ccs(lo) <= ccs(hi) < SCALE
    assert sigma_lower <= Fraction(SCALE, hi) <= Fraction(SCALE, lo) <= sigma_upper
    print(f"Research guard: [{lo}, {hi}], proved 0 < ccs < 1 and nominal width interval.")


    code = (upstream / "ntrugen/src/ng_falcon.c").read_text()
    dual_limit = int(re.search(r"fxr_lt\(sn, fxr_of_scaled32\((\d+)\)", code)[1])
    dual_cap = Fraction(dual_limit - 1, 1 << 32)
    diagonal_onset = Fraction(onset, inv_sigma) ** 2
    ideal_cap = max(Fraction(16822), dual_cap)
    assert 0 < diagonal_onset - ideal_cap
    # If the true dual mean were bounded by the largest accepted Q32 encoding,
    # certify the remaining headroom without rounding square roots numerically.
    leaf_error = Fraction(1, 10**15)
    assert (onset - leaf_error * SCALE) ** 2 > ideal_cap * inv_sigma**2
    first_half_error = Fraction(9, 10**6)
    assert (onset - first_half_error * SCALE) ** 2 > 16822 * inv_sigma**2
    with localcontext() as ctx:
        ctx.prec = 55

        def dec(x):
            return Decimal(x.numerator) / Decimal(x.denominator)

        print(f"Exact unrounded normalization onset diagonal: {dec(diagonal_onset):.30f}")
        print(f"Largest admitted Q32 dual norm encoding: {dec(dual_cap):.30f}")
        print(f"Diagonal headroom with exact dual mean <= Q32 cap: {dec(diagonal_onset - dual_cap):.12e}")
        headroom = (Decimal(onset) - dec(ideal_cap).sqrt() * inv_sigma) / SCALE
        print(f"Corresponding real isigma headroom: {headroom:.12e}")
        print("Sufficient combined budget: if true dual mean can exceed the Q32 cap by")
        print("at most 1e-10, an absolute leaf isigma error <= 1e-15 still excludes onset.")
    assert (onset - leaf_error * SCALE) ** 2 > (
        dual_cap + Fraction(1, 10**10)) * inv_sigma**2

    print("First root half: exact diagonal <= 16822, isigma error <= 9e-6 suffices.")
    with (ROOT / "bench/reachability.csv").open() as report:
        rows = list(csv.DictReader(report))
    for mode in ("dynamic", "expanded"):
        sample = [row for row in rows if row["mode"] == mode]
        assert len(sample) == 128
        largest = max(sample, key=lambda row: int(row["max_isigma_q64"]))
        maximum = int(largest["max_isigma_q64"])
        counts = [sum(int(row[field]) for row in sample)
                  for field in ("calls", "ccs_equal_one", "ccs_above_one", "isigma_ge_one")]
        print(f"{mode}: {len(sample)} keys, {counts[0]} calls, max {maximum} "
              f"(key {largest['key']}), gap {(onset - maximum) / SCALE:.9g}, "
              f"ccs=1 {counts[1]}, ccs>1 {counts[2]}, isigma>=1 {counts[3]}")


if __name__ == "__main__":
    main()
