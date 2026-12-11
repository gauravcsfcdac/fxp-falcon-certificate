/* Retry counts for deterministic research keys in the guarded signer. */
#define main baseline_benchmark_main
#include "sign_bench.c"
#undef main
#include "inner.h"
#include <inttypes.h>

static unsigned outer_rounds;
static unsigned leaf_calls;
static int width_trace;
static int center_trace;
static int tree_trace;
extern int research_expanded_admission(const fpr *, void *);
static unsigned center_draws;
static uint64_t nonreal_diagonals;

void research_nonreal_diagonal(void)
{
    ++nonreal_diagonals;
}

void research_width_stage(char stage, __uint128_t input, __uint128_t output)
{
    if (width_trace)
        printf("%c,%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 "\n", stage,
            (uint64_t)(input >> 64), (uint64_t)input,
            (uint64_t)(output >> 64), (uint64_t)output);
}

void research_outer_round(void)
{
    ++outer_rounds;
}

void research_leaf_call(__uint128_t width)
{
    ++leaf_calls;
    if (width_trace)
        printf("W,%" PRIu64 ",%" PRIu64 "\n", (uint64_t)(width >> 64), (uint64_t)width);
}

void research_center_value(__uint128_t mu, __uint128_t width, int result)
{
    if (center_trace) {
        ++center_draws;
        printf("C,%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%d\n",
            (uint64_t)(mu >> 64), (uint64_t)mu, (uint64_t)width, result);
    }
}

void research_target(const uint16_t *hashed)
{
    if (center_trace) {
        fputs("H", stdout);
        for (unsigned i = 0; i < 512; ++i)
            printf(",%u", hashed[i]);
        putchar('\n');
    }
}

void research_signature_parts(const int16_t *left, const int16_t *right,
    uint32_t left_norm)
{
    if (center_trace && center_draws == 1024) {
        center_draws = 0;
        printf("S,%" PRIu32, left_norm);
        for (unsigned i = 0; i < 512; ++i)
            printf(",%d,%d", left[i], right[i]);
        putchar('\n');
    }
}

static int emit_key_polynomials(unsigned key)
{
    int8_t f[512], g[512];
    size_t used = Zf(trim_i8_decode)(f, LOGN, Zf(max_fg_bits)[LOGN],
        private_key + 1, sizeof private_key - 1);
    if (!used || !Zf(trim_i8_decode)(g, LOGN, Zf(max_fg_bits)[LOGN],
            private_key + 1 + used, sizeof private_key - 1 - used))
        return 0;
    if (center_trace || tree_trace) {
        size_t next = Zf(trim_i8_decode)(g, LOGN, Zf(max_fg_bits)[LOGN],
            private_key + 1 + used, sizeof private_key - 1 - used);
        int8_t F[512], G[512];
        size_t offset = 1 + used + next;
        if (!next || !Zf(trim_i8_decode)(F, LOGN, Zf(max_FG_bits)[LOGN],
                private_key + offset, sizeof private_key - offset)
            || !Zf(complete_private)(G, f, g, F, LOGN, scratch))
            return 0;
        printf("B,%u", key);
        for (unsigned i = 0; i < 512; ++i)
            printf(",%d,%d,%d,%d", f[i], g[i], F[i], G[i]);
        putchar('\n');
        return 1;
    }
    printf("K,%u", key);
    for (unsigned i = 0; i < 512; ++i)
        printf(",%d,%d", f[i], g[i]);
    putchar('\n');
    return 1;
}

static void emit_expanded_tree(void)
{
    uintptr_t aligned = ((uintptr_t)(expanded + 1) + 15) & ~(uintptr_t)15;
    const fpr *basis = (const fpr *)aligned;
    const fpr *tree = basis + 4 * 512;
    for (unsigned i = 0; i < 4 * 512; ++i)
        printf("P,%" PRIu64 ",%" PRIu64 "\n",
            (uint64_t)(basis[i].v >> 64), (uint64_t)basis[i].v);
    const unsigned count = 512 + 9 * 256;
    for (unsigned i = 0; i < count; ++i)
        printf("T,%" PRIu64 ",%" PRIu64 "\n",
            (uint64_t)(tree[i].v >> 64), (uint64_t)tree[i].v);
}

