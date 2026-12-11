/* Research sampler only. Including sign.c lets the upstream comparator call
 * the original static BerExp and use the same proposal and PRNG. */
#include <inttypes.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include "sign.c"
#include "binary_kernel.h"

enum method { BASE, REJECT, EXPANDED, HORNER, BINARY, SEGMENTED, THRESHOLD, DESCENT };
struct variant {
    const char *name;
    enum method method;
    unsigned bits, degree;
};

static const struct variant variants[] = {
    {"base", BASE, 0, 0}, {"reject64", REJECT, 0, 0},
    {"expanded", EXPANDED, 0, 0}, {"horner", HORNER, 0, 0},
    {"binary32d8", BINARY, 32, 8}, {"binary48d12", BINARY, 48, 12},
    {"binary56d16", BINARY, 56, 16}, {"segmented56", SEGMENTED, 56, 6},
    {"threshold16", THRESHOLD, 16, 0}, {"threshold32", THRESHOLD, 32, 0},
    {"threshold56", THRESHOLD, 56, 0},
    {"descent56", DESCENT, 56, 0},
};

struct prepared {
    fpr r, a, c;
    uint64_t quadratic, linear[2], constant[2], offset;
};

static struct prepared prepare(fpr r, fpr isigma, const struct variant *v)
{
    struct prepared p = {
        .r = r, .a = fpr_half(fpr_sqr(isigma)),
        .c = fpr_mul(isigma, fpr_sigma_min[9]),
    };
    if (v->method < EXPANDED)
        return p;

    fpr a = p.a, d = fpr_inv_2sqrsigma0;
    if (v->method >= BINARY) {
        if (p.c.v > fpr_one.v)
            p.c = fpr_one;
        a = fpr_mul(a, fpr_inv_log2);
        d = fpr_mul(d, fpr_inv_log2);
    }
    unsigned bits = v->bits ? v->bits : 56;
    unsigned shift = 64 - bits;
    p.quadratic = a.v > d.v ? (uint64_t)((a.v - d.v) >> shift) : 0;
    for (unsigned b = 0; b < 2; b++) {
        fpr t = b ? fpr_sub(fpr_one, r) : r;
        fpr at = fpr_mul(a, t);
        p.linear[b] = (uint64_t)(fpr_double(at).v >> shift);
        p.constant[b] = (uint64_t)(fpr_mul(at, t).v >> shift);
    }
    if (v->method >= THRESHOLD) {
        long double c = ldexpl((long double)p.c.v, -64);
        p.offset = c >= 1 ? 0 : (uint64_t)ldexpl(-log2l(c), (int)bits);
    }
    return p;
}

static uint64_t exponent(const struct prepared *p, enum method m,
    unsigned j, unsigned b)
{
    if (m == HORNER)
        return (p->quadratic * j + p->linear[b]) * j + p->constant[b];
    return p->quadratic * (j * j) + p->linear[b] * j + p->constant[b];
}

static int lazy_compare(prng *rng, uint64_t cutoff, uint64_t *bytes)
{
    for (unsigned i = 64; i > 0;) {
        i -= 8;
        unsigned u = prng_get_u8(rng), t = (uint8_t)(cutoff >> i);
        ++*bytes;
        if (u != t)
            return u < t;
    }
    return 0;
}

static uint64_t threshold_value(prng *rng, unsigned bits, uint64_t *bytes)
{
    uint64_t word = prng_get_u64(rng);
    uint64_t h = word ? (unsigned)__builtin_clzll(word) : 64;
    uint64_t r = 0;
    *bytes += 8 * (bits + 1);
    for (unsigned i = 0; i < bits; i++)
        r = (r << 1) | (prng_get_u64(rng) < biased[i]);
    return (h << bits) | r;
}

/* Finite-grid adaptation of Sun et al., Algorithm 2. The parity
 * test uses strict descending draws, with early exits for timing research. */
static int descent_compare(prng *rng, unsigned bits, uint64_t k,
    uint64_t *bytes)
{
    unsigned integral = (unsigned)(k >> bits);
    if (integral > 64)
        return 0;
    if (integral) {
        uint64_t word = prng_get_u64(rng);
        *bytes += 8;
        if (word >> (64 - integral))
            return 0;
    }
    uint64_t fraction = k & ((UINT64_C(1) << bits) - 1);
    uint64_t limit = mul63(fraction << (63 - bits), UINT64_C(0x58b90bfbe8e7bcd5)) << 1;
    for (unsigned i = 0; i <= 32; i++) {
        uint64_t u = prng_get_u64(rng);
        *bytes += 8;
        if (u >= limit)
            return !(i & 1);
        limit = u;
    }
    return 0;
}

