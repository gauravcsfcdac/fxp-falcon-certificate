"""Budget the first bad prefix when transferring an ideal residual-tail bound."""
from fractions import Fraction as F

from residual_tail import tail_bounds


def main():
    _, ideal_tail = tail_bounds()
    alpha = 256
    # Conditional premise: the two-bit event-loss budget at alpha=256
    # has a 1/2-bit Hölder exponent loss and <=1.5 bits for divergence.
    ideal_tail_bits = 163
    assert ideal_tail < F(1, 1 << ideal_tail_bits)
    # Hölder: Q(B) <= 2^1.5 P(B)^(255/256).
    transferred_bits = F(ideal_tail_bits * (alpha - 1), alpha) - F(3, 2)
    assert transferred_bits > 160
    print("Ideal bad-prefix probability < 2^-163.")
    print("Under the stopped transcript divergence budget, candidate bad-prefix probability < 2^-160.")
    print("The comparison must stop on the same observable-from-prefix certificate event in both games.")
    print("A numeric center propagation bound before the stopping prefix remains required.")


if __name__ == "__main__":
    main()
