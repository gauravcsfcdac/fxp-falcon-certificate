#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
SPECTRAL_VARIANT=generic TREE_BUILD_ONLY=1 bash bench/spectral-replay.sh
directory=$(mktemp -d)
trap 'rm -r -- "$directory"' EXIT
pids=()
for shard in 0 1 2 3; do
    (build/width-stages/generic-ntt fresh-tree 16 "$((16 * shard))" |
        .venv/bin/python -u oracle/tree_certificate.py 16 > "$directory/$shard.log") &
    pids+=("$!")
done
for pid in "${pids[@]}"; do
    wait "$pid"
done
cat "$directory"/{0,1,2,3}.log > bench/fresh-key-profiles.log
.venv/bin/python bench/summarize_key_cohort.py bench/fresh-key-profiles.log | tee bench/fresh-key-cohort.log
