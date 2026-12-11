"""SMT checks for the fixed-read Q56 proposal's bit-vector arithmetic."""
from z3 import (And, BitVec, BitVecVal, Concat, Extract, If, LShR, Not, Or,
                Solver, UGT, ULT, ZeroExt, unsat)


def prove(equality):
    solver = Solver()
    solver.add(Not(equality))
    assert solver.check() == unsat


def main():
    limit = BitVec("limit", 64)
    tape = [BitVec(f"byte_{i}", 8) for i in range(8)]
    cutoff = [Extract(63 - 8*i, 56 - 8*i, limit) for i in range(8)]
    earlier_equal = []
    accepted = []
    for draw, expected in zip(tape, cutoff):
        accepted.append(And(*earlier_equal, ULT(draw, expected)))
        earlier_equal.append(draw == expected)
    prove(Or(*accepted) == ULT(Concat(*tape), limit))

    k = ZeroExt(56, BitVec("shift", 8))
    u = BitVec("polynomial", 64)
    zero = BitVecVal(0, 64)
    short = ULT(k, 64)
    base = (u << 1) - If(u == zero, zero, BitVecVal(1, 64))
    original = If(short, LShR(base, k), zero)
    fixed = LShR(base, k & 63) & If(short, ~zero, zero)
    prove(original == fixed)

    width = BitVec("width", 128)
    center = BitVec("floor_center", 64)
    raw_center = BitVec("raw_center", 128)
    invalid = BitVec("latched_invalid", 1) != 0
    lower, upper = 10132789933375200009, 14435950560918633888
    bad_center = Or(center < -(1 << 20) + 18, center > (1 << 20) - 19)
    low_word = Extract(63, 0, width)
    bad = Or(invalid, Extract(127, 64, width) != 0,
             ULT(low_word, lower), UGT(low_word, upper), bad_center)
    prove(bad == Or(invalid, ULT(width, lower), UGT(width, upper), bad_center))
    mask = -If(bad, BitVecVal(0, 128), BitVecVal(1, 128))
    prove((raw_center & mask) == If(bad, BitVecVal(0, 128), raw_center))
    prove(((width & mask) | (lower & ~mask)) == If(bad, BitVecVal(lower, 128), width))

    print("UNSAT: fixed 64-bit comparison and lazy 8-byte comparison differ on the same word.")
    print("UNSAT: masked shift and previous saturating branch differ for any Q56 exponent.")
    print("UNSAT: certified guard mask disagrees with the old guard or parameter selection.")
    print("These checks preserve the fresh-byte proposal distribution, not KAT byte consumption.")
    print("They do not verify machine code or eliminate the rejection loop's timing dependence.")


if __name__ == "__main__":
    main()
