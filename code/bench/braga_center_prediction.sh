#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=build/asiaccs-million-expansion
fixed=upstream/fixed-point-c
python3 bench/build_braga_center_prediction.py "$out" "$@"
for variant in upstream projected; do
    fft="$fixed/fft.c"
    arithmetic="$fixed/fpr.c"
    if [[ $variant == projected ]]; then
        fft=build/width-stages/fft_projected.c
        arithmetic=build/width-stages/fpr_defined.c
    fi
    /usr/bin/clang -O3 -g0 -D_GNU_SOURCE -DFALCON_UNALIGNED=0 \
        -DFXP_REFERENCE_KEYS=100 -DFXP_REFERENCE_REQUESTS=10000 \
        -DFXP_REFERENCE_ATTEMPT_PROBE -I "$fixed" -I c \
        "$out/trace-bench.c" c/loaded_bench_hooks.c "$out/trace-sign.c" \
        "$fft" "$arithmetic" "$fixed"/{codec,common,falcon,rng,shake,sign_ref,vrfy}.c \
        "$fixed/ntrugen/src/libntrugen.a" "$fixed/keygen_ref/build/libkeygen.a" \
        -o "$out/trace-$variant"
    "$out/trace-$variant" vectors < "$out/keys.bin" > "$out/trace-$variant.bin" \
        2> "$out/trace-$variant.csv"
done
python3 bench/summarize_braga_center_prediction.py "$out" "$@"
