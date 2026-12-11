"""Independent integer model and high-precision finite-law diagnostics."""
import argparse
import csv
import json
import random
import re
from decimal import Decimal as D, localcontext
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = 1 << 64
MASK = S - 1
MIN = D("1.2778336969128335860256340575729042")
MAX = D("1.8205")
MIN_RAW = 0x147201BF1F7A74A9C
D_RAW = 0x269F178307778416
LN_RAW = 0xB17217F7D1CF79AC
INV_RAW = 0x171547652B82FE178
POLY = [
    0x4741183A3, 0x36548CFC06, 0x24FDCBF140A, 0x171D939DE045,
    0xD00CF58F6F84, 0x680681CF796E3, 0x2D82D8305B0FEA,
    0x11111110E066FD0, 0x555555555070F00, 0x155555555581FF00,
    0x400000000002B400, 0x7FFFFFFFFFFF4800, 0x8000000000000000,
]


def multiply(x, y):
    return (x * y + S // 2) // S


def proposal():
    source = (ROOT / "upstream/fxp-falcon-py/fxp/samplerz_fxp.py").read_text()
    body = re.search(r"RCDT_FLOOR = \[(.*?)\]", source, re.S)[1]
    cutoffs = [1 << 72, *map(int, re.findall(r"\d+", body)), 0]
    return [D(x - y) / (1 << 73) for x, y in zip(cutoffs, cutoffs[1:])]


def cutoff(x, scale, reject=False):
    k = multiply(x, INV_RAW) // S
    if reject and k >= 64:
        return 0
    frac = (x - k * LN_RAW) % (2 * S)
    scaled_frac = frac if frac < S else 0
    h = POLY[0]
    for c in POLY[1:]:
        h = c - (h * scaled_frac // S)
    h = (scale % S if scale // S % 2 == 0 else 0) * h // S
    return ((2 * h - 1) & MASK) >> min(k, 63)


def quad(a, r, j, b, bits, binary):
    d = D_RAW
    if binary:
        a, d = multiply(a, INV_RAW), multiply(d, INV_RAW)
    t = S - r if b else r
    at = multiply(a, t)
    w = 64 - bits
    return ((max(a - d, 0) >> w) * j * j
            + (2 * at >> w) * j + (multiply(at, t) >> w))


def binary_cutoff(y, scale, bits, degree, taylor):
    k, f = divmod(y, 1 << bits)
    if k >= 64:
        return 0
    h = taylor[degree]
    for c in reversed(taylor[:degree]):
        h = c - (h * f >> bits)
    h = h * (scale >> 1) >> 63
    return (2 * h - (h != 0)) >> k


def segmented_cutoff(y, scale, table):
    whole, frac = divmod(y, 1 << 56)
    segment, local = divmod(frac, 1 << 51)
    coeff = table[segment * 7:segment * 7 + 7]
    h = coeff[-1]
    for value in reversed(coeff[:-1]):
        h = value - (h * local >> 56)
    h = h * (min(scale, S) >> 1) >> 63
    return (4 * h - (h != 0)) >> whole


def generated_tables():
    constants = (ROOT / "c/constants.h").read_text()
    return [
        [int(v, 16) for v in re.findall(r"0x[0-9a-f]+", section)]
        for section in constants.split("};")[:3]
    ]


def check_vectors(path):
    taylor, _, segmented = generated_tables()
    binary = {"binary32d8": (32, 8), "binary48d12": (48, 12), "binary56d16": (56, 16)}
    count = 0
    with path.open() as handle:
        for row in csv.DictReader(handle):
            name = row["variant"]
            r, u, j, b, observed = (int(row[k]) for k in ("r", "isigma", "j", "b", "cutoff"))
            a, scale = (multiply(u, u) + 1) // 2, multiply(u, MIN_RAW)
            if name in binary:
                bits, degree = binary[name]
                expected = binary_cutoff(quad(a, r, j, b, bits, True), min(scale, S),
                                         bits, degree, taylor)
            elif name == "segmented56":
                expected = segmented_cutoff(quad(a, r, j, b, 56, True), scale, segmented)
            else:
                t = (S - r if b else r) + j * S
                x = multiply(multiply(t, t), a) - D_RAW * j * j
                if name in ("expanded", "horner"):
                    x = quad(a, r, j, b, 56, False) << 8
                expected = cutoff(x, scale, name == "reject64")
            assert expected == observed, (row, expected)
            count += 1
    assert count == 100 * 38 * 8
    print(f"{count} C acceptance cutoffs match the independent integer model.")


def threshold_probability(k, bits, biases):
    h, r = divmod(k, 1 << bits)
    if h > 64:
        return D(0)
    survival = D(1)
    for i in range(bits):
        p = biases[bits - 1 - i]
        survival = p * survival if r & (1 << i) else p + (1 - p) * survival
    if h == 64:
        return survival / S
    return (1 + survival) / (1 << (h + 1))


def metrics(reference, candidate):
    p_total, q_total = sum(reference), sum(candidate)
    p = [w / p_total for w in reference]
    q = [w / q_total for w in candidate]
    tv = sum(abs(a - b) for a, b in zip(p, q)) / 2
    relative = max(abs(b / a - 1) for a, b in zip(p, q))
    renyi2 = (1 + sum((a - b) ** 2 / a for a, b in zip(p, q))).ln()
    return tv, relative, renyi2


def algebra():
    rnd = random.Random(1107)
    for _ in range(10000):
        r = Fraction(rnd.randrange(S), S)
        a = Fraction(rnd.randrange(D_RAW, S // 3), S)
        d = Fraction(D_RAW, S)
        for j in range(19):
            for b in (0, 1):
                z = b + (2 * b - 1) * j
                t = 1 - r if b else r
                assert a * (z - r) ** 2 - d * j * j == (
                    (a - d) * j * j + 2 * a * t * j + a * t * t)
                rr = r - Fraction(1, 2)
                tau = 2 * b - 1
                assert a * (tau * j - rr) ** 2 - d * j * (j - 1) == (
                    (a - d) * j * (j - 1) + a * (1 - 2 * tau * rr) * j + a * rr * rr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="33 x 257 grid")
    parser.add_argument("--algebra", action="store_true")
    parser.add_argument("--vectors", type=Path, help="compare C cutoffs with the integer oracle")
    args = parser.parse_args()
    if args.vectors:
        check_vectors(args.vectors)
        return
    if args.algebra:
        algebra()
    with localcontext() as context:
        context.prec = 65
        weights = proposal()
        d = 1 / (2 * MAX * MAX)
        taylor, biases, segmented = generated_tables()
        biases = [D(b) / S for b in biases]
        names = ("base", "reject64", "expanded", "binary32d8", "binary48d12",
                 "binary56d16", "segmented56", "threshold16", "threshold32", "threshold56")
        maxima = dict.fromkeys(names, (D(0), D(0), D(0)))
        interior = maxima.copy()
        negative_inputs = 0
        scales = set()
        widths = range(33) if args.full else (0, 8, 16, 24, 32)
        centers = range(257) if args.full else range(0, 257, 16)
        grid = sorted({int(D(i) * S / 257) for i in centers} | {1, S // 2, S - 1})
        logs = {}
        for i in widths:
            sigma = MIN + (MAX - MIN) * i / 32
            u = int(S / sigma)
            a, scale = (multiply(u, u) + 1) // 2, multiply(u, MIN_RAW)
            c = MIN / sigma
            scales.add(scale)
            for bits in (16, 32, 56):
                logs[bits] = max(0, int(-(D(scale) / S).ln() / D(2).ln() * (1 << bits)))
            for r in grid:
                ref, columns = [], [[] for _ in names]
                for j, q in enumerate(weights):
                    for b in (0, 1):
                        t = S - r if b else r
                        x = multiply(multiply(t + j * S, t + j * S), a) - D_RAW * j * j
                        negative_inputs += x < 0
                        ideal = (D(j) + D(t) / S) ** 2 / (2 * sigma * sigma) - d * j * j
                        ref.append(q * c * (-ideal).exp())
                        ps = [D(cutoff(max(0, x), scale, reject)) / S for reject in (False, True)]
                        ps.append(D(cutoff(quad(a, r, j, b, 56, False) << 8, scale)) / S)
                        for bits, degree in ((32, 8), (48, 12), (56, 16)):
                            y = quad(a, r, j, b, bits, True)
                            ps.append(D(binary_cutoff(y, min(scale, S), bits, degree, taylor)) / S)
                        y = quad(a, r, j, b, 56, True)
                        ps.append(D(segmented_cutoff(y, scale, segmented)) / S)
                        for bits in (16, 32, 56):
                            y = quad(a, r, j, b, bits, True)
                            ps.append(threshold_probability(y + logs[bits], bits, biases))
                        for col, acceptance in zip(columns, ps):
                            col.append(q * acceptance)
                for name, col in zip(names, columns):
                    observed = metrics(ref, col)
                    maxima[name] = tuple(map(max, maxima[name], observed))
                    if i not in (0, 32):
                        interior[name] = tuple(map(max, interior[name], observed))
        edge_u = (S * S + MIN_RAW // 2) // MIN_RAW
        result = {
            "grid_parameter_pairs": len(widths) * len(grid),
            "algebra_random_parameter_pairs": 10000 if args.algebra else 0,
            "target": "finite RCDT proposal with ideal acceptance, not infinite Gaussian",
            "max_diagnostic_error_TV_relative_Renyi2": {
                name: [f"{x:.9E}" for x in vals] for name, vals in maxima.items()
            },
            "interior_max_diagnostic_error_TV_relative_Renyi2": {
                name: [f"{x:.9E}" for x in vals] for name, vals in interior.items()
            },
            "negative_baseline_exponents_clamped_in_diagnostic": negative_inputs,
            "grid_ccs_ge_one": sum(c >= S for c in scales),
            "endpoint_counterexample": {
                "isigma_q64": edge_u, "ccs_q64": multiply(edge_u, MIN_RAW),
                "r_q64": 0, "j": 1, "b": 0,
                "baseline_cutoff": cutoff(max(0, (multiply(edge_u, edge_u) + 1) // 2 - D_RAW),
                                          multiply(edge_u, MIN_RAW)),
            },
        }
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
