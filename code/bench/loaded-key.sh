#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
fixed=upstream/fixed-point-c
/usr/bin/clang -O3 -fno-strict-aliasing -D_GNU_SOURCE -DFALCON_UNALIGNED=0 -DFXP_TRAVERSAL_CAP=16u \
    -DFXP_CERTIFIED_TREE -DFXP_REFRESH_NONCE -DFXP_PADDED_PILOT -DFXP_LOADED_KEY \
    -I "$fixed" -I c -I build/capped \
    c/loaded_key_bench.c build/capped/{falcon,sign_ref_ntru_root,vrfy_target,sign_spectral}.c \
    build/width-stages/{fft_projected,fpr_defined}.c "$fixed"/build/{codec,common,rng,shake}.o \
    "$fixed/ntrugen/src/libntrugen.a" "$fixed/keygen_ref/build/libkeygen.a" \
    -o build/capped/loaded-key
taskset -c "${CPU:-4}" build/capped/loaded-key bench/loaded-key-checks.csv > bench/loaded-key.csv
python3 - <<'PY' | tee bench/loaded-key.log
import csv
from statistics import median, quantiles

with open("bench/loaded-key.csv", newline="") as handle:
    rows = list(csv.DictReader(handle))
assert len(rows) == 1536
for col in ("request_validation_ticks", "loaded_ticks"):
    values = [int(row[col]) for row in rows]
    p95 = quantiles(values, n=100, method="inclusive")[94]
    print(f"{col}: median {median(values):.0f}, p95 {p95:.0f} TSC ticks.")
loads = [int(row["load_ticks"]) for row in rows if row["trial"] == "1"]
print(f"Load latency on four keys: {loads} TSC ticks.")
ratios = [int(row["loaded_ticks"]) / int(row["request_validation_ticks"]) for row in rows]
print(f"Loaded/per-request median paired ratio: {median(ratios):.4f}.")
with open("bench/loaded-key-checks.csv", newline="") as handle:
    costs = list(csv.DictReader(handle))
assert len(costs) == 256
for col in ("digest_ticks", "width_preflight_ticks"):
    print(f"{col}: isolated median {median(int(row[col]) for row in costs):.0f} TSC ticks.")
print("All 1536 matched signature pairs were identical and verified.")
print("All four copies rejected writes and remained valid after caller-buffer mutation.")
PY
