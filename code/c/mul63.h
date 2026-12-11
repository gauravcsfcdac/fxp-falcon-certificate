#ifndef FXP_MUL63_H
#define FXP_MUL63_H

#include <stdint.h>

static uint64_t mul63(uint64_t x, uint64_t y)
{
#ifdef LIMBS
    uint64_t lo = (uint64_t)(uint32_t)x * (uint32_t)y;
    uint64_t cross = (x >> 32) * (uint32_t)y + (lo >> 32);
    uint64_t middle = (uint64_t)(uint32_t)x * (y >> 32) + (uint32_t)cross;
    uint64_t hi = (x >> 32) * (y >> 32) + (cross >> 32) + (middle >> 32);
    return (hi << 1) | ((uint32_t)middle >> 31);
#else
    return (uint64_t)(((__uint128_t)x * y) >> 63);
#endif
}

#endif
