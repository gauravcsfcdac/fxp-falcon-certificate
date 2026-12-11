#ifndef FXP_Q56_SAMPLER_H
#define FXP_Q56_SAMPLER_H

#include "admission.h"
#include "binary_kernel.h"
#ifdef FXP_Q56_CHEB
#include "chebyshev12.h"
#endif

enum { FXP_DRAW_LIMIT = 1 << 20 };

struct research_sampler_context {
    sampler_context sampler;
    int invalid;
};

static int research_q56_sampler(void *context, fpr mu, fpr isigma)
{
    struct research_sampler_context *state = context;
    sampler_context *sc = &state->sampler;
    int64_t base = fpr_floor(mu);
#ifdef FXP_CERTIFIED_TREE
    // An invalid traversal is discarded by the caller. Use in-domain
    // dummy parameters and mask the result so no leaf branches on the guard.
    // The PRNG is local to this traversal; its seed has already been read.
    uint64_t width_word = (uint64_t)isigma.v;
    unsigned bad = (unsigned)state->invalid | ((isigma.v >> 64) != 0)
        | (width_word < FXP_LEAF_MIN) | (width_word > FXP_LEAF_MAX)
        | (base < -FXP_DRAW_LIMIT + 18) | (base > FXP_DRAW_LIMIT - 19);
    state->invalid = (int)bad;
    __uint128_t valid = (__uint128_t)0 - (bad ^ 1u);
    mu.v &= valid;
    isigma.v = (isigma.v & valid) | ((__uint128_t)FXP_LEAF_MIN & ~valid);
    int center = (int)fpr_floor(mu);
    int keep = (int)(bad ^ 1u);
#else
    if (state->invalid || !leaf_width_allowed(isigma.v)
        || base < -FXP_DRAW_LIMIT + 18 || base > FXP_DRAW_LIMIT - 19) {
        state->invalid = 1;
        return 0;
    }
    int center = (int)base;
    int keep = 1;
#endif
    fpr r = fpr_sub(mu, fpr_of(center));
    fpr a = fpr_mul(fpr_half(fpr_sqr(isigma)), fpr_inv_log2);
    fpr d = fpr_mul(fpr_inv_2sqrsigma0, fpr_inv_log2);
    fpr scale = fpr_mul(isigma, sc->sigma_min);
    uint64_t quadratic = a.v > d.v ? (uint64_t)((a.v - d.v) >> 8) : 0;
    uint64_t linear[2], constant[2];
    for (unsigned b = 0; b < 2; b++) {
        fpr t = b ? fpr_sub(fpr_one, r) : r;
        fpr at = fpr_mul(a, t);
        linear[b] = (uint64_t)(fpr_double(at).v >> 8);
        constant[b] = (uint64_t)(fpr_mul(at, t).v >> 8);
    }

    for (;;) {
        unsigned j = Zf(gaussian0_sampler)(&sc->p);
        unsigned b = prng_get_u8(&sc->p) & 1;
        uint64_t y = quadratic * (j * j) + linear[b] * j + constant[b];
#ifdef FXP_Q56_CHEB
        uint64_t limit = polynomial_cutoff(y, 56, 12, (uint64_t)(scale.v >> 1), chebyshev12);
#else
        uint64_t limit = binary_cutoff(y, 56, 16, (uint64_t)(scale.v >> 1));
#endif
#ifdef FXP_Q56_FIXED_PROPOSAL
        uint64_t uniform = 0;
        for (unsigned i = 0; i < 8; ++i)
            uniform = (uniform << 8) | prng_get_u8(&sc->p);
        if (uniform < limit)
            return keep * (center + (int)b + (2 * (int)b - 1) * (int)j);
#else
        for (unsigned i = 64; i > 0;) {
            i -= 8;
            unsigned next = prng_get_u8(&sc->p);
            unsigned byte = (uint8_t)(limit >> i);
            if (next < byte)
                return keep * (center + (int)b + (2 * (int)b - 1) * (int)j);
            if (next > byte)
                break;
        }
#endif
    }
}
#endif
