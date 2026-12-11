#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 bench/build_admission.py
upstream=upstream/fixed-point-c
output=build/admission
flags=(-O3 -D_GNU_SOURCE -I "$upstream" -I c)
objects=()
for file in codec common fft fpr rng shake vrfy; do
    objects+=("$upstream/build/$file.o")
done
libraries=("$upstream/ntrugen/src/libntrugen.a" "$upstream/keygen_ref/build/libkeygen.a")
for configuration in baseline guarded reject; do
    case $configuration in
        baseline) sources=("$upstream/"{falcon,sign,sign_ref}.c); extra=();;
        guarded) sources=("$output/"{falcon,sign,sign_ref}.c); extra=();;
        reject) sources=("$output/"{falcon,sign,sign_ref}.c); extra=(-DFXP_TEST_REJECT_ALL);;
    esac
    /usr/bin/clang "${flags[@]}" "${extra[@]}" c/admission_bench.c "${sources[@]}" \
        "${objects[@]}" "${libraries[@]}" -o "$output/$configuration"
    taskset -c "${CPU:-2}" "$output/$configuration" > "bench/admission-$configuration.csv"
done
python3 bench/summarize_admission.py | tee bench/admission.log
