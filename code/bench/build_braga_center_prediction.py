"""Instrument unchanged Braga coin comparisons for a small matched sample."""
from pathlib import Path
import sys

from build_admission import replace_once

out = Path(sys.argv[1])
source = (out / "braga-sign.c").read_text()
anchor = "\nstatic int\nBerExp("
source = replace_once(source, anchor, """
static uint64_t trace_fraction, trace_inverse_width;
static int trace_base, trace_offset;
""" + anchor)
anchor = "\t\tif (BerExp(&spc->p, x, ccs)) {"
source = replace_once(source, anchor, """        trace_fraction = (uint64_t)r.v;
        trace_inverse_width = (uint64_t)isigma.v;
        trace_base = s;
        trace_offset = z;
""" + anchor)
anchor = "\treturn (int)(w >> 31);"
source = replace_once(source, anchor, """    fprintf(stderr, "P,%d,%d,%llu,%llu,%llu,%u,%u\\n",
        trace_base, trace_offset, (unsigned long long)trace_fraction,
        (unsigned long long)trace_inverse_width, (unsigned long long)z,
        (unsigned)(w >> 31), (unsigned)((64 - i) / 8));
""" + anchor)
(out / "trace-sign.c").write_text("#include <stdio.h>\n" + source)
source = Path("c/reference_padded_bench.c").read_text()
if len(sys.argv) == 2:
    source = replace_once(source, "trial <= REQUESTS", "trial <= 1")
else:
    coordinates = [tuple(map(int, line.split(",")))
                   for line in Path(sys.argv[2]).read_text().splitlines()]
    conditions = " || ".join(f"(key == {key} && trial == {trial})"
                             for key, trial in coordinates)
    anchor = "            shake256_context rng;\n#if FXP_REFERENCE_REQUESTS > 255"
    source = replace_once(source, anchor, f"            if (!({conditions}))\n"
                          "                continue;\n" + anchor)
anchor = "            int rc = falcon_sign_tree("
source = replace_once(source, anchor, '            fprintf(stderr, "T,%u,%u\\n", key, trial);\n' + anchor)
(out / "trace-bench.c").write_text(source)
