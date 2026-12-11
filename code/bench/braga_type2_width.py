"""Measure Type 2 widths from Braga C tree-probe output on stdin."""
import sys
from pathlib import Path
from types import SimpleNamespace

import mpmath as mp

sys.path.insert(0, str(Path(__file__).resolve().parents[1] /
                       "upstream/fxp-falcon-py/experiments"))
import _path_setup  # noqa: F401
from _precision_ref import _fxr_to_mp, _gram_from_B_mp
from bench_ffsampling_precision import build_fxp_tree_at_p_selfconsistent, build_mp_tree
from fxp_constants_p63 import INV_SIGMA_FXR_BY_N


def relative_errors(reference, stored, sigma):
    if len(reference[1]) == 3:
        for exact_child, stored_child in zip(reference[1:], stored[1:]):
            yield from relative_errors(exact_child, stored_child, sigma)
        return
    for diagonal, (dss, _) in zip(reference[1:], stored[1:]):
        exact_width = sigma / mp.sqrt(diagonal[0].real)
        stored_width = 1 / mp.sqrt(2 * _fxr_to_mp(dss))
        # Two scalar draws share each width.
        yield from (abs(stored_width / exact_width - 1),) * 2


def main():
    print("key,max_relative_width,rms_relative_width,model_scale_rms")
    with mp.workprec(256):
        for line in sys.stdin:
            if not line.startswith("B,"):
                continue
            _, index, *words = line.strip().split(",")
            f, g, F, G = [list(map(int, words[i::4])) for i in range(4)]
            sk = SimpleNamespace(f=f, g=g, F=F, G=G, n=512)
            basis = [[g, [-x for x in f]], [G, [-x for x in F]]]
            reference = build_mp_tree(_gram_from_B_mp(basis, sk.n), sk, 12289)
            try:
                stored = build_fxp_tree_at_p_selfconsistent(sk, 63, None)
            except AssertionError as error:
                print(f"{index},,, # Type 2 assertion: {error}")
                continue
            # Match the exact scale in oracle/tree_certificate.py for C.
            sigma = mp.mpf(2)**64 / 0x018B6C2DE64C7CA6
            errors = list(relative_errors(reference, stored, sigma))
            assert len(errors) == 1024
            rms = mp.sqrt(mp.fsum(error**2 for error in errors) / len(errors))
            model_sigma = 1 / _fxr_to_mp(INV_SIGMA_FXR_BY_N[sk.n])
            model_errors = list(relative_errors(reference, stored, model_sigma))
            model_rms = mp.sqrt(mp.fsum(error**2 for error in model_errors) / len(errors))
            print(f"{index},{mp.nstr(max(errors), 12)},{mp.nstr(rms, 12)},"
                  f"{mp.nstr(model_rms, 12)}")


if __name__ == "__main__":
    main()
