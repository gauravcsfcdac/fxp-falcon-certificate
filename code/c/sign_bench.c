/* Baseline end-to-end test with a deterministic research-only key. */
#include <stdint.h>
#include <stdio.h>
#include <time.h>
#include "falcon.h"

enum { LOGN = 9, RUNS = 300 };
static uint8_t scratch[FALCON_TMPSIZE_KEYGEN(LOGN)];
static uint8_t public_key[FALCON_PUBKEY_SIZE(LOGN)];
static uint8_t private_key[FALCON_PRIVKEY_SIZE(LOGN)];
static uint8_t expanded[FALCON_EXPANDEDKEY_SIZE(LOGN)];

int main(void)
{
    shake256_context key_rng;
    static const char key_seed[] = "fixed-point Falcon host baseline test key";
    shake256_init_prng_from_seed(&key_rng, key_seed, sizeof key_seed);
    int rc = falcon_keygen_make(&key_rng, LOGN, private_key, sizeof private_key,
        public_key, sizeof public_key, scratch, sizeof scratch);
    if (!rc)
        rc = falcon_expand_privkey(expanded, sizeof expanded, private_key,
            sizeof private_key, scratch, sizeof scratch);
    if (rc) {
        fprintf(stderr, "Key generation or expansion error %d\n", rc);
        return 1;
    }
    fprintf(stderr, "keygen scratch=%zu, dynamic scratch=%zu, tree scratch=%zu, expanded key=%zu\n",
        sizeof scratch, (size_t)FALCON_TMPSIZE_SIGNDYN(LOGN),
        (size_t)FALCON_TMPSIZE_SIGNTREE(LOGN), sizeof expanded);
    puts("mode,trial,sign_ns,signature_bytes");
    int failed = 0;
    for (unsigned mode = 0; mode < 2; mode++) {
        shake256_context rng;
        static const char sign_seed[] = "fixed-point Falcon host baseline signing";
        shake256_init_prng_from_seed(&rng, sign_seed, sizeof sign_seed);
        for (unsigned i = 0; i < RUNS; i++) {
            uint8_t sig[FALCON_SIG_COMPRESSED_MAXSIZE(LOGN)];
            uint8_t message[] = {'F', 'X', 'P', i, i >> 8};
            size_t len = sizeof sig;
            struct timespec start, end;
            clock_gettime(CLOCK_MONOTONIC_RAW, &start);
            if (mode == 0) {
                rc = falcon_sign_dyn(&rng, sig, &len, FALCON_SIG_COMPRESSED,
                    private_key, sizeof private_key, message, sizeof message,
                    scratch, sizeof scratch);
            } else {
                rc = falcon_sign_tree(&rng, sig, &len, FALCON_SIG_COMPRESSED,
                    expanded, message, sizeof message, scratch, sizeof scratch);
            }
            clock_gettime(CLOCK_MONOTONIC_RAW, &end);
            if (!rc)
                rc = falcon_verify(sig, len, FALCON_SIG_COMPRESSED, public_key,
                    sizeof public_key, message, sizeof message, scratch, sizeof scratch);
            if (rc) {
                fprintf(stderr, "Mode %u trial %u returned %d\n", mode, i, rc);
                failed = 1;
                break;
            }
            long long ns = (end.tv_sec - start.tv_sec) * 1000000000LL
                + end.tv_nsec - start.tv_nsec;
            printf("%s,%u,%lld,%zu\n", mode ? "expanded" : "dynamic", i, ns, len);
        }
    }
    return failed;
}
