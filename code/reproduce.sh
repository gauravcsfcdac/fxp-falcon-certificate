#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

python_bin=${PYTHON_BIN:-.venv/bin/python}
if [[ -z ${PYTHON_BIN:-} ]] && ! .venv/bin/python -c 'import mpmath, z3' 2>/dev/null; then
    python3 -m venv .venv
    "$python_bin" -m pip install -r artifact/requirements.txt
fi

"$python_bin" proof/exact_target.py
"$python_bin" proof/target_ntt.py
"$python_bin" proof/fused_center_primitives.py bench/authenticated-tree-profiles.log
"$python_bin" proof/fused_signer.py bench/authenticated-tree-profiles.log
"$python_bin" proof/padded_rom_tail.py --sensitivity
"$python_bin" proof/randomness_budget.py
"$python_bin" proof/proposal_acceptance_span.py
"$python_bin" proof/lazy_compare.py
"$python_bin" proof/fixed_proposal_equivalence.py
"$python_bin" bench/summarize_fused_key_study.py bench/fused-key-study 10000
mkdir -p build/asiaccs-review
cat bench/fused-key-study/[0-9]*.log > build/asiaccs-review/cohort.log
"$python_bin" proof/compare_center_certificates.py --fused --repeats 1 \
    build/asiaccs-review/cohort.log build/asiaccs-review/center-comparison-reproduced.csv
PYTHONPATH=proof "$python_bin" bench/review_quantities.py
PYTHONPATH=proof "$python_bin" bench/summarize_braga_cohort.py 1000 --cohort-dir archived-data/braga-tree-cohort
PYTHONPATH=proof "$python_bin" bench/summarize_center_energy.py archived-data/center-energy-study

sha256sum -c archived-data/asiaccs-holdout/frozen-gates.sha256
"$python_bin" bench/summarize_fused_key_study.py archived-data/asiaccs-holdout 1000

if [[ ${BUILD_SIGNER:-0} == 1 ]]; then
    (cd upstream/fixed-point-c && PATH="/usr/bin:$PATH" make -j"${JOBS:-4}")
    CERTIFIED_VARIANTS="certified-refreshed-padded-test certified-refreshed-fused-padded-test" \
        bash bench/certified.sh
    REFERENCE_LOADED_MATCH=1 REFERENCE_VECTORS=1 bash bench/reference-padded.sh
    REFERENCE_LOADED_MATCH=1 REFERENCE_AUDIT=1 bash bench/reference-padded.sh
fi
