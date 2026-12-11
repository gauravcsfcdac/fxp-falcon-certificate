#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
fixed=upstream/fixed-point-c
out=build/reference-padded
count=${1:-8}
cohort=0
if [[ $# -gt 0 ]]; then
    cohort=1
    out=build/braga-tree-cohort
    mkdir -p "$out"
    export FXP_INTERVAL_BACKEND=arb
fi
if [[ $cohort == 0 && ! -f $out/public-fixture-keys.bin ]]; then
    bash bench/reference-padded.sh
fi
RETRIES_BUILD_ONLY=1 bash bench/retries.sh
python3 bench/build_width_stages.py
for mode in upstream defined projected; do
    arithmetic="$fixed/fpr.c"
    fft="$fixed/fft.c"
    if [[ $mode != upstream ]]; then
        arithmetic=build/width-stages/fpr_defined.c
    fi
    if [[ $mode == projected ]]; then
        fft=build/width-stages/fft_projected.c
    fi
    /usr/bin/clang -O3 -D_GNU_SOURCE -DFALCON_UNALIGNED=0 -I "$fixed" \
        c/braga_tree_probe.c "$fixed"/{codec,common,falcon,rng,shake,sign,sign_ref,vrfy}.c \
        "$arithmetic" "$fft" "$fixed/ntrugen/src/libntrugen.a" \
        "$fixed/keygen_ref/build/libkeygen.a" -o "$out/braga-tree-probe-$mode"
done
if [[ $cohort == 1 ]]; then
    keys="$out/cohort-$count.bin"
    "$out/braga-tree-probe-upstream" "$count" generate > "$keys"
    pids=()
    for mode in upstream defined projected; do
        ("$out/braga-tree-probe-$mode" "$count" < "$keys" |
            .venv/bin/python oracle/tree_certificate.py "$count" --width-energy \
            > "$out/$mode-$count.log") &
        pids+=("$!")
    done
    ("$out/braga-tree-probe-upstream" "$count" < "$keys" |
        .venv/bin/python bench/compare_braga_filters.py "$count" > "$out/filters-$count.csv") &
    pids+=("$!")
    for pid in "${pids[@]}"; do
        wait "$pid"
    done
    exit 0
fi
for mode in upstream defined projected; do
    "$out/braga-tree-probe-$mode" < "$out/public-fixture-keys.bin" |
        .venv/bin/python oracle/tree_certificate.py 8 --width-energy > "bench/braga-tree-$mode.log"
done
.venv/bin/python - <<'PYRESULT' | tee bench/braga-tree-probe.log
from fractions import Fraction
from pathlib import Path

for mode in ("upstream", "defined", "projected"):
    rows = Path(f"bench/braga-tree-{mode}.log").read_text().splitlines()
    upper = [Fraction(line.split(",")[3]) for line in rows if line.startswith("arithmetic,")]
    lower = [Fraction(line.split(",")[2]) for line in rows if line.startswith("direct-width-lower,")]
    root = [Fraction(line.split(",")[4]) for line in rows if line.startswith("level,")
            and line.split(",")[2] == "0"]
    assert len(upper) == len(lower) == len(root) == 8
    cap = Fraction("1.05e-15")
    print(f"{mode}: {sum(x <= cap for x in upper)}/8 widths certified; "
          f"{sum(x > cap for x in lower)}/8 have a direct width error proved over budget.")
    print(f"  Direct width-error lower endpoints {float(min(lower)):.4e}–{float(max(lower)):.4e}; "
          f"max modeled width upper endpoint {float(max(upper)):.4e}; "
          f"max root coefficient error upper endpoint {float(max(root)):.4e}.")
print("Stored-tree comparison only. The pinned fused signing walker has a separate proof obligation.")
PYRESULT
