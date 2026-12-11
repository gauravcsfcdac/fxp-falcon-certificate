"""Run the pinned upstream range filters on the same public key fixture stream."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "upstream/fxp-falcon-py/falcon_ref"))
from ntrugen_filters import (
    GAMMA_FG_512, GAMMA_FG_UPPER_512, GAMMA_HYBRID, GAMMA_ROOT,
    alpha_hybrid_squared, norm_fft_fg, norm_fft_FG, norm_fft_k,
)


def main():
    print("key,braga_range_checks,max_fg,alpha_hybrid,max_FG,max_root")
    seen = set()
    for line in sys.stdin:
        if not line.startswith("B,"):
            continue
        _, key, *coefficients = line.split(",")
        assert key not in seen and len(coefficients) == 2048
        seen.add(key)
        polys = [list(map(int, coefficients[i::4])) for i in range(4)]
        fg = norm_fft_fg(*polys[:2])
        hybrid = alpha_hybrid_squared(*polys[:2])**0.5
        large = norm_fft_FG(*polys[2:])
        root = norm_fft_k(*polys)
        passes = (fg <= GAMMA_FG_512 and hybrid <= GAMMA_HYBRID
                  and large <= GAMMA_FG_UPPER_512 and root <= GAMMA_ROOT)
        print(f"{key},{int(passes)},{fg:.9f},{hybrid:.9f},{large:.9f},{root:.9f}")
    assert len(seen) == (int(sys.argv[1]) if len(sys.argv) > 1 else 8)


if __name__ == "__main__":
    main()
