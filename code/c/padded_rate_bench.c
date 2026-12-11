#include "capped_bench.c"
#include <assert.h>

static unsigned encoding_rejections;
void research_padded_rejection(void) { ++encoding_rejections; }

int main(void)
{
    enum { KEYS = 4, REQUESTS = 2048, SIZE = FALCON_SIG_PADDED_SIZE(LOGN) };
    puts("key,trial,attempts,encoding_rejections");
    for (unsigned key = 0; key < KEYS; ++key) {
        shake256_context rng;
        const uint8_t seed[] = {'Q', '6', '4', 'L', key};
        shake256_init_prng_from_seed(&rng, seed, sizeof seed);
        assert(falcon_keygen_make(&rng, LOGN, private_key, sizeof private_key,
            public_key, sizeof public_key, scratch, sizeof scratch) == 0);
        assert(falcon_expand_privkey(expanded, sizeof expanded, private_key, sizeof private_key,
            scratch, sizeof scratch) == 0);
        for (unsigned trial = 0; trial < REQUESTS; ++trial) {
            const uint8_t message[] = {'P', key, trial >> 8, trial};
            const uint8_t randomness[] = {'R', key, trial >> 8, trial};
            uint8_t sig[SIZE];
            size_t len = sizeof sig;
            shake256_init_prng_from_seed(&rng, randomness, sizeof randomness);
            traversals = encoding_rejections = 0;
            assert(falcon_sign_tree(&rng, sig, &len, FALCON_SIG_PADDED, expanded,
                message, sizeof message, scratch, sizeof scratch) == 0);
            assert(len == SIZE && traversals > encoding_rejections
                && traversals <= FXP_TRAVERSAL_CAP);
            assert(falcon_verify(sig, len, FALCON_SIG_PADDED, public_key, sizeof public_key,
                message, sizeof message, scratch, sizeof scratch) == 0);
            printf("%u,%u,%u,%u\n", key, trial, traversals, encoding_rejections);
        }
    }
}
