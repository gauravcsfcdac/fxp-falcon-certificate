#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

audit=${1:-build/reference-loaded/large-audit}
fixed=upstream/fixed-point-c
/usr/bin/clang -O3 -g0 -D_GNU_SOURCE -DFALCON_UNALIGNED=0 -DFXP_REFERENCE_KEYS=100 \
    -DFXP_REFERENCE_REQUESTS=10000 -DFXP_REFERENCE_ATTEMPT_PROBE -I "$fixed" \
    c/reference_padded_bench.c c/loaded_bench_hooks.c "$audit/braga-sign.c" \
    build/width-stages/{fft_projected,fpr_defined}.c \
    "$fixed"/{codec,common,falcon,rng,shake,sign_ref,vrfy}.c \
    "$fixed/ntrugen/src/libntrugen.a" "$fixed/keygen_ref/build/libkeygen.a" -o "$audit/braga-projected"
taskset -c "${CPU:-4}" "$audit/braga-projected" vectors 0 1 < "$audit/keys.bin" > "$audit/projected-first.bin"

python3 - "$audit" <<'PY' | tee bench/asiaccs-braga-projection-differential.log
from hashlib import shake_256
from pathlib import Path
import sys

directory = Path(sys.argv[1])
with (directory / "braga-attempts.bin").open("rb") as reference:
    original = reference.read(667 * 10000)
with (directory / "clang.vectors").open("rb") as reference:
    loaded = reference.read(666 * 10000)
projected = (directory / "projected-first.bin").read_bytes()
assert len(original) == len(projected) == 667 * 10000
assert len(loaded) == 666 * 10000
original_vs_loaded = projected_vs_loaded = original_vs_projected = 0
for index in range(10000):
    a = original[667 * index:667 * (index + 1)]
    p = projected[667 * index:667 * (index + 1)]
    b = loaded[666 * index:666 * (index + 1)]
    expected = shake_256(b"R\0" + (index + 1).to_bytes(4, "little")).digest(40)
    assert a[0] == p[0] == 1 and b[1:41] == expected
    original_vs_loaded += a[1:] != b
    projected_vs_loaded += p[1:] != b
    original_vs_projected += a != p
    if a[1:] != b:
        print(f"Shared fixture 0, input {index + 1}: projected Braga matches loaded signer = {p[1:] == b}.")
print("10,000 signatures each, shared fixture 0, all verified and first attempts accepted.")
print(f"Differing outputs: original/loaded {original_vs_loaded}, "
      f"projected/loaded {projected_vs_loaded}, original/projected {original_vs_projected}.")
PY
