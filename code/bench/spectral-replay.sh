#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f build/retries/falcon.c ]]; then
    RETRIES_BUILD_ONLY=1 bash bench/retries.sh
fi
python3 bench/build_width_stages.py
python3 bench/build_capped.py
upstream=upstream/fixed-point-c
variant=${SPECTRAL_VARIANT:-spectral}
if [[ $variant == generic ]]; then
    sign=build/width-stages/sign_spectral_generic.c
else
    sign=build/width-stages/sign_spectral.c
fi
objects=()
for file in codec common rng shake; do
    objects+=("$upstream/build/$file.o")
done
/usr/bin/clang -O3 -D_GNU_SOURCE -DFXP_TARGET_NTT -I "$upstream" -I c c/retry_bench.c \
    build/width-stages/{falcon,sign_ref_ntru_root,fft_projected,fpr_defined}.c "$sign" \
    build/capped/vrfy_target.c "${objects[@]}" \
    "$upstream/ntrugen/src/libntrugen.a" "$upstream/keygen_ref/build/libkeygen.a" \
    -o "build/width-stages/$variant-ntt"
if [[ ${TREE_BUILD_ONLY:-0} == 1 ]]; then
    exit 0
fi
if [[ ${TREE_ONLY:-0} != 1 ]]; then
    taskset -c "${CPU:-2}" "build/width-stages/$variant-ntt" centers |
    .venv/bin/python -u oracle/fft_centers.py |
    tee "bench/center-replay-$variant-ntt.log"
fi
taskset -c "${CPU:-2}" "build/width-stages/$variant-ntt" tree "${TREE_KEYS:-4}" |
    .venv/bin/python -u oracle/tree_certificate.py "${TREE_KEYS:-4}" |
    tee "${TREE_REPORT:-bench/$variant-tree-coefficients.log}"
