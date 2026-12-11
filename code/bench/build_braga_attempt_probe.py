"""Count Braga's actual tree traversals without changing retry decisions."""
from pathlib import Path
import sys

from build_admission import replace_once

upstream = Path("upstream/fixed-point-c/sign.c")
source = upstream.read_text()
# This anchor is unique to the static expanded-tree signing loop.
anchor = "\t\tif (do_sign_tree(samp, samp_ctx, sig,"
source = replace_once(source, anchor, "\t\tresearch_outer_round();\n" + anchor)
Path(sys.argv[1]).write_text("extern void research_outer_round(void);\n" + source)
