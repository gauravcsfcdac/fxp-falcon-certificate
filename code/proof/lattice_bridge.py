"""Forward transfer from the fixed-nonce lattice Gaussian to exact ffSampling."""
from fractions import Fraction as F
from pathlib import Path
import sys

from bounds import ln2_interval
from retry_budget import REQUESTS

SPAN_BUDGET = F("2e-12")
ORDER = 3072


def main():
    path = Path(sys.argv[1])
    spans = {}
    for line in path.read_text().splitlines():
        if line.startswith("normalizer-span,"):
            _, key, value = line.split(",")
            assert int(key) not in spans
            spans[int(key)] = F(value)
    assert spans and all(0 <= v <= SPAN_BUDGET for v in spans.values())

    # For a log-density ratio of range at most r, every exponential
    # tilt has variance at most r²/4. Integrating the curvature gives
    # D_order <= order*r²/8. Convert the transcript moment to bits.
    ln2_lower, _ = ln2_interval()
    moment_bits = REQUESTS * (ORDER - 1) * SPAN_BUDGET**2 / (8 * ln2_lower)
    assert moment_bits < F("0.041")
    for security in (120, 128):
        loss = F(security, ORDER) + moment_bits
        assert loss < F("0.084")
        print(f"Lattice event 2^-{security}: exact ffSampling transfer costs "
              f"at most {float(loss):.9f} bits before implementation transfer.")
    print(f"{len(spans)} profiles satisfy log normalizer span <= {float(SPAN_BUDGET):.1e}.")
    print(f"Order {ORDER}, moment contribution <= {float(moment_bits):.9f} bits.")
    print("Applies with the same nonce, target and compressed acceptance predicate.")


if __name__ == "__main__":
    main()
