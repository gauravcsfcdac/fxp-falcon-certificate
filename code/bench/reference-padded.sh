#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=build/reference-padded
report=bench/reference-padded
modes=(native emulated braga)
if [[ ${REFERENCE_VECTORS:-0} == 1 && ${REFERENCE_LOADED_MATCH:-0} != 1 ]]; then
    echo "Vector comparison requires REFERENCE_LOADED_MATCH=1." >&2
    exit 2
fi
if [[ ${REFERENCE_LOADED_MATCH:-0} == 1 ]]; then
    out=build/reference-loaded
    report=bench/reference-loaded
    modes+=(loaded)
    if [[ ${REFERENCE_LOADED_NTT:-0} == 1 ]]; then
        report=bench/reference-loaded-ntt
        modes+=(loaded-ntt)
    fi
fi
out=${REFERENCE_BUILD_DIR:-$out}
report+=${REFERENCE_REPORT_TAG:-}
mkdir -p "$out"
reference=upstream/Falcon-impl-20211101
fixed=upstream/fixed-point-c
sources=(codec common falcon fft fpr keygen rng shake sign vrfy)
opts=(-O3 -g0 -D_GNU_SOURCE -DFALCON_UNALIGNED=0)
if [[ ${REFERENCE_LOADED_MATCH:-0} == 1 ]]; then
    opts+=(-DFXP_REFERENCE_KEYS=4 -DFXP_REFERENCE_REQUESTS=64)
fi
for mode in native emulated; do
    files=()
    for file in "${sources[@]}"; do
        files+=("$reference/$file.c")
    done
    backend=(-DFALCON_FPNATIVE=1)
    if [[ $mode == emulated ]]; then
        backend=(-DFALCON_FPEMU=1)
    fi
    /usr/bin/clang "${opts[@]}" "${backend[@]}" -I "$reference" \
        c/reference_padded_bench.c "${files[@]}" -lm -o "$out/$mode"
done
files=()
for file in codec common falcon fft fpr rng shake sign sign_ref vrfy; do
    files+=("$fixed/$file.c")
done
/usr/bin/clang "${opts[@]}" -I "$fixed" c/reference_padded_bench.c "${files[@]}" \
    "$fixed/ntrugen/src/libntrugen.a" "$fixed/keygen_ref/build/libkeygen.a" -o "$out/braga"
generator=native
build_loaded() {
    local compiler=$1 binary=$2
    shift 2
    "$compiler" "${opts[@]}" -fno-strict-aliasing "$@" \
        -DFXP_REFERENCE_LOADED -DFXP_TRAVERSAL_CAP=16u -DFXP_CERTIFIED_TREE \
        -DFXP_REFRESH_NONCE -DFXP_PADDED_PILOT -DFXP_LOADED_KEY \
        -I "$fixed" -I c -I build/capped c/reference_padded_bench.c c/loaded_bench_hooks.c \
        build/capped/{falcon,sign_ref_ntru_root,vrfy_target,sign_spectral}.c \
        build/width-stages/{fft_projected,fpr_defined}.c "$fixed"/{codec,common,rng,shake}.c \
        "$fixed/ntrugen/src/libntrugen.a" "$fixed/keygen_ref/build/libkeygen.a" -o "$binary"
}
if [[ ${REFERENCE_LOADED_MATCH:-0} == 1 ]]; then
    build_loaded /usr/bin/clang "$out/loaded"
    if [[ ${REFERENCE_LOADED_NTT:-0} == 1 ]]; then
        build_loaded /usr/bin/clang "$out/loaded-ntt" -DFXP_TARGET_NTT
    fi
    generator=loaded
fi
if [[ ${REFERENCE_LARGE_AUDIT:-0} == 1 ]]; then
    [[ $generator == loaded ]]
    audit="${REFERENCE_AUDIT_DIR:-$out/large-audit}"
    mkdir -p "$audit"
    if [[ ${REFERENCE_AUDIT_REUSE:-0} != 1 ]]; then
        SPECTRAL_VARIANT=spectral TREE_BUILD_ONLY=1 bash bench/spectral-replay.sh
        build/width-stages/spectral-ntt tree 128 |
            FXP_INTERVAL_BACKEND="${FXP_INTERVAL_BACKEND:-arb}" .venv/bin/python oracle/tree_certificate.py 128 \
            > "$audit/profiles.log"
        .venv/bin/python bench/build_center_allowlist.py "$audit/profiles.log" \
            > "$audit/center_allowlist.inc" 2> "$audit/enrollment.log"
        build_loaded /usr/bin/clang "$audit/generator" -UFXP_REFERENCE_KEYS -DFXP_REFERENCE_KEYS=128
        "$audit/generator" generate > "$audit/all-keys.bin"
        .venv/bin/python - "$audit" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, "bench")
