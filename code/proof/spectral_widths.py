"""Uniform scalar expanded-tree width envelope with explicit spectral guards."""
from fractions import Fraction as F

from exact_target import U

S = 1 << 64
INV_SIGMA = F(0x018B6C2DE64C7CA6, S)
Q = 12289


def nearest_q64(x):
    return (x * S + F(1, 2)) // 1 * U


def outward(x):
    grid = 1 << 128
    return F(-(-x * grid // 1), grid)


def fft_root_bound():
    # Initial squared norm of (f,g) <= 16822 for a generated key. The
    # combined real-coefficient error grows in complex Euclidean norm.
    # Each butterfly is a scaled isometry; a rounded rotation perturbs
    # its operator norm by <= 2 ulps. There are at most 512 products
    # across both polynomials, each with norm error <= 4 ulps.
    q = F("1.415")
    magnitude, error = F(130), F(0)
    assert q**2 > 2 and 130**2 > 16822 and 23**2 > 512
    for _ in range(8):
        error = q * ((1 + 2 * U) * error + 2 * U * magnitude + 4 * U * 23)
        magnitude *= q
    assert 2 * magnitude * error + error**2 + 3 * U < 1
    # Since the checked computed root is >=512, its true value is >511.
    relative_gram = 2 * error / 22 + (error * error + 3 * U) / 511
    return error, relative_gram


def normalized_sqrt_error():
    # Let w = y*sqrt(x). On x in [8192,16823], the stored initial y
    # produces |w-1| <= .30. In exact Newton arithmetic the next
    # relative deficit is (3+d)*d^2/2 with d=w-1.
    y0 = F(0x028F5C28F5C28F5D, S)
    assert y0**2 * 8192 > F("0.7")**2
    assert y0**2 * 16823 < F("1.3")**2
    err = F("0.30")
    # fpr_sqr(y), fpr_mul(x, y²), half, and final multiply each
    # round once. After multiplying by sqrt(x), the two inner
    # products/half contribute (1+err)*(x/4+3/4) ulps and the
    # outer multiplication contributes <=65 ulps.
    for _ in range(8):
        err = outward((3 + err) * err**2 / 2
                       + U * ((1 + err) * (F(16823, 4) + F(3, 4)) + 65))
        assert err < F("0.30")
    # Multiplication by x and scaling by INV_SIGMA round once each.
    exact_isigma_upper = 130 * INV_SIGMA
    rounding = (1 + INV_SIGMA) * U / 2
    return err, err * exact_isigma_upper + rounding


def main():
    fft_error, gram_error = fft_root_bound()
    # A and H are monotone and positively homogeneous. Relative
    # input errors propagate without a conditioning multiplier.
    # A rounded mean or H computed as rounded product/mean has
    # relative local error <=10U when inputs lie in [510,2^19].
    local = 10 * U
    diagonal = (1 + gram_error) * (1 + local)**8 - 1
    assert diagonal < F(1, 1000)
    # Rounded mean/product contributions are tiny at these positive
    # magnitudes. Include the proved local (6*|quotient|+2)U divider.
    assert 6 + F(2, 509) + F(1, 509) < 10
    _, sqrt_error = normalized_sqrt_error()
    # sqrt has relative error at most e/(1+sqrt(1-e)), bounded by .501 e.
    assert F("0.501") * (1 + F("0.999")) > 1
    propagated = F("0.501") * diagonal * 130 * INV_SIGMA
    left_abs = propagated + sqrt_error
    left_relative = 2 * left_abs

    c_hat = Q * nearest_q64(INV_SIGMA**2)
    c = Q * INV_SIGMA**2
    # For any accepted stored left width w>=1/2, divider error
    # relative to 1/w is bounded by (6+2w)U <= 8U.
    mirror_relative = (
        (1 + abs(c_hat / c - 1)) * (1 + 8 * U) / (1 - left_relative) - 1 + 2 * U
    )
    max_relative = max(left_relative, mirror_relative)
    width_error = F("1.85") * max_relative / (1 - max_relative)
    assert max_relative < F(1, 10**8)
    assert F("1.8205") / (1 - max_relative) < F("1.85")
    assert 1 / F("1.8205") - left_abs > F(1, 2)
    print(f"Combined forward FFT Euclidean error <= {float(fft_error):.9e}")
    print(f"Root diagonal relative error <= {float(gram_error):.9e}")
    print(f"Leaf diagonal relative error after A/H recursion <= {float(diagonal):.9e}")
    print(f"Local normalized square-root error <= {float(sqrt_error):.9e}")
    print(f"Uniform standard-deviation error <= {float(width_error):.9e}")
    print("Scope: authenticated generated-key expanded mode, explicit spectrum/diagonal "
          "checks, scalar Q64 arithmetic and the modeled normalization constants.")


if __name__ == "__main__":
    main()
