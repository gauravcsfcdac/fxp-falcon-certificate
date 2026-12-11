#ifndef FXP_ADMISSION_H
#define FXP_ADMISSION_H
#include <stdint.h>

#define FXP_LEAF_MIN UINT64_C(10132789933375200009)
#define FXP_LEAF_MAX UINT64_C(14435950560918633888)

struct leaf_admission {
    unsigned calls;
    unsigned out_of_range;
};

static inline int leaf_width_allowed(__uint128_t raw)
{
    return raw >= FXP_LEAF_MIN && raw <= FXP_LEAF_MAX;
}
#endif
