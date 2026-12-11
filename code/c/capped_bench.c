/* Deterministic research keys and signing requests for the bounded signer. */
#define main baseline_benchmark_main
#include "sign_bench.c"
#undef main
#include <inttypes.h>
#include <string.h>
#include <x86intrin.h>

#ifndef FXP_TRAVERSAL_CAP
#define FXP_TRAVERSAL_CAP 1u
#endif

static unsigned traversals;

void research_traversal(void) { ++traversals; }
void research_outer_round(void) {}
void research_leaf_call(__uint128_t width) { (void)width; }
void research_width_stage(char stage, __uint128_t input, __uint128_t output)
{ (void)stage; (void)input; (void)output; }
void research_nonreal_diagonal(void) {}
void research_target(const uint16_t *target) { (void)target; }
void research_center_value(__uint128_t center, __uint128_t width, int result)
{ (void)center; (void)width; (void)result; }

void research_signature_parts(const int16_t *left, const int16_t *right, uint32_t norm)
{ (void)left; (void)right; (void)norm; }

#if !defined(FXP_CERTIFIED_TREE) && !defined(FXP_MATCHED_BENCH)
int main(void)
{
#if defined(FXP_FORCE_NORM_RETRY) || defined(FXP_FORCE_PADDING_RETRY)
    enum { KEYS = 4, MESSAGES = 2, FIRST_MODE = 0, FORMATS = 3 };
#elif defined(FXP_LARGE_RUN)
    enum { KEYS = 256, MESSAGES = 1024, FIRST_MODE = 1, FORMATS = 1 };
#else
    enum { KEYS = 128, MESSAGES = 8, FIRST_MODE = 0, FORMATS = 3 };
#endif
    puts("key,mode,format,trial,status,traversals,tsc_ticks");
    for (unsigned key = 0; key < KEYS; ++key) {
        const uint8_t seed[] = {'Q', '6', '4', 'L', key};
        shake256_context key_rng;
        shake256_init_prng_from_seed(&key_rng, seed, sizeof seed);
        if (falcon_keygen_make(&key_rng, LOGN, private_key, sizeof private_key,
                public_key, sizeof public_key, scratch, sizeof scratch)
            || falcon_expand_privkey(expanded, sizeof expanded, private_key,
                sizeof private_key, scratch, sizeof scratch))
            return 1;
        for (unsigned mode = FIRST_MODE; mode < 2; ++mode) {
            for (unsigned format = 0; format < FORMATS; ++format) {
                const int types[] = {FALCON_SIG_COMPRESSED, FALCON_SIG_PADDED, FALCON_SIG_CT};
                int type = types[format];
                for (unsigned trial = 0; trial < MESSAGES; ++trial) {
                    #ifdef FXP_LARGE_RUN
                    const uint8_t message[] = {'L', key, trial, trial >> 8};
                    const uint8_t sign_seed[] = {'L', 'S', key, mode, format, trial, trial >> 8};
#else
                    const uint8_t message[] = {'C', 'A', 'P', key, trial};
                    const uint8_t sign_seed[] = {'S', key, mode, format, trial};
#endif
                    shake256_context rng;
                    shake256_init_prng_from_seed(&rng, sign_seed, sizeof sign_seed);
                    uint8_t sig[FALCON_SIG_CT_SIZE(LOGN)];
                    memset(sig, 0xA5, sizeof sig);
                    size_t len = sizeof sig;
                    traversals = 0;
                    unsigned aux;
                    _mm_lfence();
                    uint64_t start = __rdtscp(&aux);
                    _mm_lfence();
                    int rc = mode ? falcon_sign_tree(&rng, sig, &len, type, expanded,
                        message, sizeof message, scratch, sizeof scratch)
                        : falcon_sign_dyn(&rng, sig, &len, type, private_key,
                        sizeof private_key, message, sizeof message, scratch, sizeof scratch);
                    uint64_t end = __rdtscp(&aux);
                    _mm_lfence();
                    if (traversals > FXP_TRAVERSAL_CAP)
                        return 2;
                    if (rc == 0) {
                        if (falcon_verify(sig, len, type, public_key, sizeof public_key,
                                message, sizeof message, scratch, sizeof scratch))
                            return 3;
                    } else {
                        if (rc != FALCON_ERR_INTERNAL || traversals != FXP_TRAVERSAL_CAP
                            || len != sizeof sig)
                            return 4;
                        for (size_t i = 0; i < len; ++i)
                            if (sig[i] != 0xA5)
                                return 5;
                    }
#ifdef FXP_FORCE_NORM_RETRY
                    if (rc == 0)
                        return 6;
#endif
#ifdef FXP_FORCE_PADDING_RETRY
                    if (format == 1 && rc == 0)
                        return 7;
#endif
                    printf("%u,%s,%u,%u,%d,%u,%" PRIu64 "\n", key,
                        mode ? "expanded" : "dynamic", format, trial, rc, traversals, end - start);
                }
            }
        }
    }
    return 0;
}
#endif