static uint64_t cutoff(const struct prepared *p, const struct variant *v,
    unsigned j, unsigned b)
{
    if (v->method == SEGMENTED) {
        uint64_t y = exponent(p, v->method, j, b);
        unsigned k = (unsigned)(y >> 56);
        if (k >= 64)
            return 0;
        unsigned segment = (y >> 51) & 31;
        uint64_t local = (y & ((UINT64_C(1) << 51) - 1)) << 7;
        /* Indexed access is part of this research comparator's cost. */
        const uint64_t *coeff = segmented[segment];
        uint64_t h = coeff[6];
        for (unsigned i = 6; i > 0; i--)
            h = coeff[i - 1] - mul63(local, h);
        uint64_t u = mul63((uint64_t)(p->c.v >> 1), h);
        return ((u << 2) - (u != 0)) >> k;
    }
    if (v->method == BINARY)
        return binary_cutoff(exponent(p, v->method, j, b), v->bits, v->degree,
            (uint64_t)(p->c.v >> 1));

    fpr x;
    if (v->method >= EXPANDED) {
        x.v = (uint128_t)exponent(p, v->method, j, b) << 8;
    } else {
        int z = (int)b + ((int)b * 2 - 1) * (int)j;
        x = fpr_sub(fpr_mul(fpr_sqr(fpr_sub(fpr_of(z), p->r)), p->a),
            fpr_mul(fpr_of(j * j), fpr_inv_2sqrsigma0));
    }

    /* Account for bytes in the caller. A warm-up check compares this cutoff
     * path with the original sampler's observed stream and results. */
    int k = (int)fpr_trunc(fpr_mul(x, fpr_inv_log2));
    if (v->method == REJECT && k >= 64)
        return 0;
    fpr r = fpr_sub(x, fpr_mul(fpr_of(k), fpr_log2));
    return ((fpr_expm_p63(r, p->c) << 1) - 1) >> (k < 63 ? k : 63);
}

static int attempt(const struct prepared *p, const struct variant *v, prng *rng,
    unsigned j, unsigned b, uint64_t *bytes)
{
    if (v->method == DESCENT)
        return descent_compare(rng, v->bits, exponent(p, v->method, j, b) + p->offset, bytes);
    if (v->method == THRESHOLD)
        return threshold_value(rng, v->bits, bytes)
            >= exponent(p, v->method, j, b) + p->offset;
    uint64_t limit = cutoff(p, v, j, b);
    if (v->method == REJECT && !limit)
        return 0;
    return lazy_compare(rng, limit, bytes);
}

static void seed_prng(prng *rng, unsigned seed)
{
    inner_shake256_context shake;
    inner_shake256_init(&shake);
    uint8_t encoded[4] = {seed, seed >> 8, seed >> 16, seed >> 24};
    inner_shake256_inject(&shake, encoded, sizeof(encoded));
    inner_shake256_flip(&shake);
    Zf(prng_init)(rng, &shake);
}

static fpr from_real(long double x)
{
    return (fpr){ (uint128_t)ldexpl(x, 64) };
}

static double elapsed(struct timespec start, struct timespec end)
{
    return (end.tv_sec - start.tv_sec) * 1e9 + end.tv_nsec - start.tv_nsec;
}

static void endpoint(void)
{
    const fpr u = { UINT64_C(14435950560918633889) };
    const struct prepared p = prepare(fpr_of(0), u, &variants[0]);
    printf("ccs_high=%" PRIu64 " ccs_low=%" PRIu64 " cutoff=%" PRIu64 "\n",
        (uint64_t)(p.c.v >> 64), (uint64_t)p.c.v, cutoff(&p, &variants[0], 1, 0));
}

static int isolated(void)
{
    enum { SIZE = 100000, REPS = 21 };
    static struct { uint8_t j, b, center, width; } proposals[SIZE];
    fpr centers[64], widths[64];
    uint32_t state = 229;
    for (unsigned i = 0; i < 64; i++) {
        centers[i] = from_real(i / 64.0L);
        widths[i] = from_real(1 / (1.278L + 0.5425L * i / 63));
    }
    for (unsigned i = 0; i < SIZE; i++) {
        state = state * UINT32_C(1664525) + UINT32_C(1013904223);
        proposals[i].j = (state >> 24) % 19;
        proposals[i].b = (state >> 23) & 1;
        proposals[i].center = (state >> 17) & 63;
        proposals[i].width = (state >> 11) & 63;
    }

    puts("variant,phase,rep,iterations,ns,checksum");
    for (unsigned rep = 0; rep <= REPS; rep++) {
        for (unsigned v = 0; v < sizeof(variants) / sizeof(variants[0]); v++) {
            const struct variant *variant = &variants[v];
            struct prepared p[64];
            uint64_t check = 0;
            struct timespec start, middle, end;
            clock_gettime(CLOCK_MONOTONIC_RAW, &start);
            for (unsigned i = 0; i < SIZE; i++) {
                struct prepared item = prepare(centers[proposals[i].center],
                    widths[proposals[i].width], variant);
                check += (uint64_t)item.a.v + item.quadratic + item.linear[0]
                    + item.linear[1] + item.constant[0] + item.constant[1] + item.offset
                    + (uint64_t)item.c.v;
            }
            clock_gettime(CLOCK_MONOTONIC_RAW, &middle);
            if (rep)
                printf("%s,prep,%u,%d,%.0f,%" PRIu64 "\n", variant->name, rep,
                    SIZE, elapsed(start, middle), check);
            for (unsigned i = 0; i < 64; i++)
                p[i] = prepare(centers[i], widths[i], variant);
            check = 0;
            clock_gettime(CLOCK_MONOTONIC_RAW, &start);
            for (unsigned i = 0; i < SIZE; i++) {
                unsigned j = proposals[i].j, b = proposals[i].b;
                if (variant->method >= THRESHOLD) {
                    const struct prepared *item = &p[proposals[i].center];
                    check += exponent(item, variant->method, j, b) + item->offset;
                } else {
                    check += cutoff(&p[proposals[i].center], variant, j, b);
                }
            }
            clock_gettime(CLOCK_MONOTONIC_RAW, &end);
            if (rep)
                printf("%s,cutoff_or_threshold_argument,%u,%d,%.0f,%" PRIu64 "\n",
                    variant->name, rep, SIZE, elapsed(start, end), check);
        }
    }
    return 0;
}

