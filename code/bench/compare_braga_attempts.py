"""Compare first-attempt acceptance and padded outputs on shared fixtures."""
from contextlib import nullcontext
from math import expm1, log
from pathlib import Path
import sys


def compare(braga_path, loaded_path, expected, baseline_path=None):
    size = 667
    first_only_braga = first_only_loaded = neither = differing = count = 0
    baseline = Path(baseline_path).open("rb") if baseline_path else nullcontext()
    with Path(braga_path).open("rb") as braga, Path(loaded_path).open("rb") as loaded, baseline as original:
        while True:
            a, b = braga.read(size * 4096), loaded.read(size * 4096)
            if not a and not b:
                break
            assert len(a) == len(b) and len(a) % size == 0
            if original is not None:
                actual = b"".join(b[i + 1:i + size] for i in range(0, len(b), size))
                assert actual == original.read(len(actual)), f"Probe changed bytes around record {count}"
            for offset in range(0, len(a), size):
                ref, impl = a[offset], b[offset]
                assert ref in (0, 1) and impl in (0, 1)
                count += 1
                if ref and impl:
                    start, end = offset + 1, offset + size
                    differing += a[start:end] != b[start:end]
                elif ref:
                    first_only_braga += 1
                elif impl:
                    first_only_loaded += 1
                else:
                    neither += 1
        assert original is None or not original.read(1)
    assert count == expected
    if baseline_path:
        print("The loaded attempt probe reproduces all uninstrumented Clang signature bytes.")
    print(f"{count:,} shared inputs; every returned padded signature verified.")
    print(f"Both rejected the first traversal: {neither:,}.")
    print(f"Only Braga accepted: {first_only_braga:,}; only prototype accepted: {first_only_loaded:,}.")
    print(f"Both accepted with different signature bytes: {differing:,}.")
    disagreements = first_only_braga + first_only_loaded + differing
    print(f"First-traversal acceptance or accepted-byte disagreements: {disagreements:,}.")
    if not disagreements:
        print(f"Zero-event one-sided 95% binomial upper limit under an IID trial model: "
              f"{-expm1(log(0.05) / count):.6g}.")
        print("Fixed public-seeded fixtures do not establish a population or worst-case bound.")


if __name__ == "__main__":
    compare(sys.argv[1], sys.argv[2], int(sys.argv[3]), *sys.argv[4:])
