"""Compare first-traversal decisions and output bytes on the matched audit."""
from collections import Counter
from contextlib import ExitStack
from hashlib import shake_256
from pathlib import Path
import sys


def main():
    directory, prototype = Path(sys.argv[1]), Path(sys.argv[2])
    counts = Counter()
    differences = []
    with ExitStack() as stack:
        upstream, projected = [
            stack.enter_context((directory / f"{mode}.bin").open("rb"))
            for mode in ("upstream", "projected")
        ]
        candidate = stack.enter_context(prototype.open("rb"))
        for index in range(1_000_000):
            a, b, c = upstream.read(667), projected.read(667), candidate.read(666)
            assert len(a) == len(b) == 667 and len(c) == 666
            assert a[0] in (0, 1) and b[0] in (0, 1)
            key, trial = index // 10000, index % 10000 + 1
            first_salt = shake_256(bytes((ord("R"), key)) + trial.to_bytes(4, "little")).digest(40)
            assert a[2:42] == b[2:42] == first_salt
            counts["upstream vs projected: first-traversal disagreement"] += a[0] != b[0]
            if a[0] == b[0] == 1:
                counts["upstream and projected first accepts"] += 1
                counts["expansion-only byte mismatch"] += a[1:] != b[1:]
                if a[1:] != b[1:]:
                    differences.append((key, trial))
                if c[1:41] != first_salt:
                    counts["prototype did not return initial salt"] += 1
                    continue
                counts["three-way first accepts"] += 1
                counts["upstream vs prototype byte mismatch"] += a[1:] != c
                counts["projected vs prototype byte mismatch"] += b[1:] != c
                if a[1:] != c:
                    counts["prototype mismatch reproduced by expansion only"] += b[1:] == c
            else:
                counts["non-joint Braga first accepts with prototype initial salt"] += c[1:41] == first_salt
        assert not any(stream.read(1) for stream in (upstream, projected, candidate))
    (directory / "expansion-mismatch-inputs.csv").write_text(
        "".join(f"{key},{trial}\n" for key, trial in differences)
    )
    for label, count in counts.items():
        print(f"{label}: {count}")


if __name__ == "__main__":
    main()