int main(int argc, char **argv)
{
    if (argc == 2 && strcmp(argv[1], "--endpoint") == 0) {
        endpoint();
        return 0;
    }
    if (argc == 2 && strcmp(argv[1], "--isolated") == 0)
        return isolated();
    unsigned count = argc > 1 ? (unsigned)strtoul(argv[1], NULL, 10) : 100000;
    unsigned reps = argc > 2 ? (unsigned)strtoul(argv[2], NULL, 10) : 21;
    const unsigned n = sizeof(variants) / sizeof(variants[0]);
    if (!count || !reps)
        return 2;

    puts("variant,stratum,rep,samples,attempts,rng_bytes,ns,checksum,mean,variance");
    for (unsigned rep = 0; rep <= reps; rep++) {
        unsigned order[sizeof(variants) / sizeof(variants[0])];
        uint32_t shuffle = rep + 1;
        for (unsigned i = 0; i < n; i++)
            order[i] = i;
        for (unsigned i = n - 1; i > 0; i--) {
            shuffle = shuffle * UINT32_C(1664525) + UINT32_C(1013904223);
            unsigned j = shuffle % (i + 1), temp = order[i];
            order[i] = order[j];
            order[j] = temp;
        }
        for (unsigned index = 0; index < n; index++) {
            const struct variant *v = &variants[order[index]];
            for (unsigned stratum = 0; stratum < 4; stratum++) {
                prng rng;
                seed_prng(&rng, rep * 4 + stratum);
                prng control = rng;
                uint64_t trials = 0, bytes = 0, square_sum = 0;
                int64_t sum = 0;
                /* Stay inside the lower endpoint; --endpoint records the
                 * exact ccs=1 behavior separately. */
                long double min = 1.277833696912833586L + 0x1p-40L;
                fpr widths[33], centers[257];
                for (unsigned i = 0; i < 33; i++)
                    widths[i] = from_real(1 / (min + (1.8205L - 0x1p-40L - min) * i / 32));
                for (unsigned i = 0; i < 257; i++)
                    centers[i] = from_real(i / 257.0L);
                if (rep == 0 && v->method == BASE) {
                    for (unsigned i = 0; i < 1000; i++) {
                        struct prepared p = prepare(centers[i % 257], widths[i % 33], v);
                        int z;
                        do {
                            unsigned j = Zf(gaussian0_sampler)(&rng);
                            unsigned b = prng_get_u8(&rng) & 1;
                            z = (int)b + ((int)b * 2 - 1) * (int)j;
                            if (attempt(&p, v, &rng, j, b, &bytes))
                                break;
                        } while (1);
                        sampler_context ctx = {.p = control, .sigma_min = fpr_sigma_min[9]};
                        if (Zf(sampler)(&ctx, centers[i % 257], widths[i % 33]) != z
                            || ctx.p.ptr != rng.ptr)
                            return 3;
                        control = ctx.p;
                    }
                    seed_prng(&rng, stratum);
                    bytes = 0;
                }
                struct timespec start, end;
                clock_gettime(CLOCK_MONOTONIC_RAW, &start);
                for (unsigned i = 0; i < count; i++) {
                    unsigned w = stratum < 3 ? stratum * 16 : i % 33;
                    unsigned r = stratum < 3 ? stratum * 128 : i % 257;
                    struct prepared p = prepare(centers[r], widths[w], v);
                    unsigned j, b;
                    do {
                        j = Zf(gaussian0_sampler)(&rng);
                        b = prng_get_u8(&rng) & 1;
                        ++trials;
                    } while (!attempt(&p, v, &rng, j, b, &bytes));
                    int z = (int)b + ((int)b * 2 - 1) * (int)j;
                    sum += z;
                    square_sum += (unsigned)(z * z);
                }
                clock_gettime(CLOCK_MONOTONIC_RAW, &end);
                double mean = (double)sum / count;
                if (rep)
                    printf("%s,%u,%u,%u,%" PRIu64 ",%" PRIu64 ",%.0f,%" PRId64 ",%.8f,%.8f\n",
                        v->name, stratum, rep, count, trials, bytes + 10 * trials,
                        elapsed(start, end), sum, mean, (double)square_sum / count - mean * mean);
            }
        }
    }
    return 0;
}
