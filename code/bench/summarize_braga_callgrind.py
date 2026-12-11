"""Summarize the first 100 sign calls and four expansion calls."""
from collections import Counter
from pathlib import Path
from statistics import median
import sys


def read(path):
    own = Counter()
    function = None
    callee_cost = False
    summary = None
    for line in path.read_text().splitlines():
        if line.startswith("summary:"):
            summary = int(line.split()[1])
        elif line.startswith("fn="):
            function = line[3:]
        elif line.startswith("calls="):
            callee_cost = True
        elif function and line and line[0] in "*+-0123456789":
            if not callee_cost:
                own[function] += int(line.split()[-1])
            callee_cost = False
    assert summary is not None
    return summary, own


def main():
    root = Path(sys.argv[1])
    signing = {}
    print("mode,median_sign_Ir_first_100,median_expand_Ir_four_keys")
    for mode in ("native", "braga", "projected", "loaded-ntt"):
        calls = [read(root / f"{mode}-sign.{i}") for i in range(1, 101)]
        expansion = [read(root / f"{mode}-expand.{i}")[0] for i in range(1, 5)]
        vectors = [(root / f"{mode}-{stage}.vectors").read_bytes()
                   for stage in ("sign", "expand")]
        assert len(vectors[0]) == 256 * 666 and vectors[0] == vectors[1]
        if mode == "braga":
            braga = vectors[0]
        if mode == "projected":
            matches = sum(braga[i:i+666] == vectors[0][i:i+666]
                          for i in range(0, len(braga), 666))
            print(f"Braga/projection byte-identical: {matches}/256", file=sys.stderr)
        print(f"{mode},{median(summary for summary, _ in calls):.1f},{median(expansion):.1f}")
        signing[mode] = Counter()
        for _, costs in calls:
            signing[mode].update(costs)
    extra = signing["loaded-ntt"] - signing["braga"]
    print("Largest positive self-count deltas for prototype vs Braga, per signing call:")
    for function, delta in extra.most_common(8):
        print(f"  {function}: +{delta / 100:.0f} mean Ir")


if __name__ == "__main__":
    main()
