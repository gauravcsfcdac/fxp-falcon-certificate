#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 bench/build_admission.py
python3 - <<'PY'
from pathlib import Path

build = Path("build/admission")
out = Path("build/retries")
out.mkdir(parents=True, exist_ok=True)
for filename in ("sign.c", "sign_ref.c"):
    source = (build / filename).read_text()
    anchor = "\tccs = fpr_mul(isigma, spc->sigma_min);"
    assert source.count(anchor) == 1
    (out / filename).write_text("extern void research_leaf_call(__uint128_t);\n" +
        source.replace(anchor, "\tresearch_leaf_call(isigma.v);\n" + anchor))
source = (build / "falcon.c").read_text()
anchor = "\t\t/*\n\t\t * Hash message to a point. We must redo it"
assert source.count(anchor) == 2
(out / "falcon.c").write_text("extern void research_outer_round(void);\n" +
    source.replace(anchor, "\t\tresearch_outer_round();\n" + anchor))
PY
if [[ ${RETRIES_BUILD_ONLY:-0} == 1 ]]; then
    exit 0
fi
upstream=upstream/fixed-point-c
objects=()
for file in codec common fft fpr rng shake vrfy; do
    objects+=("$upstream/build/$file.o")
done
/usr/bin/clang -O3 -D_GNU_SOURCE -I "$upstream" -I c c/retry_bench.c \
    build/retries/{falcon,sign,sign_ref}.c "${objects[@]}" \
    "$upstream/ntrugen/src/libntrugen.a" "$upstream/keygen_ref/build/libkeygen.a" \
    -o build/retries/observe
taskset -c "${CPU:-2}" build/retries/observe > bench/retries.csv
python3 bench/summarize_retries.py | tee bench/retries.log
taskset -c "${CPU:-2}" build/retries/observe widths | .venv/bin/python oracle/fft_widths.py | tee bench/fft-widths.log
