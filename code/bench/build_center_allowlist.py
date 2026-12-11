"""Build the immutable research-key allowlist from the trusted tree trace."""
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "proof"))
from lattice_bridge import SPAN_BUDGET
from weighted_center_envelope import ENERGY_BUDGET, FUSED_ROTATION_ULPS, center_energy, fused_range
from fractions import Fraction as F


BASIS_BUDGET = F("3.98e-14")
WIDTH_BUDGET = F("1.05e-15")


def read_profiles(path):
    levels, digests, tail_domains, arithmetic, spans, rejected = {}, {}, {}, {}, {}, set()
    for line in Path(path).read_text().splitlines():
        if line.startswith("level,"):
            _, key, depth, magnitude, discrepancy = line.split(",")
            profile = levels.setdefault(int(key), {})
            assert int(depth) not in profile
            profile[int(depth)] = F(magnitude), F(discrepancy)
        elif line.startswith("arithmetic,"):
            _, key, basis, width = line.split(",")
            assert int(key) not in arithmetic
            arithmetic[int(key)] = F(basis), F(width)
        elif line.startswith("normalizer-span,"):
            _, key, span = line.split(",")
            assert int(key) not in spans
            spans[int(key)] = F(span)
        elif line.startswith("tail-domain,"):
            _, key, passed = line.split(",")
            assert int(key) not in tail_domains and passed in ("0", "1")
            tail_domains[int(key)] = passed == "1"
        elif line.startswith("digest,"):
            _, key, digest = line.split(",")
            assert int(key) not in digests and re.fullmatch(r"[a-f0-9]{64}", digest)
            digests[int(key)] = bytes.fromhex(digest)
        elif line.startswith("rejected,"):
            _, key, gate = line.split(",")
            assert gate == "expanded-preflight" and int(key) not in rejected
            rejected.add(int(key))
    assert levels.keys() == digests.keys() == tail_domains.keys() == arithmetic.keys() == spans.keys()
    assert rejected.isdisjoint(digests)
    rows = {}
    for key, profile in sorted(levels.items()):
        assert sorted(profile) == list(range(9))
        ordered = [profile[i] for i in range(9)]
        energy = center_energy(ordered, rotation_ulps=FUSED_ROTATION_ULPS)
        basis, width = arithmetic[key]
        margins = {
            "center": energy / ENERGY_BUDGET,
            "basis": basis / BASIS_BUDGET,
            "width": width / WIDTH_BUDGET,
            "normalizer": spans[key] / SPAN_BUDGET,
            "range": fused_range(ordered) / (1 << 62),
        }
        failures = tuple(gate for gate, ratio in margins.items() if not 0 <= ratio <= 1)
        if not tail_domains[key]:
            failures += ("tail-domain",)
        rows[key] = (digests[key], energy, margins, failures)
    return rows, rejected


def main():
    rows, _ = read_profiles(sys.argv[1])
    admitted = []
    for key, (digest, energy, _, failures) in rows.items():
        if not failures:
            admitted.append(digest)
        print(f"key {key}: {'rejected' if failures else 'admitted'}, "
              f"energy envelope {float(energy):.9e}", file=sys.stderr)
    assert admitted and len(admitted) == len(set(admitted))
    print("static const uint8_t center_allowlist[][32] = {")
    for digest in admitted:
        print("    {" + ", ".join(f"0x{x:02x}" for x in digest) + "},")
    print("};")


if __name__ == "__main__":
    main()
