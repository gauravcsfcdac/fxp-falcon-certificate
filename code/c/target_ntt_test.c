#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

extern void research_target_residues(uint16_t *, uint16_t *, const uint16_t *);

enum { N = 512, Q = 12289 };

static void schoolbook(uint16_t *out, const uint16_t *a, const uint16_t *b)
{
    int64_t coeff[N] = {0};
    for (unsigned i = 0; i < N; ++i)
        for (unsigned j = 0; j < N; ++j) {
            int64_t term = (int64_t)a[i] * b[j];
            coeff[(i + j) % N] += i + j < N ? term : -term;
        }
    for (unsigned i = 0; i < N; ++i)
        out[i] = (uint16_t)((coeff[i] % Q + Q) % Q);
}

static uint16_t next(uint32_t *state)
{
    *state = *state * UINT32_C(1664525) + UINT32_C(1013904223);
    return (uint16_t)((*state >> 12) % Q);
}

int main(void)
{
    uint32_t seed = 49;
    for (unsigned trial = 0; trial < 128; ++trial) {
        uint16_t x[N], y[N], hm[N], ref_x[N], ref_y[N];
        for (unsigned i = 0; i < N; ++i) {
            x[i] = next(&seed);
            y[i] = next(&seed);
            hm[i] = next(&seed);
        }
        if (trial < 2) {
            memset(x, 0, sizeof x);
            memset(y, 0, sizeof y);
            x[N - 1] = trial ? Q - 1 : 1;
            y[0] = 1;
        }
        schoolbook(ref_x, x, hm);
        schoolbook(ref_y, y, hm);
        research_target_residues(x, y, hm);
        assert(memcmp(x, ref_x, sizeof x) == 0);
        assert(memcmp(y, ref_y, sizeof y) == 0);
    }
    puts("256 NTT residue vectors matched independent schoolbook convolution.");
    return 0;
}
