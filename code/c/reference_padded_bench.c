/* Matched public fixtures for unmodified Falcon signing implementations. */
#include <assert.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <x86intrin.h>
#include "falcon.h"
#ifdef FXP_REFERENCE_LOADED
#include "loaded_signer.h"
#endif
#ifdef FXP_REFERENCE_TAINT
#include "timecop/memcheck.h"
#endif

#ifdef FXP_REFERENCE_ATTEMPT_PROBE
/* Each executable links either the loaded or the reference attempt hook. */
static unsigned attempts;
void research_record_attempt(void)
{
    ++attempts;
}
#endif

#ifndef FXP_REFERENCE_KEYS
#define FXP_REFERENCE_KEYS 8
#endif
#ifndef FXP_REFERENCE_REQUESTS
#define FXP_REFERENCE_REQUESTS 32
#endif

enum { LOGN = 9, KEYS = FXP_REFERENCE_KEYS, REQUESTS = FXP_REFERENCE_REQUESTS, SIG_SIZE = FALCON_SIG_PADDED_SIZE(LOGN) };
_Static_assert(SIG_SIZE == 666, "comparison uses 666-byte padded signatures");

_Alignas(16) static uint8_t scratch[FALCON_TMPSIZE_KEYGEN(LOGN) + FALCON_TMPSIZE_EXPANDPRIV(LOGN)];
_Alignas(16) static uint8_t expanded[FALCON_EXPANDEDKEY_SIZE(LOGN)];
static uint8_t sk[FALCON_PRIVKEY_SIZE(LOGN)], pk[FALCON_PUBKEY_SIZE(LOGN)];

#ifdef FXP_REFERENCE_LOADED
#ifndef FXP_TIMING_SAMPLES
#define FXP_TIMING_SAMPLES 40000
#endif
static int timing_screen(int message_classes, unsigned shard, unsigned shard_count)
{
    enum { WARMUP = 512 };
    unsigned samples = FXP_TIMING_SAMPLES / shard_count
        + (shard < FXP_TIMING_SAMPLES % shard_count);
    fxp_loaded_key *handles[KEYS];
    uint8_t public_keys[KEYS][sizeof pk];
    shake256_context schedule;
    uint8_t schedule_seed[] = "public loaded timing schedule";
    schedule_seed[sizeof schedule_seed - 1] = (uint8_t)shard;
    shake256_init_prng_from_seed(&schedule, schedule_seed, sizeof schedule_seed);
    for (unsigned key = 0; key < KEYS; ++key) {
        assert(fread(sk, 1, sizeof sk, stdin) == sizeof sk);
        assert(fread(public_keys[key], 1, sizeof pk, stdin) == sizeof pk);
        assert(falcon_expand_privkey(expanded, sizeof expanded, sk, sizeof sk,
            scratch, sizeof scratch) == 0);
        assert(fxp_load_key(&handles[key], expanded, sizeof expanded, scratch, sizeof scratch) == 0);
    }
    puts("class,key,ticks");
    for (unsigned i = 0; i < WARMUP + samples; ++i) {
        uint8_t seed[32], sig[SIG_SIZE], selector;
        uint8_t msg[32];
        shake256_extract(&schedule, &selector, 1);
        shake256_extract(&schedule, seed, sizeof seed);
        shake256_extract(&schedule, msg, sizeof msg);
        unsigned group = selector & 1;
        unsigned key = 0;
        if (message_classes) {
            if (!group)
                memset(msg, 0, sizeof msg);
        } else if (group) {
            unsigned choice;
            do {
                shake256_extract(&schedule, &selector, 1);
                choice = selector & 3;
            } while (choice >= KEYS - 1);
            key = 1 + choice;
        }
        shake256_context rng;
        shake256_init_prng_from_seed(&rng, seed, sizeof seed);
        size_t len = sizeof sig;
        unsigned cpu_before, cpu_after;
        _mm_lfence();
        uint64_t start = __rdtscp(&cpu_before);
        _mm_lfence();
        int rc = fxp_sign_loaded(&rng, sig, &len, FALCON_SIG_PADDED, handles[key],
            msg, sizeof msg, scratch, sizeof scratch);
        _mm_lfence();
        uint64_t elapsed = __rdtscp(&cpu_after) - start;
        _mm_lfence();
        assert(cpu_before == cpu_after && rc == 0 && len == sizeof sig);
        assert(falcon_verify(sig, len, FALCON_SIG_PADDED, public_keys[key], sizeof pk,
            msg, sizeof msg, scratch, sizeof scratch) == 0);
        if (i >= WARMUP)
            printf("%u,%u,%" PRIu64 "\n", group, key, elapsed);
    }
    for (unsigned key = 0; key < KEYS; ++key)
        fxp_unload_key(handles[key]);
    return 0;
}
#endif

