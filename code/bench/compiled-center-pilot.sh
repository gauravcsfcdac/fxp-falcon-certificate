#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
read -r -a variants <<< "${CENTER_VARIANTS:-generic spectral}"
count=${CENTER_KEYS:-32}
for variant in "${variants[@]}"; do
    SPECTRAL_VARIANT=$variant TREE_BUILD_ONLY=1 bash bench/spectral-replay.sh
    report=bench/compiled-center-$variant.log
    if [[ $count != 32 ]]; then
        report=bench/compiled-center-$variant-$count.log
    fi
    taskset -c "${CPU:-4}" "build/width-stages/$variant-ntt" centers-expanded "$count" |
        .venv/bin/python -u oracle/fft_centers.py "$count" | tee "$report"
done
if [[ $count == 32 && " ${variants[*]} " == *" generic "* ]]; then
    cp bench/compiled-center-generic.log bench/compiled-center-pilot.log
fi