from build_center_allowlist import read_profiles

directory = Path(sys.argv[1])
rows, _ = read_profiles(directory / "profiles.log")
keys = (directory / "all-keys.bin").read_bytes()
size, remainder = divmod(len(keys), 128)
assert size and not remainder
selected = [i for i, (_, _, _, failures) in rows.items() if not failures][:100]
assert len(selected) == 100
(directory / "keys.bin").write_bytes(b"".join(keys[i*size:(i+1)*size] for i in selected))
PY
    else
        [[ -s $audit/keys.bin && -s $audit/center_allowlist.inc && -s $audit/enrollment.log ]]
    fi
    options=(-UFXP_REFERENCE_KEYS -DFXP_REFERENCE_KEYS=100
             -UFXP_REFERENCE_REQUESTS -DFXP_REFERENCE_REQUESTS=10000 -DFXP_TARGET_NTT -I "$audit")
    build_loaded /usr/bin/clang "$audit/clang" "${options[@]}"
    build_loaded /usr/bin/gcc "$audit/gcc" "${options[@]}"
    python3 bench/run_vector_shards.py "$audit/clang" "$audit/keys.bin" "$audit/clang.vectors" \
        100 "${AUDIT_CLANG_CPU:-6}" &
    clang_pid=$!
    python3 bench/run_vector_shards.py "$audit/gcc" "$audit/keys.bin" "$audit/gcc.vectors" \
        100 "${AUDIT_GCC_CPU:-8}" &
    gcc_pid=$!
    status=0
    wait "$clang_pid" || status=$?
    wait "$gcc_pid" || status=$?
    [[ $status == 0 ]]
    [[ $(wc -c < "$audit/clang.vectors") == 666000000 ]]
    cmp "$audit/clang.vectors" "$audit/gcc.vectors"
    {
        echo "1,000,000 GCC and Clang signatures verified and byte-identical."
        echo "100 certified public-seeded keys, 10,000 distinct inputs per key, loaded NTT signer."
        printf 'Eligible profiles before selection: '
        rg -c ': admitted,' "$audit/enrollment.log"
        sha256sum "$audit/clang.vectors"
    } | tee "${REFERENCE_DIFFERENTIAL_LOG:-bench/loaded-million-differential.log}"
    if [[ ${REFERENCE_LARGE_BRAGA:-0} == 1 ]]; then
        python3 bench/build_braga_attempt_probe.py "$audit/braga-sign.c"
        probe=(-DFXP_REFERENCE_ATTEMPT_PROBE)
        /usr/bin/clang "${opts[@]}" "${options[@]}" "${probe[@]}" -I "$fixed" \
            c/reference_padded_bench.c c/loaded_bench_hooks.c "$audit/braga-sign.c" \
            "$fixed"/{codec,common,falcon,fft,fpr,rng,shake,sign_ref,vrfy}.c \
            "$fixed/ntrugen/src/libntrugen.a" "$fixed/keygen_ref/build/libkeygen.a" -o "$audit/braga-probe"
        build_loaded /usr/bin/clang "$audit/loaded-probe" "${options[@]}" "${probe[@]}"
        python3 bench/run_vector_shards.py "$audit/loaded-probe" "$audit/keys.bin" "$audit/loaded-attempts.bin" \
            100 "${AUDIT_CLANG_CPU:-6}" &
        loaded_pid=$!
        python3 bench/run_vector_shards.py "$audit/braga-probe" "$audit/keys.bin" "$audit/braga-attempts.bin" \
            100 "${AUDIT_GCC_CPU:-8}" &
        braga_pid=$!
        status=0
        wait "$loaded_pid" || status=$?
        wait "$braga_pid" || status=$?
        [[ $status == 0 ]]
        python3 bench/compare_braga_attempts.py "$audit/braga-attempts.bin" "$audit/loaded-attempts.bin" 1000000 "$audit/clang.vectors" |
            tee bench/loaded-million-braga-attempts.log
    fi
    exit
