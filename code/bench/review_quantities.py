"""Recompute width charges, cohort span statistics and final timing ratios."""
from collections import Counter
import csv
from fractions import Fraction as F
from math import comb, log1p, log2, sqrt
from pathlib import Path
from statistics import median

from lattice_bridge import SPAN_BUDGET
from tight_gaussian_moments import normalized_gaussian_coefficients
from weighted_center_budget import transfer_budget
from weighted_center_envelope import ENERGY_BUDGET

ROOT = Path(__file__).resolve().parent


def read_span(paths):
    totals, failures = Counter(), Counter()
    for path in paths:
        rows = path.read_text().splitlines()
        backend = next((row.split(",")[1] for row in rows if row.startswith("interval-backend,")), "mpmath")
        spans = [F(row.split(",")[2]) for row in rows if row.startswith("normalizer-span,")]
        totals[backend] += len(spans)
        failures[backend] += sum(value > SPAN_BUDGET for value in spans)
    return totals, failures


def main():
    rows = (ROOT / "braga-tree-upstream.log").read_text().splitlines()
    width = max(F(row.split(",")[3]) for row in rows if row.startswith("arithmetic,"))
    print(f"Maximum unmodified Braga modeled width upper endpoint: {float(width):.13e}.")
    print("Width sensitivity assumes the other signer hypotheses independently hold.")
    for candidate in (F("1.05e-15"), F("3e-14"), width):
        charge = transfer_budget(moments=normalized_gaussian_coefficients,
                                 width_error=candidate, failure_bound=F("5.224e-5"))
        print(f"Uniform width allowance {float(candidate):.7e}: "
              f"moment exponent {float(charge(ENERGY_BUDGET)):.6f} bits.")
    baseline = transfer_budget(moments=normalized_gaussian_coefficients,
                               width_energy=F(0), failure_bound=F("5.224e-5"))(ENERGY_BUDGET)
    for mode in ("upstream", "defined", "projected"):
        profile = (ROOT / f"braga-tree-{mode}.log").read_text().splitlines()
        energies = [row.split(",")[1:] for row in profile if row.startswith("width-energy,")]
        assert len(energies) == 8
        for key, lower, upper in energies:
            charge = transfer_budget(moments=normalized_gaussian_coefficients,
                                     width_energy=F(upper), failure_bound=F("5.224e-5"))
            added = charge(ENERGY_BUDGET) - baseline
            print(f"{mode} key {key}: width energy [{float(F(lower)):.6e}, "
                  f"{float(F(upper)):.6e}]; added moment exponent <= {float(added):.6f} bits.")
    with (ROOT / "asiaccs-relative-width.log").open(newline="") as stream:
        relative = {(mode, metric, int(key)): (F(lo), F(hi))
                    for mode, metric, key, lo, hi in csv.reader(stream)}
    for mode in ("upstream", "projected"):
        maxima = [relative[mode, "relative-width-max", key][1] for key in range(8)]
        rms = [relative[mode, "relative-width-rms", key] for key in range(8)]
        rms_lower = min(lo for lo, _ in rms)
        rms_upper = max(hi for _, hi in rms)
        assert rms_lower > F(1, 1 << 60)
        print(f"{mode} Type 1 relative width maximum <= {float(max(maxima)):.9e}; "
              f"per-key RMS in [{float(rms_lower):.9e}, {float(rms_upper):.9e}].")
    for exponent in (60, 64):
        calls = 1024 * (1 << exponent) * (1 + 2**-14)
        log_cap = log1p(1 / (4 * calls))
        width_cap = sqrt(log_cap / (3 * 255))
        center_cap = sqrt(2 * log_cap / 255)
        print(f"Braga leading-term calibration at 2^{exponent} queries: "
              f"width {width_cap:.9e}, center {center_cap:.9e}.")
        for mode in ("upstream", "projected"):
            for metric in ("relative-width-max", "relative-width-rms"):
                bounds = [relative[mode, metric, key] for key in range(8)]
                above = sum(lo > width_cap for lo, _ in bounds)
                below = sum(hi <= width_cap for _, hi in bounds)
                print(f"  {mode} {metric}: {above}/8 above, {below}/8 below the leading threshold.")
    early, early_fails = read_span([ROOT / "fresh-key-profiles.log"])
    later, later_fails = read_span(sorted((ROOT / "fused-key-study").glob("*.log")))
    print(f"Earlier span failures and totals by backend: {dict(early_fails)} / {dict(early)}.")
    print(f"Later span failures and totals by backend: {dict(later_fails)} / {dict(later)}.")
    p = F(sum(later_fails.values()), sum(later.values()))
    n, k = sum(early.values()), sum(early_fails.values())
    plug_in = sum(comb(n, j) * p**j * (1-p)**(n-j) for j in range(k, n + 1))
    print(f"Plug-in binomial P(at least {k}/{n} failures): {float(plug_in):.6%}.")
    print(f"Empirical appendix conditioning cost: {-log2(float(1-p)):.6f} bits.")
    upper = F("0.00952")
    users, failed = sum(later.values()), sum(later_fails.values())
    numerator, denominator = upper.numerator, upper.denominator
    complement = denominator - numerator
    tail = complement**(users-failed) * sum(
        comb(users, j) * numerator**j * complement**(failed-j)
        for j in range(failed + 1)
    )
    assert 20 * tail < denominator**users
    print(f"One-sided 95% conservative failure limit: {float(upper):.5f}; "
          f"conditioning cost <= {-log2(float(1-upper)):.6f} bits (IID keys).")
    for session, cpu in (("repeat", 12), ("initial", 4)):
        path = ROOT / f"reference-loaded-ntt-post-mask-{session}.csv"
        with path.open(newline="") as stream:
            ticks = {(row["mode"], row["round"], row["key"], row["trial"]): int(row["tsc_ticks"])
                     for row in csv.DictReader(stream)}
        ratios = []
        for block in range(6):
            round_id = str(block)
            pairs = [t / ticks["braga", r, key, trial]
                     for (mode, r, key, trial), t in ticks.items()
                     if mode == "loaded-ntt" and r == round_id]
            assert len(pairs) == 256
            ratios.append(median(pairs))
        print(f"Final timing table, CPU-{cpu} {session}, paired NTT/Braga ratios: "
              + ", ".join(f"{value:.4f}" for value in ratios) + ".")


if __name__ == "__main__":
    main()
