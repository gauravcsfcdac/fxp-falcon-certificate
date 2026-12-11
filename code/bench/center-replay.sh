#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for variant in pinned projected-ldl-ntru-root exact-target; do
    if [[ ! -x build/width-stages/$variant ]]; then
        bench/width-stages.sh
        break
    fi
done
for variant in pinned projected-ldl-ntru-root exact-target; do
    printf '%s Replay started for %s\n' "$(date -u +%FT%TZ)" "$variant" |
        tee -a bench/research-progress.log
    taskset -c "${CPU:-2}" "build/width-stages/$variant" centers |
        .venv/bin/python -u oracle/fft_centers.py |
        tee "bench/center-replay-$variant.log"
    printf '%s Replay finished for %s\n' "$(date -u +%FT%TZ)" "$variant" |
        tee -a bench/research-progress.log
done
