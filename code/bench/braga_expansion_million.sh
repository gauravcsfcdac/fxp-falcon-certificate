#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=build/asiaccs-million-expansion
fixed=upstream/fixed-point-c
mkdir -p "$out"
[[ -s "$out/keys.bin" ]]
if [[ ! -f "$fixed/ntrugen/src/libntrugen.a" || ! -f "$fixed/keygen_ref/build/libkeygen.a" ]]; then
    (cd "$fixed" && PATH="/usr/bin:$PATH" make -j4)
fi
RETRIES_BUILD_ONLY=1 bash bench/retries.sh
python3 bench/build_width_stages.py
python3 bench/build_braga_attempt_probe.py "$out/braga-sign.c"
for variant in upstream projected defined; do
    fft="$fixed/fft.c"
    arithmetic="$fixed/fpr.c"
    if [[ $variant == projected ]]; then
        fft=build/width-stages/fft_projected.c
    fi
    if [[ $variant != upstream ]]; then
        arithmetic=build/width-stages/fpr_defined.c
    fi
    /usr/bin/clang -O3 -g0 -D_GNU_SOURCE -DFALCON_UNALIGNED=0 \
        -DFXP_REFERENCE_KEYS=100 -DFXP_REFERENCE_REQUESTS=10000 \
        -DFXP_REFERENCE_ATTEMPT_PROBE -I "$fixed" \
        c/reference_padded_bench.c c/loaded_bench_hooks.c "$out/braga-sign.c" \
        "$fft" "$arithmetic" "$fixed"/{codec,common,falcon,rng,shake,sign_ref,vrfy}.c \
        "$fixed/ntrugen/src/libntrugen.a" "$fixed/keygen_ref/build/libkeygen.a" \
        -o "$out/$variant"
done
python3 bench/run_vector_shards.py "$out/upstream" "$out/keys.bin" "$out/upstream.bin" 100 "$1" &
upstream=$!
python3 bench/run_vector_shards.py "$out/projected" "$out/keys.bin" "$out/projected.bin" 100 "$2" &
projected=$!
wait "$upstream"
wait "$projected"
python3 bench/run_vector_shards.py "$out/defined" "$out/keys.bin" "$out/defined.bin" 100 "$1,$2"
cmp "$out/upstream.bin" "$out/defined.bin"
echo "Defined-divider-only control: 1,000,000 attempt flags and returned signatures byte-identical to upstream."
