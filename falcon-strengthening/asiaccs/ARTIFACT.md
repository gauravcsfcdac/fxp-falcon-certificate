# Falcon-512 precision certificate artifact

The artifact reproduces the numerical checks, archived cohort analysis and
compiled experiments for the anonymous ASIACCS manuscript. It contains pinned
third-party sources with their original copyright notices. The input seeds and
key fixtures used for differential testing are public test material.

## Quick reproduction

On Linux, use Bash, Python 3 with venv support and a C toolchain for the
optional signing tests. The archived-data and proof checks require the Python
packages in artifact/requirements.txt, which the runner installs if needed.

    bash reproduce.sh

This verifies the NTT residue proof, the fused certificate and reconstruction,
the output-only and count-augmented event bounds, the lazy comparator law, the
10,000 archived arithmetic profiles, the center ablation on those same
10,000 profiles, the eight-fixture Braga width-energy sensitivity, and
summary statistics for the 1,000-key Braga cohort.
The final paired timing ratios are recalculated from both archived post-mask
sessions. The event-loss bounds come from proof/padded_rom_tail.py.

To recompile the signer and reproduce the fixture, forced-retry, and
cross-compiler/sanitizer checks, install GCC, Clang, Make and x86-64 Linux
development tools, then run:

    BUILD_SIGNER=1 bash reproduce.sh

The source build uses the vendored dependencies. It locates Clang at
/usr/bin/clang and GCC at /usr/bin/gcc.

## Longer runs

Run these after the compiled reproduction. Choose a permitted CPU index for
the timing commands. The historical archive uses TSC ticks, pinned affinity,
and uncontrolled clocks.

    CPU=12 REFERENCE_BUILD_DIR=build/benchmark-repeat REFERENCE_REPORT_TAG=-post-mask-repeat \
        REFERENCE_LOADED_MATCH=1 REFERENCE_LOADED_NTT=1 bash bench/reference-padded.sh
    TIMING_CPUS=4,5,7,9 REFERENCE_BUILD_DIR=build/timing-keys \
        REFERENCE_LOADED_MATCH=1 REFERENCE_LOADED_NTT=1 REFERENCE_TIMING_SCREEN=1 \
        REFERENCE_TIMING_TAG=-final TIMING_SAMPLES=1000000 bash bench/reference-padded.sh
    TIMING_CPUS=12,13,14,15 REFERENCE_BUILD_DIR=build/timing-messages \
        REFERENCE_LOADED_MATCH=1 REFERENCE_LOADED_NTT=1 REFERENCE_TIMING_SCREEN=1 \
        REFERENCE_TIMING_CASE=timing-message REFERENCE_TIMING_TAG=-final \
        TIMING_SAMPLES=1000000 bash bench/reference-padded.sh
    REFERENCE_LOADED_MATCH=1 REFERENCE_LOADED_NTT=1 REFERENCE_TAINT=1 bash bench/reference-padded.sh

The timing commands use independent per-core schedules and a stratified
mean contrast. Any permitted CPU list is supported, including a single
CPU. The taint run requires Valgrind and reports remaining secret-related
control flow. The timing evidence concerns only the tested input classes.

Install the Arb backend in the venv before the million-signature runs.
Choose disjoint lists of permitted CPU indices. Allow at least 4 GB of
temporary and output space. The runner enrolls 100 public-seeded keys,
checks signatures under both compilers, and then records real first
traversals for the comparison against Braga. An acceptance disagreement is
counted even when the eventual returned signatures verify in both builds.

    .venv/bin/python -m pip install -r artifact/requirements-cohort.txt
    AUDIT_CLANG_CPU=0,2,6,10 AUDIT_GCC_CPU=1,3,8,11 \
        REFERENCE_LOADED_MATCH=1 REFERENCE_LARGE_AUDIT=1 REFERENCE_LARGE_BRAGA=1 \
        REFERENCE_DIFFERENTIAL_LOG=bench/loaded-million-differential-post-mask.log \
        bash bench/reference-padded.sh
    CPU=4 bash bench/braga-projection-control.sh

