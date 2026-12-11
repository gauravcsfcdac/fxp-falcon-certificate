/* Export expanded words from the unmodified Braga key-expansion path. */
#define main reference_bench_main
#include "reference_padded_bench.c"
#undef main
#include "inner.h"

int main(int argc, char **argv)
{
    unsigned count = KEYS;
    int generate = argc == 3 && strcmp(argv[2], "generate") == 0;
    if (argc > 1) {
        char *end;
        unsigned long requested = strtoul(argv[1], &end, 10);
        if (argc > 3 || (argc == 3 && !generate) || *end != '\0'
            || requested == 0 || requested > UINT32_MAX)
            return 2;
        count = (unsigned)requested;
    }
    for (unsigned key = 0; key < count; ++key) {
        if (generate) {
            const uint8_t seed[] = {'C', 'O', 'H', '1',
                key & 255, (key >> 8) & 255, (key >> 16) & 255, key >> 24};
            shake256_context rng;
            shake256_init_prng_from_seed(&rng, seed, sizeof seed);
            assert(falcon_keygen_make(&rng, LOGN, sk, sizeof sk, pk, sizeof pk,
                scratch, sizeof scratch) == 0);
            assert(fwrite(sk, 1, sizeof sk, stdout) == sizeof sk);
            assert(fwrite(pk, 1, sizeof pk, stdout) == sizeof pk);
            continue;
        }
        int8_t f[512], g[512], F[512], G[512];
        assert(fread(sk, 1, sizeof sk, stdin) == sizeof sk);
        assert(fread(pk, 1, sizeof pk, stdin) == sizeof pk);
        size_t off = 1;
        int8_t *polynomials[] = {f, g, F};
        for (unsigned i = 0; i < 3; ++i) {
            unsigned bits = i < 2 ? Zf(max_fg_bits)[LOGN] : Zf(max_FG_bits)[LOGN];
            size_t used = Zf(trim_i8_decode)(polynomials[i], LOGN, bits,
                sk + off, sizeof sk - off);
            assert(used != 0);
            off += used;
        }
        assert(off == sizeof sk);
        assert(Zf(complete_private)(G, f, g, F, LOGN, scratch));
        assert(falcon_expand_privkey(expanded, sizeof expanded, sk, sizeof sk,
            scratch, sizeof scratch) == 0);

        printf("B,%u", key);
        for (unsigned i = 0; i < 512; ++i)
            printf(",%d,%d,%d,%d", f[i], g[i], F[i], G[i]);
        putchar('\n');

        const fpr *basis = (const fpr *)(((uintptr_t)(expanded + 1) + 15) & ~(uintptr_t)15);
        for (unsigned i = 0; i < 4864; ++i) {
            uint128_t word = basis[i].v;
            printf("%c,%" PRIu64 ",%" PRIu64 "\n", i < 2048 ? 'P' : 'T',
                (uint64_t)(word >> 64), (uint64_t)word);
        }
    }
}
