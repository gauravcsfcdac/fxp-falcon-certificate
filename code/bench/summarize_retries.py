"""Check guarded signer retry counts and summarize norm and padding retries."""
import csv
from collections import Counter, defaultdict
from pathlib import Path
import sys


def main(path):
    groups = defaultdict(list)
    with path.open() as handle:
        for row in csv.DictReader(handle):
            rounds, traversals, calls = (int(row[k]) for k in
                                        ("outer_rounds", "fft_traversals", "leaf_calls"))
            assert 1 <= rounds <= traversals and calls == 1024 * traversals
            groups[row["mode"], row["format"]].append((rounds, traversals))
    assert len(groups) == 4
    for (mode, form), rows in sorted(groups.items()):
        assert len(rows) == 1024
        maxima = Counter(traversals for _, traversals in rows)
        print(f"{mode} {form}: {len(rows)} verified requests; "
              f"{sum(r - 1 for r, _ in rows)} padding retries; "
              f"{sum(t - r for r, t in rows)} norm retries; "
              f"traversal histogram {dict(sorted(maxima.items()))}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("retries.csv"))
