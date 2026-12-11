/* Public fixture inputs marked secret for a Memcheck control-flow screen. */
#include "inner.h"
#include "q56_sampler.h"
#include "timecop/memcheck.h"

int main(void)
{
    inner_shake256_context seed;
    const char label[] = "public Q56 taint probe";
    inner_shake256_init(&seed);
    inner_shake256_inject(&seed, (const uint8_t *)label, sizeof label);
    inner_shake256_flip(&seed);
    struct research_sampler_context state = {0};
    Zf(prng_init)(&state.sampler.p, &seed);
    state.sampler.sigma_min = fpr_sigma_min[9];
    fpr mu = { ((__uint128_t)37 << 56) };
    fpr width = { UINT64_C(13000000000000000000) };
#ifdef FXP_CERTIFIED_TREE
    if (research_q56_sampler(&state, fpr_of(FXP_DRAW_LIMIT), width) != 0 || !state.invalid)
        return 2;
    if (research_q56_sampler(&state, mu, width) != 0 || !state.invalid)
        return 3;
    state.invalid = 0;
#endif
    VALGRIND_MAKE_MEM_UNDEFINED(&mu, sizeof mu);
    VALGRIND_MAKE_MEM_UNDEFINED(&width, sizeof width);
    int sample = research_q56_sampler(&state, mu, width);
    VALGRIND_MAKE_MEM_DEFINED(&sample, sizeof sample);
    return sample < -32 || sample > 32;
}
