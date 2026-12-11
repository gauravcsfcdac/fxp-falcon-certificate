#include <stdio.h>
#include "inner.h"

int main(void)
{
    const fpr denominators[] = {fpr_onehalf, fpr_one, fpr_of(2)};
    const fpr expected[] = {fpr_of(2), fpr_one, fpr_onehalf};
    for (unsigned i = 0; i < sizeof denominators / sizeof denominators[0]; ++i) {
        fpr result = fpr_div(fpr_one, denominators[i]);
        uint128_t error = result.v > expected[i].v
            ? result.v - expected[i].v : expected[i].v - result.v;
        if (error > 8)
            return 2;
    }
    puts("Division smoke passed for divisors 0.5, 1, and 2.");
    return 0;
}
