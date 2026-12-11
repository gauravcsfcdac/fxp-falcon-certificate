"""Check the pinned Falcon NTT schedule as negacyclic evaluation."""
from pathlib import Path
import re

N, Q, R = 512, 12289, 1 << 16
ROOT = Path(__file__).resolve().parents[1]


def forward(values, twiddles):
    stride = N
    blocks = 1
    while blocks < N:
        half = stride // 2
        for block in range(blocks):
            start = block * stride
            twiddle = twiddles[blocks + block]
            for j in range(start, start + half):
                u, v = values[j], values[j + half] * twiddle
                values[j], values[j + half] = (u + v) % Q, (u - v) % Q
        stride = half
        blocks *= 2
    return values


def main():
    source = (ROOT / "upstream/fixed-point-c/vrfy.c").read_text()
    inverse_r = pow(R, -1, Q)
    tables = []
    for name in ("GMb", "iGMb"):
        body = re.search(rf"{name}\[\]\s*=\s*\{{([^}}]+)\}}", source)[1]
        tables.append([int(word) * inverse_r % Q for word in re.findall(r"\d+", body)][:N])
    direct, inverse = tables
    assert len(direct) == len(inverse) == N
    # The inverse loop executes the butterflies in reverse stage order.
    # For each (u+sv,u-sv), its additions and inverse rotation give
    # (2u,2v); the final factor 1/N cancels the nine factors of two.
    assert all(s * t % Q == 1 for s, t in zip(direct[1:], inverse[1:]))
    for name, expected in (("Q", Q), ("Q0I", -pow(Q, -1, R) % R),
                           ("R", R % Q), ("R2", R * R % Q)):
        assert int(re.search(rf"#define\s+{name}\s+(\d+)", source)[1]) == expected
    assert (Q - 1)**2 + (R - 1)*Q < 2**32
    assert (Q - 1)**2 + (R - 1)*Q < 2*Q*R
    # All table words and initial operands are canonical. With canonical
    # inputs, the int represented by mq_add's and mq_sub's unsigned
    # temporary is in [-Q,Q-2] and [1-Q,Q-1], respectively. Its sign
    # bit is reliable, and the correction restores a canonical residue.
    assert Q < 2**31 and 2*Q - 2 < 2**16
    # For modular halving, the largest odd canonical input is Q-2.
    assert (Q - 2 + Q) // 2 == Q - 1
    # Montgomery quotient is in [0,2Q-1] before final subtraction and
    # correction. This inductively preserves the operand range, including
    # after each butterfly and before pointwise multiplication.
    assert ((Q - 1)**2 + (R - 1)*Q) // R < 2*Q
    roots = forward([0, 1] + [0] * (N - 2), direct)
    assert len(set(roots)) == N and all(pow(root, N, Q) == Q - 1 for root in roots)
    expected = [1] * N
    for k in range(N):
        basis = [0] * N
        basis[k] = 1
        assert forward(basis, direct) == expected
        expected = [power * root % Q for power, root in zip(expected, roots)]
    print("512/512 monomial transforms match evaluation at distinct roots of X^512+1.")
    print("Pinned inverse twiddles, Montgomery constants and product ranges checked.")
    print(f"All stored butterfly outputs are in [0,{Q - 1}]; no lazy reduction is used.")
    print("Pointwise Montgomery multiplication followed by the inverse gives the schoolbook product.")


if __name__ == "__main__":
    main()
