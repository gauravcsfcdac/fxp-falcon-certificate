#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
upstream=upstream/fixed-point-c
compiler=${CC:-gcc}
optimization=${OPT:--O3}
backend=${BACKEND:-native}
source_file=${SOURCE_FILE:-c/experiment.c}
output=${OUTPUT:-build/experiment-$backend}
checks=()
if [[ ${UBSAN:-0} == 1 ]]; then
    checks+=(-DFALCON_UNALIGNED=0 -fsanitize=undefined -fno-sanitize-recover=undefined)
fi
objects=()
for source in codec common falcon fft fpr rng shake sign_ref vrfy; do
    objects+=("$upstream/build/$source.o")
done
defines=()
if [[ $backend == limb ]]; then
    defines+=(-DLIMBS)
fi
mkdir -p build
"$compiler" "$optimization" -Wall -Wextra -D_GNU_SOURCE "${defines[@]}" \
    "${checks[@]}" -I "$upstream" "$source_file" "${objects[@]}" \
    "$upstream/ntrugen/src/libntrugen.a" "$upstream/keygen_ref/build/libkeygen.a" \
    -lm -o "$output"
