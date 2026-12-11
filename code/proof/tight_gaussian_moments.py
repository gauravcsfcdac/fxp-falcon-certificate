"""Poisson bounds for the tilted Gaussian moments in the implementation hop."""
from fractions import Fraction as F
from pathlib import Path
import sys

from bounds import exp_neg_interval
from retry_budget import TRAVERSAL, sqrt_upper
from weighted_center_budget import transfer_budget
from weighted_center_envelope import ENERGY_BUDGET, center_energy
from compare_center_certificates import read_levels


def tight_gaussian_moments(order=1023, displacement_limit=F("5e-7")):
    # Through the specified order the natural precision follows an affine
    # extrapolation from widths in [1.25, 1.85]. The derivative of
    # 1/(2*s*s) has magnitude below one on this interval. The
    # natural linear increment about the original center is
    # at most the center displacement since 2*a <= 1.
    displacement = order * displacement_limit
    upper_width = F("1.86")
    assert 1 / (2 * F("1.85")**2) - displacement > 1 / (2 * upper_width**2)
    assert 1 / (2 * F("1.25")**2) + displacement < F(1, 2)
    # Completing the square divides the linear term by twice the precision.
    assert displacement * upper_width**2 < F("0.003")

    # Poisson summation for f(x) = x^k exp(-x²/(2s²)). Its Fourier
    # transform relative to sqrt(2*pi)*s^(k+1)*exp(-y²/2), y=2*pi*s*j,
    # is 1, 1-y², or y⁴-6y²+3 for k=0,2,4. On 1<=s<=1.86,
    # use |y|<=16*j and exp(-y²/2)<=exp(-18*j²).
    e = exp_neg_interval(F(18))[1]
    weighted = [e / (1 - (1 << power) * e) for power in (0, 2, 4)]
    # Consecutive terms j^k exp(-18 j²) have ratio <= 2^k*e.
    zeroth, second, fourth = weighted
    normalizer = 1 - 2 * zeroth
    m2 = upper_width**2 * (1 + 2 * (zeroth + 256 * second)) / normalizer
    m4 = upper_width**4 * (
        3 + 2 * (3 * zeroth + 1536 * second + 65536 * fourth)
    ) / normalizer
    root2, root4, shift = F("1.861"), F("2.449"), F("0.003")
    assert root2**2 >= m2 and root4**4 >= m4
    assert (root2 + shift)**2 <= F("3.48")
    assert (root4 + shift)**4 <= F("36.2")
    return F("3.48"), F("36.2")


def normalized_gaussian_coefficients(order=1023, displacement_limit=F("5e-7")):
    """Return joint center/width coefficients after precision normalization."""
    second, fourth = tight_gaussian_moments(order, displacement_limit)
    width_floor = F(5, 4)
    # With x measured from the reference center, the natural increment
    # is u*x + v*x², where |u| <= |delta_mu|/s_min² (use the
    # candidate precision) and |v| <= |delta_s|/s_min³ by differentiation.
    # F''(t) = Var_t(u*x+v*x²). Young's inequality with weight 1/2
    # bounds this by 1.5*u² E_t[x²] + 3*v² E_t[x⁴].
    # For K(t)=F(t)-F(0)-t*(F(1)-F(0)), K(0)=K(1)=0.
    # The curvature bound H implies K(beta)/(beta-1) <= beta*H/2.
    center = F(3, 4) * second / width_floor**4
    width = F(3, 2) * fourth / width_floor**6
    return center, width


def main():
    tightened = transfer_budget(moments=tight_gaussian_moments)
    bound = ENERGY_BUDGET
    budget = F("2.39e-23")
    assert tightened(budget) <= F("1.49")
    profiles = read_levels(Path(sys.argv[1]))
    worst = max(center_energy(levels) for levels in profiles.values())
    print("Tilted Gaussian moment bounds: E[X²] <= 3.48, E[X⁴] <= 36.2.")
    print(f"At the existing {float(bound):.6e} energy ceiling, "
          f"implementation-hop loss <= {float(F('0.51') + tightened(bound)):.6f} bits.")
    print(f"Same 2-bit budget allows squared center energy {float(budget):.6e}, "
          f"or RMS center error {float(sqrt_upper(budget / TRAVERSAL)):.6e}.")
    print(f"At the worst archived cohort energy, implementation-hop loss <= "
          f"{float(F('0.51') + tightened(worst)):.6f} bits.")
    print("Scope: existing scalar walker and Q56 model; no port or change to admission gates.")


if __name__ == "__main__":
    main()