The last command reruns the 10,000-input comparison under Braga's
signer with the defined divider and projected expansion.

To regenerate the eight-tree width audit with Arb, run:

    FXP_INTERVAL_BACKEND=arb bash bench/braga-tree-probe.sh
    bash bench/braga-projection-sites.sh
    PYTHONPATH=proof .venv/bin/python bench/review_quantities.py

The tree probe also reports directed maximum and RMS relative width errors.
The Type 1 comparison in the paper uses the upstream and projected rows,
archived in bench/asiaccs-relative-width.log.

The separate 1,000-key Braga cohort uses the deterministic C key generator
seeds documented in c/braga_tree_probe.c. The default reproduction reduces
the archived interval data. To rebuild the cohort, first build the C upstream
as in the BUILD_SIGNER command above, then run:

    .venv/bin/python -m pip install -r artifact/requirements-cohort.txt
    bash bench/braga-tree-probe.sh 1000
    PYTHONPATH=proof .venv/bin/python bench/summarize_braga_cohort.py 1000

Pass --cdf followed by a CSV path to regenerate the cohort and fixture plot data.

To replay the Type 2 comparison on the eight public fixtures, run the
eight-tree audit above, install the Python model dependencies, and run:

    .venv/bin/python -m pip install beartype pycryptodome
    build/reference-padded/braga-tree-probe-upstream < build/reference-padded/public-fixture-keys.bin |
        .venv/bin/python bench/braga_type2_width.py

To collect deterministic signing and expansion instruction counts with
Valgrind, build the signer first, then run:

    bash bench/braga_callgrind.sh

After the million-input run prepares the audit keys and allowlist, rerun its
first 10,000 inputs with the component controls:

    bash bench/braga_component_ablation.sh

After installing the Arb dependency, replay the projected fixed-point
arithmetic on 100 public-seeded keys and 100 requests per key:

    bash bench/center-energy-study.sh

The 1,000-key holdout uses fresh system entropy and the previous draft's
gate code. The default reproduction verifies the frozen hashes and reduces
the archived holdout. To generate an independent new cohort after building
the signer, choose an unused output path and run:

    FXP_INTERVAL_BACKEND=arb KEY_STUDY_COUNT=1000 KEY_STUDY_JOBS=4 \
        KEY_STUDY_DIR=build/repeated-holdout KEY_STUDY_LOG=bench/repeated-holdout.log \
        bash bench/fused-key-study.sh

The archive includes the public test keys for the million-input expansion
control. After the million-input compatibility run creates the prototype
stream, use two disjoint lists of permitted CPU indices in place of the
lists below:

    bash bench/braga_expansion_million.sh 0,1,2 3,4,5
    python3 bench/braga_expansion_compare.py build/asiaccs-million-expansion \
        build/reference-loaded/large-audit/clang.vectors
    bash bench/braga_center_prediction.sh
    bash bench/braga_center_prediction.sh build/asiaccs-million-expansion/expansion-mismatch-inputs.csv

The two prediction invocations replay 100 inputs and the 62 expansion-only
mismatches, respectively. They compare their instrumented outputs with the
million-input streams before summarizing the first divergence.

To regenerate a fresh 10,000-key comparison, use a new output directory.

    FXP_INTERVAL_BACKEND=arb KEY_STUDY_COUNT=10000 KEY_STUDY_JOBS=12 KEY_STUDY_DIR=build/asiaccs-new-cohort bash bench/fused-key-study.sh

## Scope

The loaded runtime allowlist ships with four fixture keys. The archived
10,000-key result refers to the arithmetic gate on profiles. The proof concerns
the documented conditional source path and idealized counts. Whole-binary
equivalence, official FN-DSA KAT parity, and resistance to physical or
microarchitectural leakage remain outside the demonstrated claims.
