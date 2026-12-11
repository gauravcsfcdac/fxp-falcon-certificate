#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
TREE_BUILD_ONLY=1 bash bench/spectral-replay.sh
out=build/center-energy-study
mkdir -p "$out"
pids=()
for first in 0 25 50 75; do
    (build/width-stages/spectral-ntt centers-expanded 25 100 "$first" |
        FXP_CENTER_BACKEND=arb .venv/bin/python -u oracle/fft_centers.py 25 100 > "$out/shard-$first.log") &
    pids+=("$!")
done
for pid in "${pids[@]}"; do
    wait "$pid"
done
build/width-stages/spectral-ntt tree 100 |
    FXP_INTERVAL_BACKEND=arb .venv/bin/python oracle/tree_certificate.py 100 > "$out/profiles.log"
PYTHONPATH=proof .venv/bin/python bench/summarize_center_energy.py "$out"
