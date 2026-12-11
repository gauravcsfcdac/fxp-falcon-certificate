#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f build/retries/falcon.c ]]; then
    bench/retries.sh
fi
python3 bench/build_width_stages.py
upstream=upstream/fixed-point-c
objects=()
for file in codec common fpr rng shake vrfy; do
    objects+=("$upstream/build/$file.o")
done
for variant in pinned real-ldl real-ldl-ntru-root projected-ldl-ntru-root exact-target spectral; do
    fft="$upstream/build/fft.o"
    sign=build/width-stages/sign.c
    ref=build/width-stages/sign_ref.c
    if [[ $variant != pinned ]]; then
        fft=build/width-stages/fft.c
    fi
    if [[ $variant == *ntru-root ]]; then
        ref=build/width-stages/sign_ref_ntru_root.c
    fi
    if [[ $variant == projected-* ]]; then
        fft=build/width-stages/fft_projected.c
    fi
    if [[ $variant == exact-target || $variant == spectral ]]; then
        sign=build/width-stages/sign_exact_target.c
        if [[ $variant == spectral ]]; then
            sign=build/width-stages/sign_spectral.c
        fi
        ref=build/width-stages/sign_ref_ntru_root.c
        fft=build/width-stages/fft_projected.c
    fi
    /usr/bin/clang -O3 -D_GNU_SOURCE -I "$upstream" -I c c/retry_bench.c \
        build/width-stages/falcon.c "$sign" "$ref" "$fft" \
        "${objects[@]}" "$upstream/ntrugen/src/libntrugen.a" \
        "$upstream/keygen_ref/build/libkeygen.a" -o "build/width-stages/$variant"
    taskset -c "${CPU:-2}" "build/width-stages/$variant" widths | \
        .venv/bin/python oracle/fft_widths.py | tee "bench/width-stages-$variant.log"
done
