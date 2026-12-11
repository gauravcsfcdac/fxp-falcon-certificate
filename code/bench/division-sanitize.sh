#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 bench/build_width_stages.py
upstream=upstream/fixed-point-c
for mode in pinned defined; do
    source="$upstream/fpr.c"
    if [[ $mode == defined ]]; then
        source=build/width-stages/fpr_defined.c
    fi
    /usr/bin/clang -O1 -g -DFALCON_UNALIGNED=0 -fsanitize=undefined \
        -fno-sanitize-recover=undefined -I "$upstream" c/division_smoke.c \
        "$source" -o "build/width-stages/division-$mode"
    status=0
    "build/width-stages/division-$mode" > "bench/division-$mode.log" 2>&1 || status=$?
    if [[ $mode == pinned ]]; then
        [[ $status != 0 ]]
        rg -i 'zero.*clz|clz.*zero' "bench/division-$mode.log"
    else
        [[ $status == 0 ]]
        cat "bench/division-$mode.log"
    fi
done
