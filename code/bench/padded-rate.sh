#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
fixed=upstream/fixed-point-c
/usr/bin/clang -O3 -D_GNU_SOURCE -DFALCON_UNALIGNED=0 -DFXP_TRAVERSAL_CAP=16u \
    -DFXP_CERTIFIED_TREE -DFXP_REFRESH_NONCE -DFXP_PADDED_PILOT -DFXP_PADDED_TRACE \
    -I "$fixed" -I c -I build/capped \
    c/padded_rate_bench.c build/capped/{falcon,sign_ref_ntru_root,vrfy_target,sign_spectral_generic}.c \
    build/width-stages/{fft_projected,fpr_defined}.c "$fixed"/build/{codec,common,rng,shake}.o \
    "$fixed/ntrugen/src/libntrugen.a" "$fixed/keygen_ref/build/libkeygen.a" \
    -o build/capped/padded-rate
taskset -c "${CPU:-4}" build/capped/padded-rate > bench/padded-rate.csv
python3 - <<'PY' | tee bench/padded-rate.log
import csv
from collections import Counter

with open("bench/padded-rate.csv", newline="") as handle:
    rows = list(csv.DictReader(handle))
assert len(rows) == 8192
assert len({(row["key"], row["trial"]) for row in rows}) == len(rows)
counts = Counter(int(row["attempts"]) for row in rows)
encoding = sum(int(row["encoding_rejections"]) for row in rows)
attempts = sum(k * v for k, v in counts.items())
print(f"Verified 666-byte signatures: {len(rows)}; total attempts: {attempts}.")
print(f"Attempts per request: {dict(sorted(counts.items()))}.")
print(f"Norm rejections: {attempts-len(rows)-encoding}; encoding rejections: {encoding}.")
print("Public fixtures on the research scalar walker; observed rates are not ideal-game bounds.")
PY
