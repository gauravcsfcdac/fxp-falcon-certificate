"""Generate diagnostic signer sources and a real-diagonal LDL ablation."""
from pathlib import Path

from build_admission import replace_once

base = Path("build/retries")
out = Path("build/width-stages")
out.mkdir(parents=True, exist_ok=True)
code = (base / "sign.c").read_text()
anchor = "\t\ttree[0] = fpr_mul(fpr_sqrt(g0[0]), fpr_inv_sigma[orig_logn]);"
code = replace_once(code, anchor, anchor + "\n\t\tresearch_width_stage('N', g0[0].v, tree[0].v);")
anchor = "\treturn fpr_mul(fpr_inv(leaf), fpr_mul(fpr_q, fpr_sqr(fpr_inv_sigma[logn_full])));"
code = replace_once(code, anchor, anchor.replace("\treturn ", "\tfpr mirror = ")
                    + "\n\tresearch_width_stage('R', leaf.v, mirror.v);\n\treturn mirror;")
anchor = "\t\t\treturn s + z;"
code = replace_once(code, anchor, "\t\t\tresearch_center_value(mu.v, isigma.v, s + z);\n" + anchor)
anchor = "\tif (Zf(is_short_half)(square_norm, s2tmp, logn)) {"
code = replace_once(code, anchor, "\tresearch_signature_parts(s1tmp, s2tmp, square_norm);\n" + anchor)
prefix = ("extern void research_width_stage(char, __uint128_t, __uint128_t);\n"
          "extern void research_center_value(__uint128_t, __uint128_t, int);\n"
          "#include <stdint.h>\n"
          "extern void research_signature_parts(const int16_t *, const int16_t *, uint32_t);\n")
(out / "sign.c").write_text(prefix + code)
begin = code.index("\n\t/*\n\t * Set the target vector to [hm, 0]")
end = code.index("\n\ttx = t1 + n;", begin)
exact = (code[:begin] + "\n\tresearch_exact_target(t0, t1, hm, b01, b11);"
         + code[end:])
exact = replace_once(exact, '#include "inner.h"', '#include "inner.h"\n#include "exact_target.h"')
exact = replace_once(exact, "\tfpr ni;\n\tuint32_t square_norm",
                     "\tuint32_t square_norm")
exact = replace_once(exact, "\t\tint32_t z;\n\t\tz = (int32_t)fpr_rint(t0[u]);",
    """        int64_t z = fpr_rint(t0[u]);
        if (z < INT16_MIN || z > INT16_MAX)
            return 0;""")
exact = replace_once(exact, "\t\ts2tmp[u] = (int16_t)fpr_rint(t1[u]);",
    """        int64_t z = fpr_rint(t1[u]);
        if (z < INT16_MIN || z > INT16_MAX)
            return 0;
        s2tmp[u] = (int16_t)z;""")
(out / "sign_exact_target.c").write_text(prefix + exact)
anchor = "\n/*\n * Compute the ffLDL tree of an auto-adjoint matrix G."
spectral = replace_once(exact, anchor, '\n#include "spectral_ldl.h"\n' + anchor)
begin = spectral.index("\n\thn = n >> 1;\n\td00 = tmp;")
end = spectral.index("\n}\n", begin)
spectral = spectral[:begin] + """
    if (!research_spectral_root_allowed(g00, logn)
        || !research_spectral_ldl(tree + n, g00, logn, logn, tmp)) {
        tree[0].v = FXP_INVALID_SPECTRAL_TREE;
        return;
    }
    Zf(poly_LDLmv_root_fft)(tree, g00, g01, logn);""" + spectral[end:]
spectral = replace_once(spectral, "\tsize_t n, hn;\n\tfpr *d00;", "\tsize_t n;")
anchor = "int research_expanded_admission(const fpr *key, void *scratch)\n{"
spectral = replace_once(spectral, anchor, anchor + """
    if (key[skoff_tree(9)].v == FXP_INVALID_SPECTRAL_TREE)
        return 0;""")
(out / "sign_spectral.c").write_text(prefix + spectral)
anchor = "static int\ndo_sign_tree("
generic = replace_once(spectral, anchor, '#include "center_walker.h"\n' + anchor)
generic = replace_once(generic,
    "ffSampling_fft_root(samp, samp_ctx, tx, ty, tree, t0, t1, logn, ty + n);",
    "research_center_walk(samp, samp_ctx, tx, ty, tree, t0, t1, logn, logn, 0, ty + n);")
(out / "sign_spectral_generic.c").write_text(prefix + generic)



code = (base / "sign_ref.c").read_text()
anchor = "\t\tleaf = fpr_mul(fpr_sqrt(leaf), fpr_inv_sigma[orig_logn]);"
code = replace_once(code, anchor, "\t\tfpr diag = leaf;\n" + anchor
                    + "\n\t\tresearch_width_stage('D', diag.v, leaf.v);")
(out / "sign_ref.c").write_text(prefix + code)
anchor = "\tZf(poly_LDL_fft)(g00, g01, g11, logn);"
code = replace_once(code, anchor, anchor + """
    if (logn == orig_logn) {
        const fpr q_squared = fpr_of(12289 * 12289);
        for (size_t i = 0; i < hn; ++i) {
            g11[i] = fpr_div(q_squared, g00[i]);
            g11[hn + i] = fpr_zero;
        }
    }""")
(out / "sign_ref_ntru_root.c").write_text(prefix + code)

code = Path("upstream/fixed-point-c/fft.c").read_text()
anchor = "FPC_DIV(mu_re, mu_im, g01_re, g01_im, g00_re, g00_im);"
assert code.count(anchor) == 6
code = code.replace(anchor, """if (g00_im.v == 0) {
                mu_re = fpr_div(g01_re, g00_re);
                mu_im = fpr_div(g01_im, g00_re);
            } else {
                research_nonreal_diagonal();
                FPC_DIV(mu_re, mu_im, g01_re, g01_im, g00_re, g00_im);
            }""")
(out / "fft.c").write_text("extern void research_nonreal_diagonal(void);\n" + code)

projected = Path("upstream/fixed-point-c/fft.c").read_text()
assert projected.count(anchor) == 6
projected = projected.replace(anchor, """(void)g00_im; /* Exact Gram diagonal is self-adjoint. */
            mu_re = fpr_div(g01_re, g00_re);
            mu_im = fpr_div(g01_im, g00_re);""")
(out / "fft_projected.c").write_text(projected)

api = (base / "falcon.c").read_text()
for token in ("Zf_ref(sign_dyn)", "Zf(sign_tree)"):
    anchor = "\t\t" + token + "(sv,"
    api = replace_once(api, anchor, "\t\tresearch_target(hm);\n" + anchor)
(out / "falcon.c").write_text("#include <stdint.h>\nextern void research_target(const uint16_t *);\n" + api)

arithmetic = Path("upstream/fixed-point-c/fpr.c").read_text()
assert arithmetic.count("clz(tmp)") == 2
arithmetic = arithmetic.replace("clz(tmp)", "clz(tmp | (uint64_t)(tmp == 0))")
(out / "fpr_defined.c").write_text(arithmetic)
