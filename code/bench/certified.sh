#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

SPECTRAL_VARIANT=generic TREE_ONLY=1 TREE_KEYS=4 \
    TREE_REPORT=bench/authenticated-tree-profiles.log bash bench/spectral-replay.sh
.venv/bin/python bench/build_center_allowlist.py bench/authenticated-tree-profiles.log \
    > build/capped/center_allowlist.inc
upstream=upstream/fixed-point-c
objects=()
for file in codec common rng shake; do
    objects+=("$upstream/build/$file.o")
done
variants=(certified certified-forced certified-refreshed certified-refreshed-test)
if [[ ${PADDED_PILOT:-0} == 1 ]]; then
    variants+=(certified-refreshed-padded-test certified-refreshed-fused-padded-test)
fi
if [[ ${CERTIFIED_UBSAN:-0} == 1 ]]; then
    variants+=(certified-refreshed-ubsan)
fi
if [[ -n ${CERTIFIED_VARIANTS:-} ]]; then
    read -r -a variants <<< "$CERTIFIED_VARIANTS"
fi
for variant in "${variants[@]}"; do
    opts=()
    signer=build/capped/sign_spectral_generic.c
    if [[ $variant == certified-forced ]]; then
        opts+=(-DFXP_FORCE_COMPRESSED_RETRY)
    elif [[ $variant == certified-refreshed* ]]; then
        opts+=(-DFXP_REFRESH_NONCE)
        if [[ $variant != certified-refreshed ]]; then
            opts+=(-DFXP_REFRESH_TEST)
        fi
    fi
    if [[ $variant == certified-refreshed*-padded-test ]]; then
        opts+=(-DFXP_PADDED_PILOT)
    fi
    if [[ $variant == certified-refreshed-fused*-padded-test ]]; then
        signer=build/capped/sign_spectral.c
    fi
    if [[ $variant == certified-refreshed-fused-fixed-padded-test ]]; then
        opts+=(-DFXP_Q56_FIXED_PROPOSAL)
    fi
    if [[ $variant == certified-refreshed-ubsan ]]; then
        opts+=(-O2 -g -fsanitize=undefined -fno-sanitize-recover=all)
    fi
    /usr/bin/clang -O3 -D_GNU_SOURCE -DFALCON_UNALIGNED=0 -DFXP_TRAVERSAL_CAP=16u \
        -DFXP_CERTIFIED_TREE "${opts[@]}" -I "$upstream" -I c -I build/capped \
        c/certified_bench.c build/capped/{falcon,sign_ref_ntru_root,vrfy_target}.c "$signer" \
        build/width-stages/{fft_projected,fpr_defined}.c "${objects[@]}" \
        "$upstream/ntrugen/src/libntrugen.a" "$upstream/keygen_ref/build/libkeygen.a" \
        -o "build/capped/$variant"
    "build/capped/$variant" 2>&1 | tee "bench/$variant-admission.log"
done
