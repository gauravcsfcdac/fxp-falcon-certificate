#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
upstream=upstream/fixed-point-c
objects=()
for file in codec common falcon fft fpr rng shake sign sign_ref vrfy; do
    objects+=("$upstream/build/$file.o")
done
mkdir -p build
gcc -O3 -Wall -Wextra -D_GNU_SOURCE -I "$upstream" c/sign_bench.c \
    "${objects[@]}" "$upstream/ntrugen/src/libntrugen.a" \
    "$upstream/keygen_ref/build/libkeygen.a" -lm -o build/sign-bench
taskset -c "${CPU:-2}" build/sign-bench > bench/sign-baseline.csv 2> bench/sign-baseline.log