int main(int argc, char **argv)
{
    if (argc != 2 && argc != 4)
        return 2;
#ifdef FXP_REFERENCE_LOADED
    int message_classes = !strcmp(argv[1], "timing-message");
    if (message_classes || !strcmp(argv[1], "timing")) {
        unsigned long shard = 0, shard_count = 1;
        if (argc == 4) {
            char *tail;
            shard = strtoul(argv[2], &tail, 10);
            if (*argv[2] == '\0' || *tail != '\0')
                return 2;
            shard_count = strtoul(argv[3], &tail, 10);
            if (*argv[3] == '\0' || *tail != '\0'
                || shard >= shard_count || shard_count > 256 || shard_count > FXP_TIMING_SAMPLES)
                return 2;
        }
        return timing_screen(message_classes, (unsigned)shard, (unsigned)shard_count);
    }
#endif
    int generate = !strcmp(argv[1], "generate");
    int vectors = !strcmp(argv[1], "vectors");
    if (!generate && !vectors && strcmp(argv[1], "sign"))
        return 2;
    unsigned begin = 0, end = KEYS;
    if (argc == 4) {
        char *tail;
        unsigned long first = strtoul(argv[2], &tail, 10);
        if (*argv[2] == '\0' || *tail != '\0' || first >= KEYS)
            return 2;
        unsigned long limit = strtoul(argv[3], &tail, 10);
        if (*argv[3] == '\0' || *tail != '\0' || !vectors || limit <= first || limit > KEYS)
            return 2;
        begin = (unsigned)first;
        end = (unsigned)limit;
    }
    for (unsigned key = begin; key < end; ++key) {
        if (generate) {
            shake256_context rng;
#ifdef FXP_REFERENCE_LOADED
            const uint8_t seed[] = {'Q', '6', '4', 'L', key};
#else
            const uint8_t seed[] = {'P', 'A', 'D', key};
#endif
            shake256_init_prng_from_seed(&rng, seed, sizeof seed);
            assert(falcon_keygen_make(&rng, LOGN, sk, sizeof sk, pk, sizeof pk,
                scratch, sizeof scratch) == 0);
            assert(fwrite(sk, 1, sizeof sk, stdout) == sizeof sk);
            assert(fwrite(pk, 1, sizeof pk, stdout) == sizeof pk);
            continue;
        }
        assert(fread(sk, 1, sizeof sk, stdin) == sizeof sk);
        assert(fread(pk, 1, sizeof pk, stdin) == sizeof pk);
        assert(falcon_expand_privkey(expanded, sizeof expanded, sk, sizeof sk,
            scratch, sizeof scratch) == 0);
#ifdef FXP_REFERENCE_LOADED
        fxp_loaded_key *handle = NULL;
        assert(fxp_load_key(&handle, expanded, sizeof expanded, scratch, sizeof scratch) == 0);
#endif
#ifdef FXP_REFERENCE_TAINT
        /* The protected mapping contains only the expanded Q64 words. */
        VALGRIND_MAKE_MEM_UNDEFINED(handle, FALCON_EXPANDEDKEY_SIZE(LOGN) - 16);
#endif
        for (unsigned trial = vectors ? 1 : 0; trial <= REQUESTS; ++trial) {
            shake256_context rng;
#if FXP_REFERENCE_REQUESTS > 255
            const uint8_t seed[] = {'R', key, trial, trial >> 8, trial >> 16, trial >> 24};
            const uint8_t msg[] = {'M', key, trial, trial >> 8, trial >> 16, trial >> 24};
#else
            const uint8_t seed[] = {'R', key, trial};
            const uint8_t msg[] = {'M', key, trial};
#endif
            uint8_t sig[SIG_SIZE];
            size_t len = sizeof sig;
            shake256_init_prng_from_seed(&rng, seed, sizeof seed);
            unsigned cpu_before, cpu_after;
#ifdef FXP_REFERENCE_ATTEMPT_PROBE
            attempts = 0;
#endif
            _mm_lfence();
            uint64_t start = __rdtscp(&cpu_before);
            _mm_lfence();
#ifdef FXP_REFERENCE_LOADED
            int rc = fxp_sign_loaded(&rng, sig, &len, FALCON_SIG_PADDED, handle,
                msg, sizeof msg, scratch, sizeof scratch);
#ifdef FXP_REFERENCE_TAINT
            VALGRIND_MAKE_MEM_DEFINED(&rc, sizeof rc);
            VALGRIND_MAKE_MEM_DEFINED(&len, sizeof len);
            VALGRIND_MAKE_MEM_DEFINED(sig, sizeof sig);
#endif
#else
            int rc = falcon_sign_tree(&rng, sig, &len, FALCON_SIG_PADDED,
                expanded, msg, sizeof msg, scratch, sizeof scratch);
#endif
            _mm_lfence();
            uint64_t elapsed = __rdtscp(&cpu_after) - start;
            _mm_lfence();
            assert(vectors || (cpu_before == cpu_after && elapsed > 0));
            assert(rc == 0 && len == sizeof sig);
            assert(falcon_verify(sig, len, FALCON_SIG_PADDED, pk, sizeof pk,
                msg, sizeof msg, scratch, sizeof scratch) == 0);
            if (vectors) {
#ifdef FXP_REFERENCE_ATTEMPT_PROBE
                assert(attempts > 0);
                assert(putchar(attempts == 1) != EOF);
#endif
                assert(fwrite(sig, 1, len, stdout) == len);
            }
            else if (trial)
                printf("%u,%u,%" PRIu64 ",%zu\n", key, trial, elapsed, len);
        }
#ifdef FXP_REFERENCE_LOADED
        fxp_unload_key(handle);
#endif
    }
    return 0;
}
