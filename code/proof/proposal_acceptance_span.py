"""Bound variation of one Q56 trial's acceptance probability, not its runtime."""
from fractions import Fraction as F
from bounds import MIN, exp_neg_interval, ln2_interval
from exact_target import pi_interval
from randomness_budget import ATTEMPTS, acceptance_envelope
from retry_budget import REQUESTS, TRAVERSAL, sqrt_upper
from signer_budget import half_gaussian


def count_model():
    pi_lower, pi_upper = pi_interval()
    decay = exp_neg_interval(2 * pi_lower**2 * MIN**2)[1]
    epsilon = 2 * decay / (1 - decay)
    # Exact proposal plus exact scaled correction has acceptance
    # a(s,r) = C * Z_s(r)/s, with C independent of s,r.
    exact_relative_span = 2 * epsilon / (1 - epsilon)
    # Uniform difference in accepted mass for implemented vs exact trial.
    _, arithmetic_gap = acceptance_envelope()
    entries, _ = half_gaussian()
    _, mass_lower, mass_upper = entries[0]
    # q is the continuous normalizer term MIN*sqrt(2*pi)/(2*Z_half).
    # The Poisson envelope measures deviation from that term directly.
    lo = MIN * (2*pi_lower / sqrt_upper(2*pi_lower)) * mass_lower / 2
    hi = MIN * sqrt_upper(2*pi_upper) * mass_upper / 2
    delta = hi * epsilon + arithmetic_gap
    assert F(1, 4) < lo - delta < hi + delta < F(3, 4)
    return lo, hi, delta, exact_relative_span


def geometric_log_moment(order, model):
    lo, hi, delta, _ = model
    # If the implemented trial succeeds with p and reference with q,
    # A=p^alpha/q^(alpha-1), B=(1-p)^alpha/(1-q)^(alpha-1).
    # The geometric likelihood moment is A/(1-B).
    gap = delta / min(lo, 1 - hi)
    assert order >= 2 and order * gap < 1
    curvature = F(order * (order - 1), 2) / (1 - (order - 2)*gap)
    bern_excess = curvature * delta**2 / (lo * (1 - hi))
    failure_moment = (1 - lo) / (1 - order * gap)
    assert failure_moment < 1
    return bern_excess / (1 - failure_moment)


def main():
    model = count_model()
    lo, hi, delta, exact_relative_span = model
    assert delta < F("1.74e-14")
    print(f"Exact scaled Gaussian trial relative acceptance span <= {float(exact_relative_span):.9e}.")
    print(f"Fixed continuous rate in [{float(lo):.9f}, {float(hi):.9f}].")
    print(f"Q56 deviation from fixed rate <= {float(delta):.9e}.")
    for order in (256, 512):
        moment = geometric_log_moment(order, model)
        factor = REQUESTS * ATTEMPTS * TRAVERSAL * moment / (order * ln2_interval()[0])
        print(f"Order {order}: per-leaf log moment <= {float(moment):.9e}; "
              f"full-cap log2 moment divided by order <= {float(factor):.9f}.")
    print("Counts and accepted draws factor at each valid leaf under independent fresh bytes.")
    print("This is an idealized count observation, without lazy byte-read timing, guards or refills.")


if __name__ == "__main__":
    main()