fi
"$out/$generator" generate > "$out/public-fixture-keys.bin"
if [[ ${REFERENCE_TAINT:-0} == 1 ]]; then
    [[ $generator == loaded ]]
    binary=loaded-taint
    backend=()
    report=bench/loaded-binary-taint.log
    if [[ ${REFERENCE_LOADED_NTT:-0} == 1 ]]; then
        binary=loaded-ntt-taint
        backend+=(-DFXP_TARGET_NTT)
        report=bench/loaded-ntt-binary-taint.log
    fi
    build_loaded /usr/bin/clang "$out/$binary" "${backend[@]}" -g -gdwarf-4 \
        -UFXP_REFERENCE_REQUESTS -DFXP_REFERENCE_REQUESTS=1 -DFXP_REFERENCE_TAINT
    status=0
    valgrind --tool=memcheck --error-exitcode=99 "$out/$binary" vectors \
        < "$out/public-fixture-keys.bin" > "$out/$binary.vectors" \
        2> "$report" || status=$?
    [[ $status == 0 || $status == 99 ]]
    [[ $(wc -c < "$out/$binary.vectors") == 2664 ]]
    rg 'ERROR SUMMARY' "$report"
    exit
fi
if [[ ${REFERENCE_AUDIT:-0} == 1 ]]; then
    [[ $generator == loaded ]]
    "$out/loaded" vectors < "$out/public-fixture-keys.bin" > "$out/loaded-audit.vectors"
    {
        for mode in gcc sanitizers ntt; do
            if [[ $mode == gcc ]]; then
                build_loaded /usr/bin/gcc "$out/loaded-$mode"
            elif [[ $mode == sanitizers ]]; then
                build_loaded /usr/bin/clang "$out/loaded-$mode" -O2 -g \
                    -fsanitize=address,undefined -fno-sanitize-recover=all
            else
                build_loaded /usr/bin/clang "$out/loaded-$mode" -DFXP_TARGET_NTT
            fi
            "$out/loaded-$mode" vectors < "$out/public-fixture-keys.bin" > "$out/$mode.vectors"
            cmp "$out/loaded-audit.vectors" "$out/$mode.vectors"
            echo "$mode: 256 verified signatures byte-identical to the optimized Clang build."
        done
    } 2>&1 | tee bench/loaded-binary-audit.log
    exit
fi
if [[ ${REFERENCE_TIMING_SCREEN:-0} == 1 ]]; then
    [[ $generator == loaded ]]
    binary=loaded
    if [[ ${REFERENCE_LOADED_NTT:-0} == 1 ]]; then
        binary=loaded-ntt
    fi
    screen="bench/$binary-timing-screen${REFERENCE_TIMING_TAG:-}"
    timing_case=${REFERENCE_TIMING_CASE:-timing}
    [[ $timing_case == timing || $timing_case == timing-message ]]
    [[ $timing_case == timing ]] || screen+="-message"
    samples=${TIMING_SAMPLES:-40000}
    if [[ $samples != 40000 ]]; then
        [[ $samples =~ ^[1-9][0-9]{0,7}$ ]]
        backend=()
        [[ $binary != loaded-ntt ]] || backend+=(-DFXP_TARGET_NTT)
        build_loaded /usr/bin/clang "$out/$binary-screen" "${backend[@]}" "-DFXP_TIMING_SAMPLES=$samples"
        binary+=-screen
        screen+="-$samples"
    fi
    python3 bench/timing_strata.py "$out/$binary" "$out/public-fixture-keys.bin" \
        "$timing_case" "$samples" "${TIMING_CPUS:-${CPU:-4}}" "$screen.csv" | tee "$screen.log"
    exit
fi
if [[ ${REFERENCE_VECTORS:-0} == 1 ]]; then
    for mode in braga loaded; do
        "$out/$mode" vectors < "$out/public-fixture-keys.bin" > "$out/$mode.vectors"
    done
    python3 - "$out" <<'PY' | tee bench/reference-signature-vectors.log
