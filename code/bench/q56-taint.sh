#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
fixed=upstream/fixed-point-c
output=build/capped/q56-taint
flags=()
if [[ ${Q56_MASKED_GUARD:-0} == 1 ]]; then
    output+=-masked
    flags+=(-DFXP_CERTIFIED_TREE)
fi
if [[ ${Q56_FIXED_PROPOSAL:-0} == 1 ]]; then
    output+=-fixed
    flags+=(-DFXP_Q56_FIXED_PROPOSAL)
fi
report="bench/${output##*/}.log"
mkdir -p build/capped
/usr/bin/clang -O2 -g -gdwarf-4 -D_GNU_SOURCE -DFALCON_UNALIGNED=0 -I "$fixed" -I c \
    "${flags[@]}" c/q56_taint_probe.c "$fixed"/{codec,common,falcon,fft,fpr,rng,shake,sign,sign_ref,vrfy}.c \
    "$fixed/ntrugen/src/libntrugen.a" "$fixed/keygen_ref/build/libkeygen.a" -o "$output"
status=0
valgrind --tool=memcheck --error-exitcode=99 "$output" > "$report" 2>&1 || status=$?
[[ $status == 99 ]]
rg 'Conditional jump|q56_sampler.h:|ERROR SUMMARY' "$report"
