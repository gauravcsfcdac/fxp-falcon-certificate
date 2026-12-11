#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
count=${KEY_STUDY_COUNT:-10000}
jobs=${KEY_STUDY_JOBS:-12}
directory=${KEY_STUDY_DIR:-bench/fused-key-study}
batch=32
mkdir -p "$directory"
SPECTRAL_VARIANT=spectral TREE_BUILD_ONLY=1 bash bench/spectral-replay.sh
export count directory batch
seq 0 "$batch" "$((count - 1))" | xargs -n 1 -P "$jobs" bash -e -u -o pipefail -c '
    start=$1
    size=$((count - start))
    if ((size > batch)); then size=$batch; fi
    if [[ -f $directory/$start.log ]]; then exit 0; fi
    build/width-stages/spectral-ntt fresh-tree "$size" "$start" |
        .venv/bin/python -u oracle/tree_certificate.py "$size" > "$directory/$start.partial"
    mv -- "$directory/$start.partial" "$directory/$start.log"
' study-worker
.venv/bin/python bench/summarize_fused_key_study.py "$directory" "$count" | tee "${KEY_STUDY_LOG:-bench/fused-key-study.log}"
