#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
upstream=upstream/fixed-point-c
.venv/bin/python bench/build_center_allowlist.py bench/authenticated-tree-profiles.log \
    > build/capped/center_allowlist.inc
python3 bench/build_capped.py
for mode in guarded fixed refreshed; do
    opts=()
    if [[ $mode != guarded ]]; then
        opts+=(-DFXP_CERTIFIED_TREE)
    fi
    if [[ $mode == refreshed ]]; then
        opts+=(-DFXP_REFRESH_NONCE)
    fi
    /usr/bin/clang -O3 -D_GNU_SOURCE -DFALCON_UNALIGNED=0 -DFXP_TRAVERSAL_CAP=16u \
        -DFXP_MATCHED_BENCH "${opts[@]}" -I "$upstream" -I c -I build/capped \
        c/matched_sign_bench.c build/capped/{falcon,sign_ref_ntru_root,vrfy_target,sign_spectral_generic}.c \
        build/width-stages/{fft_projected,fpr_defined}.c "$upstream"/build/{codec,common,rng,shake}.o \
        "$upstream/ntrugen/src/libntrugen.a" "$upstream/keygen_ref/build/libkeygen.a" \
        -o "build/capped/matched-$mode"
done
{
    printf 'mode,round,key,trial,tsc_ticks,traversals,bytes\n'
    for round in 0 1 2 3 4 5; do
        orders=(guarded fixed refreshed)
        for index in 0 1 2; do
            mode=${orders[$(((index + round) % 3))]}
            taskset -c "${CPU:-4}" "build/capped/matched-$mode" | sed "s/^/$mode,$round,/"
        done
    done
} > bench/matched-signing.csv
.venv/bin/python bench/summarize_matched_signing.py bench/matched-signing.csv | tee bench/matched-signing.log
