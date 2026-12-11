/* Synthetic timing groups and one-use batched threshold generation. */
#define main experiment_main
#include "experiment.c"
#undef main

static void timing_groups(void)
{
    enum { ATTEMPTS = 100000, REPS = 80 };
    static uint8_t proposals[ATTEMPTS];
    uint32_t seed = 907;
    for (unsigned i = 0; i < ATTEMPTS; i++) {
        seed = seed * UINT32_C(1664525) + UINT32_C(1013904223);
        proposals[i] = (seed >> 24) % 38;
    }
    puts("variant,group,rep,ns,checksum");
    for (unsigned v = 0; v < sizeof(variants) / sizeof(variants[0]); v++) {
        const struct variant *variant = &variants[v];
        if (variant->method >= THRESHOLD)
            continue;
        struct prepared p[2] = {
            prepare(from_real(0.125L), from_real(1 / 1.30L), variant),
            prepare(from_real(0.875L), from_real(1 / 1.75L), variant),
        };
        for (unsigned rep = 0; rep < REPS; rep++) {
            for (unsigned g = 0; g < 2; g++) {
                unsigned group = g ^ (rep & 1);
                uint64_t check = 0;
                struct timespec start, end;
                clock_gettime(CLOCK_MONOTONIC_RAW, &start);
                for (unsigned i = 0; i < ATTEMPTS; i++)
                    check += cutoff(&p[group], variant, proposals[i] >> 1, proposals[i] & 1);
                clock_gettime(CLOCK_MONOTONIC_RAW, &end);
                printf("%s,%u,%u,%.0f,%" PRIu64 "\n",
                    variant->name, group, rep, elapsed(start, end), check);
            }
        }
    }
}

static void batched_thresholds(void)
{
    enum { CAPACITY = 1024, BATCHES = 100, REPS = 21 };
    uint64_t buffer[CAPACITY], targets[CAPACITY];
    puts("bits,rep,thresholds,requested_bytes,peak_buffer_bytes,generate_ns,compare_ns,accepted");
    for (unsigned rep = 0; rep < REPS; rep++) {
        for (unsigned bits = 16; bits <= 56; bits += bits == 16 ? 16 : 24) {
            prng random, inputs;
            seed_prng(&random, rep);
            seed_prng(&inputs, 150 + rep);
            for (unsigned i = 0; i < CAPACITY; i++)
                targets[i] = prng_get_u64(&inputs) >> (62 - bits);
            uint64_t bytes = 0, accepted = 0;
            double generate = 0, compare = 0;
            for (unsigned batch = 0; batch < BATCHES; batch++) {
                struct timespec start, middle, end;
                clock_gettime(CLOCK_MONOTONIC_RAW, &start);
                for (unsigned i = 0; i < CAPACITY; i++)
                    buffer[i] = threshold_value(&random, bits, &bytes);
                clock_gettime(CLOCK_MONOTONIC_RAW, &middle);
                for (unsigned i = 0; i < CAPACITY; i++)
                    accepted += buffer[i] >= targets[i];
                clock_gettime(CLOCK_MONOTONIC_RAW, &end);
                generate += elapsed(start, middle);
                compare += elapsed(middle, end);
            }
            printf("%u,%u,%u,%" PRIu64 ",%zu,%.0f,%.0f,%" PRIu64 "\n",
                bits, rep, CAPACITY * BATCHES, bytes, sizeof buffer,
                generate, compare, accepted);
        }
    }
}

static void sample_histograms(void)
{
    puts("variant,stratum,seed,outcome,count");
    const long double min = 1.277833696912833586L + 0x1p-40L;
    const long double max = 1.8205L - 0x1p-40L;
    for (unsigned v = 0; v < sizeof(variants) / sizeof(variants[0]); v++) {
        const struct variant *variant = &variants[v];
        for (unsigned stratum = 0; stratum < 3; stratum++) {
            struct prepared p = prepare(from_real(stratum * 128 / 257.0L),
                from_real(1 / (min + (max - min) * stratum / 2)), variant);
            for (unsigned seed = 0; seed < 3; seed++) {
                unsigned histogram[38] = {0};
                prng rng;
                seed_prng(&rng, 1000 + stratum * 3 + seed);
                uint64_t bytes = 0;
                for (unsigned i = 0; i < 100000; i++) {
                    unsigned j, b;
                    do {
                        j = Zf(gaussian0_sampler)(&rng);
                        b = prng_get_u8(&rng) & 1;
                    } while (!attempt(&p, variant, &rng, j, b, &bytes));
                    unsigned slot = b ? j + 19 : 18 - j;
                    ++histogram[slot];
                }
                for (unsigned slot = 0; slot < 38; slot++)
                    printf("%s,%u,%u,%d,%u\n", variant->name, stratum,
                        seed, (int)slot - 18, histogram[slot]);
            }
        }
    }
}

static void acceptance_vectors(void)
{
    puts("variant,r,isigma,j,b,cutoff");
    for (unsigned i = 0; i < 100; i++) {
        uint64_t r = i == 99 ? UINT64_MAX : (uint64_t)from_real(i / 100.0L).v;
        uint64_t u = (uint64_t)from_real(1 / (1.278L + 0.542L * i / 99)).v;
        for (unsigned v = 0; v < sizeof(variants) / sizeof(variants[0]); v++) {
            const struct variant *variant = &variants[v];
            if (variant->method >= THRESHOLD)
                continue;
            struct prepared p = prepare((fpr){r}, (fpr){u}, variant);
            for (unsigned j = 0; j < 19; j++) {
                for (unsigned b = 0; b < 2; b++)
                    printf("%s,%" PRIu64 ",%" PRIu64 ",%u,%u,%" PRIu64 "\n",
                        variant->name, r, u, j, b, cutoff(&p, variant, j, b));
            }
        }
    }
}

int main(int argc, char *argv[])
{
    if (argc == 2 && strcmp(argv[1], "timing") == 0)
        timing_groups();
    else if (argc == 2 && strcmp(argv[1], "batch") == 0)
        batched_thresholds();
    else if (argc == 2 && strcmp(argv[1], "samples") == 0)
        sample_histograms();
    else if (argc == 2 && strcmp(argv[1], "vectors") == 0)
        acceptance_vectors();
    else
        return 2;
    return 0;
}
