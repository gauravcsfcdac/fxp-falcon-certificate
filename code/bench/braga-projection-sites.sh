#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

out=build/braga-projection-sites
fixed=upstream/fixed-point-c
mkdir -p "$out"
RETRIES_BUILD_ONLY=1 bash bench/retries.sh
python3 bench/build_width_stages.py
if [[ ! -f build/reference-padded/public-fixture-keys.bin ]]; then
    bash bench/reference-padded.sh
fi

python3 - "$out" <<'PY'
from pathlib import Path
import sys

out = Path(sys.argv[1])
original = Path("upstream/fixed-point-c/fft.c").read_text()
projected = Path("build/width-stages/fft_projected.c").read_text()
start = "Zf(poly_LDLmv_root_fft)("
end = "Zf(poly_split_fft)("

def split(source):
    first = source.index(start)
    last = source.index(end, first)
    return source[:first], source[first:last], source[last:]

before, root, after = split(original)
direct_before, direct_root, direct_after = split(projected)
assert after == direct_after and root != direct_root and before != direct_before
(out / "root-only.c").write_text(before + direct_root + after)
(out / "subtree-only.c").write_text(direct_before + root + after)
PY
for mode in root-only subtree-only; do
    /usr/bin/clang -O3 -D_GNU_SOURCE -DFALCON_UNALIGNED=0 -I "$fixed" \
        c/braga_tree_probe.c "$fixed"/{codec,common,falcon,rng,shake,sign,sign_ref,vrfy}.c \
        build/width-stages/fpr_defined.c "$out/$mode.c" \
        "$fixed/ntrugen/src/libntrugen.a" "$fixed/keygen_ref/build/libkeygen.a" -o "$out/$mode"
    "$out/$mode" < build/reference-padded/public-fixture-keys.bin |
        FXP_INTERVAL_BACKEND=arb .venv/bin/python oracle/tree_certificate.py 8 --width-energy \
            > "bench/braga-projection-$mode.log"
done
python3 - <<'PY' | tee bench/braga-projection-sites.log
from fractions import Fraction
from pathlib import Path

def rows(path, prefix):
    return [line for line in Path(path).read_text().splitlines() if line.startswith(prefix)]

def summarize(label, path):
    widths = [Fraction(row.split(",")[3]) for row in rows(path, "arithmetic,")]
    root = [Fraction(row.split(",")[4]) for row in rows(path, "level,") if row.split(",")[2] == "0"]
    assert len(widths) == len(root) == 8
    print(f"{label}: {sum(w <= Fraction('1.05e-15') for w in widths)}/8 width passes; "
          f"maximum width error {float(max(widths)):.8e}, root LDL error {float(max(root)):.8e}.")
    return [(row.split(",")[1], row.split(",")[3]) for row in rows(path, "arithmetic,")]

defined = summarize("Defined control", "bench/braga-tree-defined.log")
root_only = summarize("Root only", "bench/braga-projection-root-only.log")
subtree_only = summarize("Subtree only", "bench/braga-projection-subtree-only.log")
projected = summarize("Root and subtree", "bench/braga-tree-projected.log")
assert root_only == defined and subtree_only == projected
PY
