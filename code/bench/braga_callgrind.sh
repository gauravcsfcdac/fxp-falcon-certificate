#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=build/asiaccs-callgrind
mkdir -p "$out"
if [[ ! -x build/reference-loaded/loaded-ntt ]]; then
    REFERENCE_LOADED_MATCH=1 REFERENCE_LOADED_NTT=1 bash bench/reference-padded.sh
fi
RETRIES_BUILD_ONLY=1 bash bench/retries.sh
python3 bench/build_width_stages.py
fixed=upstream/fixed-point-c
/usr/bin/clang -O3 -D_GNU_SOURCE -DFALCON_UNALIGNED=0 \
    -DFXP_REFERENCE_KEYS=4 -DFXP_REFERENCE_REQUESTS=64 -I "$fixed" \
    c/reference_padded_bench.c "$fixed"/{codec,common,falcon,rng,shake,sign,sign_ref,vrfy}.c \
    build/width-stages/{fpr_defined,fft_projected}.c \
    "$fixed/ntrugen/src/libntrugen.a" "$fixed/keygen_ref/build/libkeygen.a" -o "$out/projected"

run() {
    local mode=$1 binary=$2 func=$3 stage=$4
    valgrind --tool=callgrind --collect-atstart=no --toggle-collect="$func" \
        --dump-after="$func" --compress-strings=no \
        --callgrind-out-file="$out/$mode-$stage" "$binary" vectors \
        < build/reference-loaded/public-fixture-keys.bin > "$out/$mode-$stage.vectors" \
        2> "$out/$mode-$stage.stderr"
}
for mode in native braga projected loaded-ntt; do
    binary="build/reference-loaded/$mode"
    func=falcon_sign_tree
    [[ $mode != projected ]] || binary="$out/projected"
    [[ $mode != loaded-ntt ]] || func=fxp_sign_loaded
    run "$mode" "$binary" "$func" sign
    run "$mode" "$binary" falcon_expand_privkey expand
done
python3 bench/summarize_braga_callgrind.py "$out"
