"""Exact sizing and conditional ideal retry-cap thresholds for 666-byte Falcon."""
from fractions import Fraction as F
from math import ceil, log, log1p

from bounds import ln2_interval
from tight_gaussian_moments import tight_gaussian_moments
from weighted_center_budget import traversal_budget
from weighted_center_envelope import ENERGY_BUDGET

from ideal_attempt import N, NORM_SQUARED_LIMIT, ideal_failure
from retry_budget import REQUESTS

CAP_BYTES = 666
HEADER = 41
MAX_UNARY = 8 * (CAP_BYTES - HEADER) - 9 * N


def minimum_cap(failure, target):
    cap = 1
    while REQUESTS * failure**cap > target:
        cap += 1
    return cap


def main():
    assert MAX_UNARY == 392
    # A coefficient vector can satisfy both norm and coordinate checks
    # while using too many unary bits. This is a predicate counterexample,
    # with no claim about its probability under the signing distribution.
    vector = [128] * (MAX_UNARY + 1) + [0] * (N - MAX_UNARY - 1)
    assert sum(x*x for x in vector) < NORM_SQUARED_LIMIT
    assert sum(x // 128 for x in vector) == MAX_UNARY + 1
    target = F(1, 1 << 160)
    assert REQUESTS * F(1, 1 << 14)**16 == target
    print(f"Padded encoding allows {MAX_UNARY} unary payload bits after fixed fields.")
    print(f"A norm-passing coefficient vector can use {MAX_UNARY + 1} unary bits.")
    print("Cap 16 needs uniform ideal rejection <= 2^-14 for a 2^-160 union charge.")
    norm, coordinate, _ = ideal_failure()
    padding_allowance = F(1, 1 << 14) - norm - coordinate
    assert padding_allowance > F("1.1095e-5")
    print("Sufficient extra unary-budget rejection bound after norm/range charges: <= 1.1095e-5.")
    for failure in map(F, ("0.00005", "0.001", "0.005", "0.01", "0.02", "0.05")):
        cap = minimum_cap(failure, target)
        assert REQUESTS * failure**cap <= target
        print(f"If uniform ideal rejection <= {float(failure):.5g}, minimum cap = {cap}.")
    per_attempt = F(1, 1 << 14)
    needed = ceil(log(0.05) / log1p(-float(per_attempt)))
    assert (1 - per_attempt)**needed <= F(1, 20) < (1 - per_attempt)**(needed - 1)
    print(f"Illustrative IID model: at least {needed} zero-rejection trials for a "
          "one-sided 95% upper limit of 2^-14.")
    print("The 666-byte uniform ideal rejection premise remains open.")

    # Both games stop at the same cap. Compare all padded attempt
    # prefixes without discounting rejections. Each unused slot
    # contributes an identity factor. The per-attempt tail proof
    # is uniform in the target and valid without geometric retries.
    ln2, _ = ln2_interval()
    moment = traversal_budget(moments=tight_gaussian_moments)
    orders = range(16, 129, 8)
    def loss(order):
        return F(128, order) + REQUESTS * 16 * moment(order, ENERGY_BUDGET) / (order * ln2)

    order = min(orders, key=loss)
    loss_bound = loss(order)
    # Ideal tail <2^-163 with at least one attempt in the original
    # union calculation. Replacing the factor by 16 costs at most 4 bits.
    tail_bits = F(159) * (1 - F(1, order)) - (loss_bound - F(128, order))
    reference_bits = 128 - loss_bound
    assert tail_bits - reference_bits > 29
    assert F(1, 1 << 29) + F(1, 1 << 43) < F(1, 201)
    assert loss_bound + F("0.01") < F("6.5")
    print(f"Cap-only matched-game comparison at order {order}: "
          f"loss <= {float(loss_bound + F('0.01')):.6f} bits at a 2^-128 reference event.")
    print("Conditional on padded implementation alignment and the existing arithmetic certificate.")
    print("No claim about the gap between capped and uncapped padded signing.")


if __name__ == "__main__":
    main()
