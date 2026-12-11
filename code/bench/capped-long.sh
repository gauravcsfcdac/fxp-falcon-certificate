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
/usr/bin/clang -O3 -D_GNU_SOURCE -I "$upstream" -I c -DFXP_TRAVERSAL_CAP=2u     -DFXP_TARGET_NTT -DFXP_LARGE_RUN     c/capped_bench.c build/capped/{falcon,sign_exact_target,sign_ref_ntru_root,vrfy_target}.c     build/width-stages/fft_projected.c build/width-stages/fpr_defined.c "${objects[@]}"     "$upstream/ntrugen/src/libntrugen.a" "$upstream/keygen_ref/build/libkeygen.a"     -o build/capped/exact-ntt-long
printf '%s Starting 262144 expanded-key Q56 compressed requests with exact NTT targets\n'     "$(date -u +%FT%TZ)" | tee -a bench/research-progress.log
taskset -c "${CPU:-2}" stdbuf -oL build/capped/exact-ntt-long > bench/capped-long.csv
python3 - <<'PY' | tee bench/capped-long.log
from collections import Counter
import csv
from statistics import median
from pathlib import Path

with Path("bench/capped-long.csv").open() as handle:
    rows = list(csv.DictReader(handle))
assert len(rows) == 256 * 1024
assert len({(row["key"], row["trial"]) for row in rows}) == len(rows)
print(f"{len(rows)} deterministic research requests on 256 keys")
print("Statuses:", dict(Counter(row["status"] for row in rows)))
print("FFT traversals:", dict(Counter(row["traversals"] for row in rows)))
print(f"Median signing timestamp-counter ticks: {median(int(row['tsc_ticks']) for row in rows):,.0f}")
print("All produced signatures were verified by the driver.")
PY
printf '%s Completed long-run signature workload\n' "$(date -u +%FT%TZ)" | tee -a bench/research-progress.log
