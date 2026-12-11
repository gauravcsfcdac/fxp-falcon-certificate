#include "capped_bench.c"
#include "loaded_signer.h"
#include "inner.h"
#include "center_admission.h"
#include <assert.h>
#include <signal.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

static uint64_t ticks(unsigned *cpu)
{
    _mm_lfence();
    uint64_t now = __rdtscp(cpu);
    _mm_lfence();
    return now;
}

static void assert_read_only(const fxp_loaded_key *key)
{
    pid_t child = fork();
    assert(child >= 0);
    if (child == 0) {
        const struct rlimit limit = {0, 0};
        if (setrlimit(RLIMIT_CORE, &limit) != 0)
            _exit(2);
        *(volatile unsigned char *)key ^= 1;
        _exit(3);
    }
    int status;
    assert(waitpid(child, &status, 0) == child);
    assert(WIFSIGNALED(status) && WTERMSIG(status) == SIGSEGV);
}

extern int research_expanded_admission(const fpr *, void *);

int main(int argc, char **argv)
{
    assert(argc == 2);
    FILE *costs = fopen(argv[1], "w");
    assert(costs != NULL);
    fputs("key,trial,digest_ticks,width_preflight_ticks\n", costs);
    enum { CAPACITY = FALCON_SIG_PADDED_SIZE(LOGN), REQUESTS = 384 };
    puts("key,trial,load_ticks,request_validation_ticks,loaded_ticks");
    for (unsigned k = 0; k < 4; ++k) {
        const uint8_t key_seed[] = {'Q', '6', '4', 'L', k};
        shake256_context rng;
        shake256_init_prng_from_seed(&rng, key_seed, sizeof key_seed);
        assert(falcon_keygen_make(&rng, LOGN, private_key, sizeof private_key,
            public_key, sizeof public_key, scratch, sizeof scratch) == 0);
        assert(falcon_expand_privkey(expanded, sizeof expanded, private_key,
            sizeof private_key, scratch, sizeof scratch) == 0);
        fxp_loaded_key *key = NULL;
        unsigned cpu_before, cpu_after;
        uint64_t start = ticks(&cpu_before);
        assert(fxp_load_key(&key, expanded, sizeof expanded, scratch, sizeof scratch) == 0);
        uint64_t load_ticks = ticks(&cpu_after) - start;
        assert(cpu_before == cpu_after && key != NULL);
        assert_read_only(key);
        uint8_t *basis = (uint8_t *)(((uintptr_t)(expanded + 1) + 15) & ~(uintptr_t)15);
        basis[0] ^= 1;
        fxp_loaded_key *rejected = NULL;
        assert(fxp_load_key(&rejected, expanded, sizeof expanded, scratch, sizeof scratch)
            == FALCON_ERR_FORMAT && rejected == NULL);
        uint8_t sig[2][CAPACITY];
        size_t len = CAPACITY;
        assert(fxp_sign_loaded(&rng, sig[0], &len, FALCON_SIG_PADDED, key,
            key_seed, sizeof key_seed, scratch, sizeof scratch) == 0);
        assert(falcon_verify(sig[0], len, FALCON_SIG_PADDED, public_key, sizeof public_key,
            key_seed, sizeof key_seed, scratch, sizeof scratch) == 0);
        basis[0] ^= 1;
        for (unsigned j = 0; j <= REQUESTS; ++j) {
            const uint8_t msg[] = {'L', k, j >> 8, j};
            const uint8_t seed[] = {'R', k, j >> 8, j};
            uint64_t elapsed[2];
            for (unsigned i = 0; i < 2; ++i) {
                unsigned mode = (i + j) % 2;
                shake256_init_prng_from_seed(&rng, seed, sizeof seed);
                len = CAPACITY;
                start = ticks(&cpu_before);
                int status = mode ? fxp_sign_loaded(&rng, sig[mode], &len,
                    FALCON_SIG_PADDED, key, msg, sizeof msg, scratch, sizeof scratch)
                    : falcon_sign_tree(&rng, sig[mode], &len, FALCON_SIG_PADDED,
                        expanded, msg, sizeof msg, scratch, sizeof scratch);
                elapsed[mode] = ticks(&cpu_after) - start;
                assert(cpu_before == cpu_after && status == 0 && len == CAPACITY);
            }
            assert(memcmp(sig[0], sig[1], CAPACITY) == 0);
            assert(falcon_verify(sig[0], CAPACITY, FALCON_SIG_PADDED, public_key, sizeof public_key,
                msg, sizeof msg, scratch, sizeof scratch) == 0);
            if (j)
                printf("%u,%u,%" PRIu64 ",%" PRIu64 ",%" PRIu64 "\n", k, j,
                    load_ticks, elapsed[0], elapsed[1]);
        }
        void *work = (void *)(((uintptr_t)scratch + 15) & ~(uintptr_t)15);
        for (unsigned i = 0; i < 64; ++i) {
            start = ticks(&cpu_before);
            assert(center_certificate_matches((const fpr *)basis));
            uint64_t digest_ticks = ticks(&cpu_after) - start;
            assert(cpu_before == cpu_after);
            start = ticks(&cpu_before);
            assert(research_expanded_admission((const fpr *)basis, work));
            uint64_t width_ticks = ticks(&cpu_after) - start;
            assert(cpu_before == cpu_after);
            fprintf(costs, "%u,%u,%" PRIu64 ",%" PRIu64 "\n", k, i, digest_ticks, width_ticks);
        }
        fxp_unload_key(key);
    }
    assert(fclose(costs) == 0);
}
