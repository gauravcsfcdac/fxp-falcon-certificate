#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f build/retries/falcon.c ]]; then
    bench/retries.sh
fi
python3 bench/build_width_stages.py
python3 bench/build_capped.py
upstream=upstream/fixed-point-c
objects=()
for file in codec common rng shake; do
    objects+=("$upstream/build/$file.o")
done
/usr/bin/clang -O3 -D_GNU_SOURCE -DFXP_TARGET_NTT -I "$upstream" -I c c/retry_bench.c \
    build/width-stages/{falcon,sign_exact_target,sign_ref_ntru_root,fft_projected,fpr_defined}.c \
    build/capped/vrfy_target.c "${objects[@]}" \
    "$upstream/ntrugen/src/libntrugen.a" "$upstream/keygen_ref/build/libkeygen.a" \
    -o build/width-stages/exact-ntt
taskset -c "${CPU:-2}" build/width-stages/exact-ntt centers |
    .venv/bin/python -u oracle/fft_centers.py |
    tee bench/center-replay-exact-ntt.log
