"""Padded rejection bound for refreshed nonces with a classical lazy random oracle."""
import argparse

from fractions import Fraction as F

from bounds import exp_neg_interval
from exact_target import pi_interval
from ideal_attempt import N, SIGMA, ideal_failure
from randomness_budget import ATTEMPTS
from proposal_acceptance_span import count_model, geometric_log_moment
from residual_tail import tail_bounds
from retry_budget import REQUESTS
from tight_gaussian_moments import normalized_gaussian_coefficients, tight_gaussian_moments
from weighted_center_budget import transfer_budget
from weighted_center_envelope import ENERGY_BUDGET


def main(sensitivity=False):
    # Every relevant exact leaf width is >=1.25. A general bound on
    # the normalizer product is enough here, without the key-specific
    # tighter span used for scheme-level security.
    pi, _ = pi_interval()
    e = exp_neg_interval(2 * pi**2 * F("1.25")**2)[1]
    epsilon = 2 * e / (1 - e)
    span = (2 * N) * 2 * epsilon / (1 - epsilon)
    assert span < F("2e-10")

    # For a fresh uniform target, compare the joint lattice pair with
    # a product Gaussian. The density ratio costs one span for the
    # syndrome marginal and one span for the walker-vs-coset law.
    factor = 1 / (1 - 2 * span)
    base = F(13, 10)
    denominator = numerator = F(0)
    for x in range(2048):
        lo, hi = exp_neg_interval(F(x*x, 2) / SIGMA**2)
        symmetry = 1 if x == 0 else 2
        denominator += symmetry * lo
        numerator += symmetry * hi * base**(x // 128)
    # Coordinate overflow is charged separately by ideal_failure.
    # This finite moment includes the indicator that all coordinates fit.
    product_tail = (numerator / denominator)**N / base**393
    padding = factor * product_tail
    assert padding < F("2.30e-6")
    norm, coordinate, _ = ideal_failure()
    failure = norm + coordinate + padding
    assert failure < F("5.224e-5") < F(1, 1 << 14)
    cap_cost = REQUESTS * failure**ATTEMPTS
    assert cap_cost < F(1, 1 << 160)
    component_tail, _ = tail_bounds()
    assert REQUESTS * (1 << 16) * component_tail / (1 - failure) < F(1, 1 << 163)

    # For each signing nonce, all earlier hash inputs block at most
    # one nonce of this message each. Stop at the first such collision.
    blocked = (1 + ATTEMPTS) * REQUESTS
    collision = F(ATTEMPTS * REQUESTS * blocked, 1 << 320)
    assert collision < F(1, 1 << 183)
    assert (F(1, 1 << 32) + F(1, 1 << 34) + F(1, 1 << 45)
            + F(1, 1 << 54)) < F(1, 201)

    charge = transfer_budget(moments=tight_gaussian_moments, failure_bound=failure)
    loss = F("0.51") + charge(ENERGY_BUDGET)
    assert loss < F("1.219")
    normalized = transfer_budget(moments=normalized_gaussian_coefficients, failure_bound=failure)
    output_moment_bits = normalized(ENERGY_BUDGET)
    assert output_moment_bits < F("0.459")
    improved_loss = F("0.51") + output_moment_bits
    output_bound = F("0.969")
    assert improved_loss < output_bound < loss
    model = count_model()
    with_counts = transfer_budget(
        moments=normalized_gaussian_coefficients, failure_bound=failure,
        count_moment=lambda order: geometric_log_moment(order, model),
    )
    count_moment_bits = with_counts(ENERGY_BUDGET)
    assert count_moment_bits < F("0.465")
    count_loss = F("0.51") + count_moment_bits
    count_bound = F("0.975")
    assert count_loss < count_bound
    print(f"Full-key normalizer span using only width floor: {float(span):.9e}.")
    print(f"Padded unary overflow on a fresh uniform target: <= {float(padding):.9e}.")
    print(f"Total ideal padded attempt rejection: <= {float(failure):.9e}.")
    print(f"Cap-16 exhaustion union bound: <= {float(cap_cost):.9e}.")
    print("Prequeried/repeated nonce-input stop: < 2^-183 for 2^64 classical hash queries.")
    center, width = normalized_gaussian_coefficients()
    print(f"Normalized joint coefficients: center {float(center):.9f}, width {float(width):.9f}.")
    print(f"Normalized loss evaluates to {float(improved_loss):.9f} bits; "
          f"certified upper bound {float(output_bound):.3f} bits.")
    print(f"With idealized leaf counts, loss evaluates to {float(count_loss):.9f} bits; "
          f"certified upper bound {float(count_bound):.3f} bits.")
    print(f"At a 2^-128 reference event: {float(128-output_bound):.3f} output-only retained bits "
          f"and {float(128-count_bound):.3f} with counts, before the concrete RNG hybrid advantages.")
    if sensitivity:
        sensitivity_table(failure)
    print("The unary bound averages over a fresh target; it does not apply to a fixed target.")


def sensitivity_table(failure):
    worst_width_energy = F("2.41e-22")
    displacement_limit = F("1e-10")
    assert ENERGY_BUDGET < displacement_limit**2
    assert worst_width_energy < displacement_limit**2
    assert F("1.05e-15") < displacement_limit
    # For a residual stop, apply the same order and moment factor as
    # for the event. Relative to the leading event bound, the allowance
    # is then bounded by (2^-163 / 2^-128)^(1 - 1/order).
    assert F(1, 201) > F(1, 1 << 32) + F(1, 1 << 34) + F(1, 1 << 43)
    print("order,certified_loss_upper,worst_fixture_width_counterfactual_upper")
    for order in (64, 128, 256, 512):
        assert 35 * F(order - 1, order) > 34
        overhead = F(128, order) + F("0.01")
        bounds = []
        for width_energy in (None, worst_width_energy):
            transfer = transfer_budget(
                order=order, failure_bound=failure, width_energy=width_energy,
                moments=lambda: normalized_gaussian_coefficients(
                    4 * order - 1, displacement_limit),
            )
            loss = overhead + transfer(ENERGY_BUDGET)
            outward = -(-loss * 1000 // 1)
            bounds.append(f"{outward // 1000}.{outward % 1000:03d}")
        print(f"{order},{bounds[0]},{bounds[1]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sensitivity", action="store_true")
    main(parser.parse_args().sensitivity)
