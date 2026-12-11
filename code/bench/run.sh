#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
cpu=${CPU:-2}
samples=${SAMPLES:-100000}
reps=${REPS:-21}
gcc=${GCC:-gcc}
clang=${CLANG:-/usr/bin/clang}
{
    uname -a
    lscpu
    free -h
    "$gcc" --version
    "$clang" --version
    printf 'CPU=%s samples=%s repeats=%s\n' "$cpu" "$samples" "$reps"
    git -C upstream/fixed-point-c rev-parse HEAD
    git -C upstream/fxp-falcon-py rev-parse HEAD
} > bench/host.log
for family in gcc clang; do
    compiler=$gcc
    if [[ $family == clang ]]; then
        compiler=$clang
    fi
    for level in O2 O3; do
        CC=$compiler OPT=-$level bench/build.sh
        taskset -c "$cpu" build/experiment-native "$samples" "$reps" > "bench/$family-$level-native.csv"
    done
done
CC=$gcc BACKEND=limb bench/build.sh
taskset -c "$cpu" build/experiment-limb "$samples" "$reps" > bench/gcc-O3-limb.csv
CC=$gcc bench/build.sh
taskset -c "$cpu" build/experiment-native --isolated > bench/gcc-O3-isolated.csv
build/experiment-native --endpoint > bench/endpoint.log
