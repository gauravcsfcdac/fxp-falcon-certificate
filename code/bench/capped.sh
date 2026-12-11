#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f build/width-stages/fft_projected.c ]]; then
    bench/width-stages.sh
fi
python3 bench/build_width_stages.py
python3 bench/build_capped.py
upstream=upstream/fixed-point-c
objects=()
for file in codec common rng shake vrfy; do
    objects+=("$upstream/build/$file.o")
done
for variant in q56-cap1 q56-cap2 baseline-cap1 forced-norm forced-padding; do
    case $variant in
        q56-cap2) options=(-DFXP_TRAVERSAL_CAP=2u);;
        baseline-cap1) options=(-DFXP_BASELINE_SAMPLER);;
        forced-norm) options=(-DFXP_TRAVERSAL_CAP=2u -DFXP_FORCE_NORM_RETRY);;
        forced-padding) options=(-DFXP_TRAVERSAL_CAP=2u -DFXP_FORCE_PADDING_RETRY);;
        *) options=();;
    esac
    /usr/bin/clang -O3 -D_GNU_SOURCE -I "$upstream" -I c "${options[@]}" \
        c/capped_bench.c build/capped/{falcon,sign,sign_ref_ntru_root}.c \
        build/width-stages/fft_projected.c build/width-stages/fpr_defined.c "${objects[@]}" \
        "$upstream/ntrugen/src/libntrugen.a" "$upstream/keygen_ref/build/libkeygen.a" \
        -o "build/capped/$variant"
    printf '%s Running %s\n' "$(date -u +%FT%TZ)" "$variant" | tee -a bench/research-progress.log
    taskset -c "${CPU:-2}" stdbuf -oL "build/capped/$variant" > "bench/capped-$variant.csv"
done
python3 bench/summarize_capped.py | tee bench/capped.log