int main(int argc, char **argv)
{
    enum { KEYS = 128, MESSAGES = 8 };
    unsigned tree_keys = 4, first_key = 0, center_keys = 4, center_targets = 1;
    int expanded_only = (argc >= 3 && argc <= 5) && !strcmp(argv[1], "centers-expanded");
    int fresh = argc >= 2 && !strcmp(argv[1], "fresh-tree");
    if (argc == 2 && !strcmp(argv[1], "widths"))
        width_trace = 1;
    else if (argc == 2 && !strcmp(argv[1], "centers"))
        center_trace = 1;
    else if (expanded_only) {
        char *end;
        unsigned long count = strtoul(argv[2], &end, 10);
        if (*end || !count || count > 128)
            return 3;
        center_trace = 1;
        center_keys = (unsigned)count;
        if (argc >= 4) {
            unsigned long targets = strtoul(argv[3], &end, 10);
            if (*end || !targets || targets > 256)
                return 3;
            center_targets = (unsigned)targets;
        }
        if (argc == 5) {
            unsigned long offset = strtoul(argv[4], &end, 10);
            if (*end || offset > 128 - center_keys)
                return 3;
            first_key = (unsigned)offset;
        }
    }
    else if (fresh || ((argc == 2 || argc == 3) && !strcmp(argv[1], "tree"))) {
        tree_trace = 1;
        if (fresh && argc != 4)
            return 3;
        if (argc >= 3) {
            char *end;
            unsigned long count = strtoul(argv[2], &end, 10);
            if (*end || !count || count > 128)
                return 3;
            tree_keys = (unsigned)count;
        }
        if (fresh) {
            char *end;
            unsigned long offset = strtoul(argv[3], &end, 10);
            if (*end || offset > 1000000)
                return 3;
            first_key = (unsigned)offset;
        }
    }
    else if (argc != 1)
        return 3;
    if (!width_trace && !center_trace && !tree_trace)
        puts("key,message,mode,format,outer_rounds,fft_traversals,leaf_calls,signature_bytes");
    unsigned count = width_trace ? 12 : center_trace ? center_keys : tree_trace ? tree_keys : KEYS;
    for (unsigned key = first_key; key < first_key + count; ++key) {
        const uint8_t seed[] = {'Q', '6', '4', 'L', key};
        shake256_context rng;
        if (fresh) {
            if (shake256_init_prng_from_system(&rng))
                return 1;
        } else {
            shake256_init_prng_from_seed(&rng, seed, sizeof seed);
        }
        int rc = falcon_keygen_make(&rng, LOGN, private_key, sizeof private_key,
            public_key, sizeof public_key, scratch, sizeof scratch);
        if (rc)
            return 1;
        if (!fresh && (width_trace || center_trace || tree_trace) && !emit_key_polynomials(key))
            return 1;
        rc = falcon_expand_privkey(expanded, sizeof expanded, private_key,
            sizeof private_key, scratch, sizeof scratch);
        if (rc)
            return 1;
        if (fresh) {
            const fpr *basis = (const fpr *)(((uintptr_t)(expanded + 1) + 15) & ~(uintptr_t)15);
            void *work = (void *)(((uintptr_t)scratch + 15) & ~(uintptr_t)15);
            if (!research_expanded_admission(basis, work)) {
                printf("R,%u\n", key);
                continue;
            }
            if (!emit_key_polynomials(key))
                return 1;
        }
        if (tree_trace) {
            emit_expanded_tree();
            continue;
        }
        for (unsigned mode = expanded_only ? 1 : 0; mode < 2; ++mode) {
            for (unsigned format = 0; format < ((width_trace || center_trace) ? 1u : 2u); ++format) {
                int type = format ? FALCON_SIG_PADDED : FALCON_SIG_COMPRESSED;
                for (unsigned trial = 0; trial < (center_trace ? center_targets : width_trace ? 1u : MESSAGES); ++trial) {
                    const uint8_t message[] = {'R', 'T', key, trial};
                    uint8_t sig[FALCON_SIG_COMPRESSED_MAXSIZE(LOGN)];
                    size_t len = sizeof sig;
                    outer_rounds = leaf_calls = center_draws = 0;
                    if (width_trace || center_trace)
                        printf("M,%u\n", mode);
                    if (mode == 0) {
                        rc = falcon_sign_dyn(&rng, sig, &len, type, private_key,
                            sizeof private_key, message, sizeof message, scratch, sizeof scratch);
                    } else {
                        rc = falcon_sign_tree(&rng, sig, &len, type, expanded,
                            message, sizeof message, scratch, sizeof scratch);
                    }
                    unsigned traversals = leaf_calls / 1024;
                    if (expanded_only && rc == FALCON_ERR_FORMAT && !outer_rounds && !leaf_calls) {
                        printf("R,%u\n", key);
                        continue;
                    }
                    if (rc || !outer_rounds || leaf_calls % 1024 || traversals < outer_rounds
                        || falcon_verify(sig, len, type, public_key, sizeof public_key,
                            message, sizeof message, scratch, sizeof scratch)) {
                        fprintf(stderr, "Key %u mode %u: status %d, outer rounds %u, leaf calls %u\n",
                            key, mode, rc, outer_rounds, leaf_calls);
                        return 2;
                    }
                    if (!width_trace && !center_trace && !tree_trace)
                        printf("%u,%u,%s,%s,%u,%u,%u,%zu\n", key, trial,
                            mode ? "expanded" : "dynamic", format ? "padded" : "compressed",
                            outer_rounds, traversals, leaf_calls, len);
                }
            }
        }
    }
    if (width_trace)
        printf("X,%" PRIu64 "\n", nonreal_diagonals);
    return 0;
}
