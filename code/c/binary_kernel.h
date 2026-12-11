#ifndef FXP_BINARY_KERNEL_H
#define FXP_BINARY_KERNEL_H

#include "constants.h"
#include "mul63.h"

static uint64_t polynomial_cutoff(uint64_t y, unsigned bits, unsigned degree,
    uint64_t scale, const uint64_t *coefficients)
{
    uint64_t k = y >> bits;
    uint64_t f = (y & ((UINT64_C(1) << bits) - 1)) << (63 - bits);
    uint64_t h = coefficients[degree];
    for (unsigned i = degree; i > 0; i--)
        h = coefficients[i - 1] - mul63(f, h);
    uint64_t u = mul63(scale, h);
    uint64_t threshold = (u << 1) - (u != 0);
    /* Restore the zero cutoff for saturated shifts without a source branch. */
    return (threshold >> (k & 63)) & (UINT64_C(0) - (uint64_t)(k < 64));
}
static uint64_t binary_cutoff(uint64_t y, unsigned bits, unsigned degree, uint64_t scale)
{
    return polynomial_cutoff(y, bits, degree, scale, taylor);
}
#endif
