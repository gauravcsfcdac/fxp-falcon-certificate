#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
audit=build/reference-loaded/large-audit
out=build/braga-component-ablation
mkdir -p "$out"/{cutoff,coin}
fixed=upstream/fixed-point-c
[[ -s "$audit/keys.bin" && -s "$audit/center_allowlist.inc" ]]
RETRIES_BUILD_ONLY=1 bash bench/retries.sh
python3 bench/build_width_stages.py
python3 bench/build_capped.py
python3 bench/build_braga_attempt_probe.py "$out/braga-sign.c"
python3 - "$out" <<'PY'
from pathlib import Path
import sys

out = Path(sys.argv[1])
candidate = Path("build/capped/sign_spectral.c").read_text()
upstream = Path("upstream/fixed-point-c/sign.c").read_text()
start = upstream.index("\n\t/*\n\t * Set the target vector to [hm, 0]", upstream.index("do_sign_tree("))
end = upstream.index("\n\t/*\n\t * Apply sampling.", start)
begin = candidate.index("\n\tresearch_exact_target(t0, t1, hm, b01, b11);")
finish = candidate.index("\n\t/*\n\t * Apply sampling.", begin)
restore_target = "\n\tfpr ni;" + upstream[start:end]
(out / "target.c").write_text(candidate[:begin] + restore_target + candidate[finish:])

sampler = Path("c/q56_sampler.h").read_text()
begin = sampler.index("    fpr a =")
end = sampler.index("    for (;;) {", begin)
begin_cut = sampler.index("        uint64_t y = ", end)
cutoff = sampler[:begin] + """    fpr dss = fpr_half(fpr_sqr(isigma));
    fpr scale = fpr_mul(isigma, sc->sigma_min);
""" + sampler[end:begin_cut] + """        int z = (int)b + (2 * (int)b - 1) * (int)j;
        fpr x = fpr_mul(fpr_sqr(fpr_sub(fpr_of(z), r)), dss);
        x = fpr_sub(x, fpr_mul(fpr_of((int)(j * j)), fpr_inv_2sqrsigma0));
        if (BerExp(&sc->p, x, scale))
            return keep * (center + z);
    }
}
#endif
"""
(out / "cutoff/q56_sampler.h").write_text(cutoff)
begin = sampler.index("        for (unsigned i = 64; i > 0;)")
end = sampler.index("\n#endif", begin)
coin = """        unsigned i = 64;
        uint32_t difference;
        do {
            i -= 8;
            difference = prng_get_u8(&sc->p) - ((uint32_t)(limit >> i) & 0xFF);
        } while (!difference && i > 0);
        if (difference >> 31)
            return keep * (center + (int)b + (2 * (int)b - 1) * (int)j);"""
(out / "coin/q56_sampler.h").write_text(sampler[:begin] + coin + sampler[end:])
PY
opts=(-O3 -g0 -D_GNU_SOURCE -DFALCON_UNALIGNED=0 -DFXP_REFERENCE_KEYS=100
      -DFXP_REFERENCE_REQUESTS=10000 -DFXP_REFERENCE_ATTEMPT_PROBE)
libs=("$fixed/ntrugen/src/libntrugen.a" "$fixed/keygen_ref/build/libkeygen.a")
/usr/bin/clang "${opts[@]}" -I "$fixed" c/reference_padded_bench.c c/loaded_bench_hooks.c \
    "$out/braga-sign.c" "$fixed"/{codec,common,falcon,fft,fpr,rng,shake,sign_ref,vrfy}.c \
    "${libs[@]}" -o "$out/sign-upstream"
for mode in baseline target cutoff coin; do
    signer=build/capped/sign_spectral.c
    [[ $mode != target ]] || signer="$out/target.c"
    /usr/bin/clang "${opts[@]}" -fno-strict-aliasing \
        -DFXP_TARGET_NTT -DFXP_REFERENCE_LOADED -DFXP_TRAVERSAL_CAP=16u \
        -DFXP_CERTIFIED_TREE -DFXP_REFRESH_NONCE -DFXP_PADDED_PILOT -DFXP_LOADED_KEY \
        -I "$fixed" -I "$audit" -I "$out/$mode" -I c -I build/capped \
        c/reference_padded_bench.c c/loaded_bench_hooks.c "$signer" \
        build/capped/{falcon,sign_ref_ntru_root,vrfy_target}.c \
        build/width-stages/{fft_projected,fpr_defined}.c "$fixed"/{codec,common,rng,shake}.c \
        "${libs[@]}" -o "$out/sign-$mode"
done
for mode in upstream baseline target cutoff coin; do
    "$out/sign-$mode" vectors 0 1 < "$audit/keys.bin" > "$out/$mode.bin"
done
python3 - "$out" <<'PY'
from pathlib import Path
import sys

root = Path(sys.argv[1])
vectors = {}
for mode in ("upstream", "baseline", "target", "cutoff", "coin"):
    data = (root / f"{mode}.bin").read_bytes()
    assert len(data) == 10000 * 667
    vectors[mode] = [data[i:i+667] for i in range(0, len(data), 667)]
assert all(row[0] == 1 for row in vectors["upstream"] + vectors["baseline"])
print("mode,compared_first_accepts,different_from_upstream,different_from_baseline")
for mode in ("baseline", "target", "cutoff", "coin"):
    shared = [(a, b, c) for a, b, c in zip(vectors[mode], vectors["upstream"], vectors["baseline"])
              if a[0] == b[0] == c[0] == 1]
    print(f"{mode},{len(shared)},{sum(a[1:] != b[1:] for a, b, _ in shared)},"
          f"{sum(a[1:] != c[1:] for a, _, c in shared)}")
PY
