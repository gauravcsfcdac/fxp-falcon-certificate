"""Conditional weighted-center, bad-prefix, and retry composition budget."""
from fractions import Fraction as F

from bounds import ln2_interval
from fft_budget import gaussian_moments
from ideal_attempt import ideal_failure
from retry_budget import REQUESTS, TRAVERSAL, sqrt_upper
from signer_budget import leaf_moment

ALPHA = 256
WIDTH_ERROR = F("1.05e-15")


def traversal_budget(*, moments=gaussian_moments, width_error=WIDTH_ERROR,
                     width_energy=None, count_moment=None):
    chi, ratio, missing = leaf_moment()
    center_coefficient, width_coefficient = moments()
    if width_energy is None:
        width_energy = TRAVERSAL * width_error**2
    assert width_energy >= 0

    def traversal_log_moment(order, center_energy):
        # Conditional D_order <= leaf_constant +
        # (2*order-1)*(M2*dmu^2+M4*dsigma^2).
        kernel = missing + order * ratio ** (2 * order - 2) * chi
        kernel *= F(2 * order - 1, 2 * (order - 1))
        params = (2 * order - 1) * (
            center_coefficient * center_energy
            + width_coefficient * width_energy
        )
        bound = (order - 1) * (TRAVERSAL * kernel + params)
        if count_moment is not None:
            bound += TRAVERSAL * count_moment(order)
        return bound

    return traversal_log_moment


def transfer_budget(*, moments=gaussian_moments, failure_bound=None,
                    width_error=WIDTH_ERROR, width_energy=None, count_moment=None, order=ALPHA):
    traversal_log_moment = traversal_budget(
        moments=moments, width_error=width_error, width_energy=width_energy,
        count_moment=count_moment,
    )
    norm, coefficient, _ = ideal_failure()
    failure = norm + coefficient if failure_bound is None else failure_bound
    log_two, _ = ln2_interval()

    def transfer_bits(energy):
        local = traversal_log_moment(order, energy)
        higher = traversal_log_moment(2 * order, energy)
        assert 0 <= local < 1 and 0 <= higher < 1
        b = sqrt_upper(failure / (1 - higher))
        assert b < 1
        return REQUESTS * local / ((1 - local) * (1 - b) * order * log_two)

    return transfer_bits


def main():
    transfer_bits = transfer_budget()
    # Reserve 0.01 bit for two terms. An ideal cap coupling error
    # <=2^-160 increases the ideal 2^-128 event by a factor <=1+2^-32.
    # Concavity of x^(255/256) preserves that upper factor after
    # transfer. The candidate bad-prefix term adds <=2^-160 directly.
    # Since exp(x)>=1+x and ln 2>1/2, 1-2^-.01 >= 1/201.
    allowed = F("1.49")
    # Also reserve the ideal-byte proposal truncation charge (<2^-171).
    assert F(1, 201) > F(1, 1 << 32) + F(1, 1 << 34) + F(1, 1 << 45)
    assert F(163 * 255, 256) - allowed > 160
    low, high = F(0), F("1e-22")
    for _ in range(40):
        mid = (low + high) / 2
        if transfer_bits(mid) <= allowed:
            low = mid
        else:
            high = mid
    grid = 10**30
    energy = (low * grid // 1) / F(grid)
    assert transfer_bits(energy) <= allowed < transfer_bits(high)
    print(f"Sufficient per-traversal center energy sum(dmu_i^2): {float(energy):.9e}")
    print(f"Equivalent mean squared center error: {float(energy / TRAVERSAL):.9e}")
    print("Conditional overall event probability <= 2^-126, including bad-prefix and ideal cap-16 coupling allowances.")
    print("Requires a deterministic energy certificate for every prefix before the shared stop,")
    print("local Gaussian moment hypotheses, aligned signing/encoding predicates and ideal randomness.")


if __name__ == "__main__":
    main()
