#include "capped_bench.c"
#include <assert.h>

int main(void)
{
    enum { KEYS = 4, REQUESTS = 64 };
    for (unsigned key = 0; key < KEYS; ++key) {
        const uint8_t seed[] = {'Q', '6', '4', 'L', key};
        shake256_context key_rng;
        shake256_init_prng_from_seed(&key_rng, seed, sizeof seed);
        assert(falcon_keygen_make(&key_rng, LOGN, private_key, sizeof private_key,
            public_key, sizeof public_key, scratch, sizeof scratch) == 0);
        assert(falcon_expand_privkey(expanded, sizeof expanded, private_key,
            sizeof private_key, scratch, sizeof scratch) == 0);
        for (unsigned trial = 0; trial <= REQUESTS; ++trial) {
            const uint8_t message[] = {'M', key, trial};
            const uint8_t randomness[] = {'R', key, trial};
            uint8_t sig[FALCON_SIG_COMPRESSED_MAXSIZE(LOGN)];
            size_t len = sizeof sig;
            shake256_context rng;
            shake256_init_prng_from_seed(&rng, randomness, sizeof randomness);
            unsigned cpu;
            traversals = 0;
            _mm_lfence();
            uint64_t start = __rdtscp(&cpu);
            _mm_lfence();
            int rc = falcon_sign_tree(&rng, sig, &len, FALCON_SIG_COMPRESSED,
                expanded, message, sizeof message, scratch, sizeof scratch);
            _mm_lfence();
            uint64_t elapsed = __rdtscp(&cpu) - start;
            _mm_lfence();
            assert(elapsed > 0);
            assert(rc == 0 && traversals >= 1 && traversals <= FXP_TRAVERSAL_CAP);
            assert(falcon_verify(sig, len, FALCON_SIG_COMPRESSED, public_key, sizeof public_key,
                message, sizeof message, scratch, sizeof scratch) == 0);
            if (trial != 0)
                printf("%u,%u,%" PRIu64 ",%u,%zu\n", key, trial, elapsed, traversals, len);
        }
    }
}
