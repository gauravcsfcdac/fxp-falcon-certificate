/* Test-only keys. The baseline and guarded binaries use identical streams. */
#define main baseline_benchmark_main
#include "sign_bench.c"
#undef main
#include "admission.h"
#include <inttypes.h>
#include <string.h>
#include <x86intrin.h>

enum { KEYS = 128 };

int main(void)
{
    if (leaf_width_allowed(FXP_LEAF_MIN - 1)
        || !leaf_width_allowed(FXP_LEAF_MIN)
        || !leaf_width_allowed(FXP_LEAF_MAX)
        || leaf_width_allowed((__uint128_t)FXP_LEAF_MAX + 1)
        || leaf_width_allowed((__uint128_t)1 << 64))
        return 3;

    puts("key,mode,status,sign_tsc_ticks,signature_bytes,checksum");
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
            memset(sig, 0xA5, sizeof sig);
            size_t len = sizeof sig;
            unsigned aux;
            _mm_lfence();
            uint64_t start = __rdtscp(&aux);
            _mm_lfence();
            if (mode == 0) {
                rc = falcon_sign_dyn(&rng, sig, &len, FALCON_SIG_COMPRESSED,
                    private_key, sizeof private_key, seed, sizeof seed, scratch, sizeof scratch);
            } else {
                rc = falcon_sign_tree(&rng, sig, &len, FALCON_SIG_COMPRESSED,
                    expanded, seed, sizeof seed, scratch, sizeof scratch);
            }
            uint64_t end = __rdtscp(&aux);
            _mm_lfence();
            uint64_t hash = 0;
            if (!rc) {
                if (falcon_verify(sig, len, FALCON_SIG_COMPRESSED, public_key,
                    sizeof public_key, seed, sizeof seed, scratch, sizeof scratch))
                    return 2;
                for (size_t i = 0; i < len; i++)
                    hash = hash * 257 + sig[i];
            } else {
                if (rc != FALCON_ERR_FORMAT || len != sizeof sig)
                    return 2;
                for (size_t i = 0; i < len; i++)
                    if (sig[i] != 0xA5)
                        return 2;
                len = 0;
            }
            printf("%u,%s,%d,%" PRIu64 ",%zu,%" PRIu64 "\n",
                key, mode ? "expanded" : "dynamic", rc, end - start, len, hash);
        }
    }
    return 0;
}