from hashlib import shake_256
from pathlib import Path
import sys

directory = Path(sys.argv[1])
braga = (directory / "braga.vectors").read_bytes()
loaded = (directory / "loaded.vectors").read_bytes()
size, requests = 666, 64
assert len(braga) == len(loaded) == 4 * requests * size
print("Shared serialized key, message and signing seed for each vector.")
for key in range(4):
    start = key * requests * size
    matches = sum(braga[i:i + size] == loaded[i:i + size]
                  for i in range(start, start + requests * size, size))
    print(f"Fixture {key}: {matches}/{requests} byte-identical; all signatures verified in both builds.")
initial = 0
for key in range(4):
    for trial in range(1, requests + 1):
        offset = (key * requests + trial - 1) * size
        expected_nonce = shake_256(bytes((ord("R"), key, trial))).digest(40)
        initial += loaded[offset + 1:offset + 41] == expected_nonce
print(f"Refreshed prototype retained the initial nonce in {initial}/{4 * requests} cases.")
print("Braga may reuse the initial nonce on retries, so the nonce does not count its attempts.")
print("Deterministic Braga comparison for the complete prototype; no isolation of individual changes.")
PY
    for mode in defined projected; do
        fft="$fixed/fft.c"
        if [[ $mode == projected ]]; then
            fft=build/width-stages/fft_projected.c
        fi
        /usr/bin/clang "${opts[@]}" -I "$fixed" c/braga_legacy_kat.c "$fft" \
            build/width-stages/fpr_defined.c "$fixed"/{codec,common,falcon,rng,shake,sign,sign_ref,vrfy}.c \
            "$fixed/ntrugen/src/libntrugen.a" "$fixed/keygen_ref/build/libkeygen.a" -o "$out/legacy-kat-$mode"
        "$out/legacy-kat-$mode" 2>&1 | tee "bench/legacy-kat-$mode.log"
    done
    exit
fi
{
    printf 'mode,round,key,trial,tsc_ticks,bytes\n'
    for round in 0 1 2 3 4 5; do
        for ((i = 0; i < ${#modes[@]}; ++i)); do
            mode=${modes[$(((round + i) % ${#modes[@]}))]}
            taskset -c "${CPU:-4}" "$out/$mode" sign < "$out/public-fixture-keys.bin" |
                sed "s/^/$mode,$round,/"
        done
    done
} > "$report.csv"
python3 - "$report.csv" "${modes[@]}" <<'PY' | tee "$report.log"
import csv
from collections import defaultdict
from statistics import median, quantiles
import sys

modes = defaultdict(dict)
with open(sys.argv[1], newline="") as handle:
    for row in csv.DictReader(handle):
        key = tuple(row[col] for col in ("round", "key", "trial"))
        assert key not in modes[row["mode"]] and row["bytes"] == "666"
        modes[row["mode"]][key] = int(row["tsc_ticks"])
assert modes.keys() == set(sys.argv[2:])
for mode in sys.argv[2:]:
    assert modes[mode].keys() == modes["native"].keys()
    values = list(modes[mode].values())
    assert len(values) == 1536
    p95 = quantiles(values, n=100, method="inclusive")[94]
    print(f"{mode}: {len(values)} verified, median {median(values):.0f} TSC ticks, p95 {p95:.0f}.")
for mode in sys.argv[3:]:
    print(f"{mode}/native median paired ratio: {median(modes[mode][k] / t for k, t in modes['native'].items()):.4f}.")
print("Affinity pinned; turbo, P-core topology and fixed-frequency control unavailable.")
if "loaded" not in modes:
    print("Only unmodified baseline signers; certificate port not measured.")
else:
    print("Loaded is the projected fused padded prototype; load and verification excluded from timing.")
if "loaded-ntt" in modes:
    ratios = [modes["loaded-ntt"][k] / value for k, value in modes["loaded"].items()]
    print(f"Loaded NTT/schoolbook median paired ratio: {median(ratios):.4f}.")
    ratios = [median(value / modes["braga"][key] for key, value in modes["loaded-ntt"].items()
                     if int(key[0]) == round_index) for round_index in range(6)]
    print("Loaded NTT/Braga paired median ratios by round: " + ", ".join(f"{r:.4f}" for r in ratios))

PY
