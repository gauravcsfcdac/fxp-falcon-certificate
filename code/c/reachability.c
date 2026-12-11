/* Aggregate leaf encodings for locally generated Falcon-512 research keys. */
#define main baseline_benchmark_main
#include "sign_bench.c"
#undef main
#include <inttypes.h>

enum { KEYS = 128 };
static struct {
    uint64_t min, max, calls, equal, above, wide;
} observed;

void observe_leaf(__uint128_t isigma, __uint128_t ccs)
{
    const __uint128_t one = (__uint128_t)1 << 64;
    observed.calls++;
    if (isigma >= one) {
        observed.wide++;
    } else {
        uint64_t raw = (uint64_t)isigma;
        if (raw < observed.min)
            observed.min = raw;
        if (raw > observed.max)
            observed.max = raw;
    }
    observed.equal += ccs == one;
    observed.above += ccs > one;
}

int main(void)
{
    puts("key,mode,calls,min_isigma_q64,max_isigma_q64,ccs_equal_one,ccs_above_one,isigma_ge_one");
    for (unsigned key = 0; key < KEYS; key++) {
        uint8_t seed[] = {'Q', '6', '4', 'L', key};
        shake256_context rng;
        shake256_init_prng_from_seed(&rng, seed, sizeof seed);
        int rc = falcon_keygen_make(&rng, LOGN, private_key, sizeof private_key,
            public_key, sizeof public_key, scratch, sizeof scratch);
        if (!rc)
            rc = falcon_expand_privkey(expanded, sizeof expanded, private_key,
                sizeof private_key, scratch, sizeof scratch);
        if (rc)
            return 1;
        for (unsigned mode = 0; mode < 2; mode++) {
            uint8_t sig[FALCON_SIG_COMPRESSED_MAXSIZE(LOGN)];
            size_t length = sizeof sig;
            observed.min = UINT64_MAX;
            observed.max = observed.calls = observed.equal = observed.above = observed.wide = 0;
            if (mode == 0) {
                rc = falcon_sign_dyn(&rng, sig, &length, FALCON_SIG_COMPRESSED,
                    private_key, sizeof private_key, seed, sizeof seed, scratch, sizeof scratch);
            } else {
                rc = falcon_sign_tree(&rng, sig, &length, FALCON_SIG_COMPRESSED,
                    expanded, seed, sizeof seed, scratch, sizeof scratch);
            }
            if (rc || observed.calls < 1024 || observed.calls % 1024 != 0
                || falcon_verify(sig, length, FALCON_SIG_COMPRESSED, public_key,
                    sizeof public_key, seed, sizeof seed, scratch, sizeof scratch))
                return 2;
            printf("%u,%s,%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 "\n",
                key, mode ? "expanded" : "dynamic", observed.calls, observed.min, observed.max,
                observed.equal, observed.above, observed.wide);
        }
    }
    return 0;
}
