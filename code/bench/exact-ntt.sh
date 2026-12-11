#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f build/width-stages/sign_exact_target.c ]]; then
    bench/width-stages.sh
fi
python3 bench/build_width_stages.py
python3 bench/build_capped.py
upstream=upstream/fixed-point-c
objects=()
for file in codec common rng shake; do
    objects+=("$upstream/build/$file.o")
done
/usr/bin/clang -O3 -I "$upstream" c/target_ntt_test.c build/capped/vrfy_target.c \
    "${objects[@]}" -o build/capped/target-ntt-test
build/capped/target-ntt-test | tee bench/target-ntt-test.log
read -r -a variants <<< "${EXACT_VARIANTS:-exact-schoolbook-cap2 exact-ntt-cap2 spectral-ntt-cap2 spectral-cheb-ntt-cap2 generic-ntt-cap2 generic-ntt-cap16}"
for variant in "${variants[@]}"; do
    opts=(-DFXP_TRAVERSAL_CAP=2u)
    if [[ $variant == *-cap16 ]]; then
        opts=(-DFXP_TRAVERSAL_CAP=16u)
    fi
    if [[ $variant == *-ntt-cap* ]]; then
        opts+=(-DFXP_TARGET_NTT)
    fi
    sign=build/capped/sign_exact_target.c
    if [[ $variant == spectral-* ]]; then
        sign=build/capped/sign_spectral.c
    fi
    if [[ $variant == generic-* ]]; then
        sign=build/capped/sign_spectral_generic.c
    fi
    if [[ $variant == *-cheb-* ]]; then
        opts+=(-DFXP_Q56_CHEB)
    fi
    /usr/bin/clang -O3 -D_GNU_SOURCE -I "$upstream" -I c "${opts[@]}" \
        c/capped_bench.c build/capped/{falcon,sign_ref_ntru_root,vrfy_target}.c "$sign" \
        build/width-stages/fft_projected.c build/width-stages/fpr_defined.c "${objects[@]}" \
        "$upstream/ntrugen/src/libntrugen.a" "$upstream/keygen_ref/build/libkeygen.a" \
        -o "build/capped/$variant"
    printf '%s Running %s\n' "$(date -u +%FT%TZ)" "$variant" | tee -a bench/research-progress.log
    taskset -c "${CPU:-2}" stdbuf -oL "build/capped/$variant" > "bench/capped-$variant.csv"
done
python3 bench/summarize_capped.py "${variants[@]}" | tee "${EXACT_REPORT:-bench/exact-ntt-signing.log}"
