#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
upstream=upstream/fixed-point-c
mkdir -p build/reachability
for source in sign sign_ref; do
    python3 - "$upstream/$source.c" "build/reachability/$source.c" <<'PY'
from pathlib import Path
import sys

source, destination = map(Path, sys.argv[1:])
code = source.read_text()
statement = "ccs = fpr_mul(isigma, spc->sigma_min);"
assert code.count(statement) == 1
declaration = "extern void observe_leaf(__uint128_t, __uint128_t);"
destination.write_text(declaration + "\n" + code.replace(
    statement, statement + "\n\tobserve_leaf(isigma.v, ccs.v);"))
PY
    /usr/bin/clang -O3 -I "$upstream" -c "build/reachability/$source.c" \
        -o "build/reachability/$source.o"
done
objects=()
for source in codec common falcon fft fpr rng shake vrfy; do
    objects+=("$upstream/build/$source.o")
done
/usr/bin/clang -O3 -D_GNU_SOURCE -I "$upstream" c/reachability.c \
    "${objects[@]}" build/reachability/{sign,sign_ref}.o \
    "$upstream/ntrugen/src/libntrugen.a" "$upstream/keygen_ref/build/libkeygen.a" \
    -o build/reachability/observe
taskset -c "${CPU:-2}" build/reachability/observe > bench/reachability.csv
