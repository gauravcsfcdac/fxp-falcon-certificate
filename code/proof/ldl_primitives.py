"""Local error envelope for the zero-defined Q64 LDL divider."""
from fractions import Fraction as F

S = 1 << 64
U = F(1, S)


def main():
    c48 = F(0x2D2D2D2D2D2D2DB4E, S)
    c32 = F(0x1E1E1E1E1E1E1E2BB, S)
    affine_error = abs(c48 - F(48, 17)) + abs(c32 - F(32, 17)) + U
    # For b in [1/2,1], 1 - b*(48-32*b)/17 is in [-1/17,1/17].
    # Each Newton step multiplies twice with nearest rounding. For
    # e=1-b*x, the error becomes e^2+(1-e)*rho1-b*rho2, |rho_i| <= U/2.
    residual = F(1, 17) + affine_error
    assert residual < F(1, 10)
    # Round each recurrence outwards so fractions stay inexpensive.
    grid = 1 << 128
    for _ in range(5):
        residual = -(-(residual**2 + 2 * U) * grid // 1) / F(grid)
        assert residual < F(1, 10)
    reciprocal_error = 2 * residual
    assert reciprocal_error < 5 * U

    # Positive b >=1/2: right normalization rounds each input by
    # at most U/2 and puts b' in [1/2,1]. The normalized ratio error
    # is <= U*(1+|a/b|); |a'| <= |a/b| + U/2.
    # Multiplying by the approximate reciprocal therefore gives
    # absolute error <= U*(6|a/b|+2), including final nearest rounding.
    assert F(3, 2) + reciprocal_error / 2 < 2
    print(f"Five-step normalized reciprocal error < {float(reciprocal_error / U):.7f} Q64 ulps")
    print("Division absolute error <= (6|a/b|+2) Q64 ulps when positive "
          "denominator normalization is in range, b >= 1/2.")
    print(f"For |a/b| <= 1: <= {float(8 * U):.6e}; "
          f"for |a/b| <= 24: <= {float(146 * U):.6e}.")
    print("This is a local scalar arithmetic bound. Recursive propagation through the Gram and LDL "
          "tree and the all-history center bound remain separate obligations.")


if __name__ == "__main__":
    main()
