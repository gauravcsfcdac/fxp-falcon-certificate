"""Sufficient center/width error budgets for the conditional signer model."""
from fractions import Fraction as F
from math import sqrt

from bounds import exp_neg_interval, ln2_interval
from signer_budget import leaf_moment

SAMPLES = 1024 * (1 << 64)


def gaussian_moments():
    # Each centered unit cell differs from its midpoint rectangle by at
    # most half of its total variation. The unweighted Gaussian has one
    # peak and the two even weighted functions have two peaks each.
    # Write s = sqrt(2*pi)*sigma >= 5/2. Their normalized moment bounds
    # about the tilted mean are sigma^p * (c_p*s + k_p)/(s-1).
    # Use c2=1, c4=3, k2=4/e<3/2, k4=32/e^2<9/2 and sigma<=2.
    assert exp_neg_interval(F(1))[1] * 4 < F(3, 2)
    assert exp_neg_interval(F(2))[1] * 32 < F(9, 2)
    s = F(5, 2)
    central_second = 4 * (s + F(3, 2)) / (s - 1)
    central_fourth = 16 * (3 * s + F(9, 2)) / (s - 1)
    # Minkowski for the shift of the tilted mean by at most 0.003.
    # Rational brackets enclose the roots used to add that shift.
    second_root, fourth_root, shift = F("3.27"), F("3.37"), F("0.003")
    assert second_root**2 >= central_second
    assert fourth_root**4 >= central_fourth
    assert (second_root + shift)**2 < 11
    assert (fourth_root + shift)**4 < 132
    return 11, 132


def main():
    chi, ratio, tail = leaf_moment()
    alpha = 256
    beta = 2 * alpha - 1
    assert beta <= 512
    # For widths in [1.25, 1.85] and input errors <= 1e-6 on t in
    # [0,beta], precision a(t) lies in [1/8,1/2], and |center shift|<0.003.
    error_domain = F(1, 10**6)
    assert 1 / (2 * F("1.85")**2) - beta * error_domain > F(1, 8)
    assert 1 / (2 * F("1.25")**2) + beta * error_domain < F(1, 2)
    assert 4 * beta * error_domain < F("0.003")
    second, fourth = gaussian_moments()
    print(f"Uniform bounds for shifted Gaussian moments E[X^2], E[X^4]: "
          f"{float(second):.6f}, {float(fourth):.6f}")
    kernel = tail + alpha * ratio ** (2 * alpha - 2) * chi
    kernel_combined = F(2 * alpha - 1, 2 * (alpha - 1)) * kernel
    ln2 = ln2_interval()[0]
    # At most 2 bits loss from an ideal 128-bit event. Hoeffding-style
    # Gaussian bound here is beta*(fourth*width_error^2 + second*center_error^2).
    loss_target = 2
    budget = (loss_target - F(128, alpha)) * alpha * ln2 / (alpha - 1)
    print("Order 256, ideal event 2^-128, target loss <= 2 bits.")
    print("Each cap is an assumed bound for total FFT traversals per request.")
    for cap in (1, 2, 3, 4, 8):
        calls = SAMPLES * cap
        reserved = calls * kernel_combined
        sampler_loss = F(128, alpha) + reserved * (alpha - 1) / (alpha * ln2)
        residual = budget - reserved
        if residual <= 0:
            print(f"cap {cap}: sampler-only loss bound {float(sampler_loss):.6f} bits, "
                  "no room in this sufficient budget")
            continue
        eps = residual / (calls * beta)
        joint = sqrt(float(eps / (fourth + second)))
        print(f"cap {cap}: sampler-only loss bound {float(sampler_loss):.6f} bits; "
              f"remaining weighted squared-error budget {float(eps):.6e}; "
              f"equal center and width error allowance ~{joint:.6e}; "
              f"center allowance at zero width error ~{sqrt(float(eps / second)):.6e}")
    print("The remaining budget does not certify actual FFT errors or the traversal cap.")


if __name__ == "__main__":
    main()
