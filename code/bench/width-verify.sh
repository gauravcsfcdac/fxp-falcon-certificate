#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
variant=projected-ldl-ntru-root
binary="build/width-stages/$variant"
if [[ ! -x $binary ]]; then
    bench/width-stages.sh
fi
printf '%s Starting guarded signature checks for %s\n' "$(date -u +%FT%TZ)" "$variant" | tee bench/width-verification.log
taskset -c "${CPU:-2}" stdbuf -oL "$binary" > bench/width-verification.csv
python3 bench/summarize_retries.py bench/width-verification.csv | tee -a bench/width-verification.log
printf '%s Completed signature checks\n' "$(date -u +%FT%TZ)" | tee -a bench/width-verification.log
