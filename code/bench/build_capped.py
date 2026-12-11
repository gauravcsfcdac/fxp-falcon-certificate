"""Generate a guarded, bounded-attempt Falcon-512 research signer."""
from pathlib import Path
import re

from build_admission import replace_once

STAGES = Path("build/width-stages")
OUT = Path("build/capped")
API = ("falcon_sign_dyn_finish", "falcon_sign_tree_finish")
SIGN = ("Zf_ref(sign_dyn)", "Zf(sign_tree)")


def limited_signer(source, symbol):
    declaration = re.search(rf"\nvoid\n{re.escape(symbol)}\((.*?)\)\n\{{", source, re.S)
    start = declaration.start()
    end = source.index("\n}\n", declaration.end()) + 2
    original = source[start:end]
    bounded = replace_once(original, "\nvoid\n" + symbol, "\nint\nresearch_bounded_" + (
        "dynamic" if symbol == SIGN[0] else "expanded"))
    bounded = replace_once(bounded, "uint8_t *tmp)", "uint8_t *tmp, unsigned *remaining)")
    bounded = replace_once(bounded, "for (;;) {", """while (*remaining > 0) {
        --*remaining;
        research_traversal();
#ifdef FXP_FORCE_NORM_RETRY
        continue;
#endif""")
    bounded = replace_once(bounded, "\t\t\tbreak;", "\t\t\treturn 1;")
    assert bounded.endswith("\n}")
    bounded = bounded[:-2] + "\n    return 0;\n}"
    bounded = replace_once(bounded, "sampler_context spc;", """
#ifdef FXP_BASELINE_SAMPLER
        sampler_context baseline;
        sampler_context *spc = &baseline;
#else
        struct research_sampler_context research = {0};
        sampler_context *spc = &research.sampler;
#endif""")
    bounded = bounded.replace("spc.", "spc->")
    bounded = replace_once(bounded, "samp_ctx = &spc;", """#ifdef FXP_BASELINE_SAMPLER
        samp_ctx = spc;
#else
        samp_ctx = &research;
#endif""")
    bounded = replace_once(bounded, "samp = Zf(sampler);", """#ifdef FXP_BASELINE_SAMPLER
        samp = Zf(sampler);
#else
        samp = research_q56_sampler;
#endif""")
    bounded = replace_once(bounded, "if (do_sign_", "int accepted = do_sign_")
    bounded = replace_once(bounded, "ftmp))\n\t\t{", """ftmp);
#ifndef FXP_BASELINE_SAMPLER
        if (research.invalid)
            return 0;
#endif
        if (accepted) {""")
    declarations = '\n#include "q56_sampler.h"\nextern void research_traversal(void);\n'
    if symbol == SIGN[1]:
        declarations += """#ifdef FXP_REFRESH_TEST
extern int research_refresh_test_reject_norm(void);
#endif
"""
        bounded = replace_once(bounded, """        if (research.invalid)
            return 0;""", """        if (research.invalid) {
#ifdef FXP_REFRESH_NONCE
            return -1;
#else
            return 0;
#endif
        }""")
        bounded = replace_once(bounded, "        if (accepted) {", """#ifdef FXP_REFRESH_TEST
        if (research_refresh_test_reject_norm())
            accepted = 0;
#endif
        if (accepted) {""")
    return source + declarations + bounded + "\n"


def bounded_api(source):
    before = '#include "inner.h"'
    declarations = '''
#include "falcon.h"
#if defined(FXP_REFRESH_NONCE) && !defined(FXP_CERTIFIED_TREE)
#error Refreshed nonce requires certified admission
#endif
#ifdef FXP_CERTIFIED_TREE
#if defined(TEST_REFERENCE) || defined(FXP_BASELINE_SAMPLER)
#error Certified admission requires the bounded Q56 signer
#endif
#include "center_admission.h"
#endif
#ifndef FXP_TRAVERSAL_CAP
#define FXP_TRAVERSAL_CAP 1u
#endif
extern int research_bounded_dynamic(int16_t *, inner_shake256_context *,
    const int8_t *, const int8_t *, const int8_t *, const int8_t *,
    const uint16_t *, unsigned, uint8_t *, unsigned *);
extern int research_bounded_expanded(int16_t *, inner_shake256_context *,
    const fpr *, const uint16_t *, unsigned, uint8_t *, unsigned *);
'''
    source = replace_once(source, before, before + "\n" + declarations)
    for entry, symbol, suffix in zip(API, SIGN, ("dynamic", "expanded")):
        start = source.index("\n" + entry + "(")
        end = source.index("\n}\n", start) + 3
        body = source[start:end]
        body = replace_once(body, "\tuint8_t *es;", """\tuint8_t *es;
    uint8_t candidate[FALCON_SIG_CT_SIZE(9)];
    unsigned remaining = FXP_TRAVERSAL_CAP;""")
        if suffix == "expanded":
            anchor = "\tif (logn != 9 || !research_expanded_admission(expkey, atmp)) {"
            body = replace_once(body, anchor, """#ifdef FXP_CERTIFIED_TREE
    if (logn != 9 || sig_type != FALCON_SIG_COMPRESSED
        || !center_certificate_matches(expkey))
        return FALCON_ERR_FORMAT;
    if (*sig_len < FALCON_SIG_COMPRESSED_MAXSIZE(9))
        return FALCON_ERR_SIZE;
#endif
""" + anchor)
        else:
            anchor = "\tif (logn != 9 || !research_dynamic_admission(f, g, F, G, atmp)) {"
            body = replace_once(body, anchor, """#ifdef FXP_CERTIFIED_TREE
    return FALCON_ERR_FORMAT;
#endif
""" + anchor)
        call = re.search(rf"\t\t{re.escape(symbol)}\((.*?)atmp\);", body, re.S)
        assert call
        bounded = ("\t\tif (!research_bounded_" + suffix + "(" + call[1]
                   + "atmp, &remaining)) {\n"
                   + "\t\t\tset_fpu_cw(oldcw);\n"
                   + ("\t\t\ttimecop_unpoison(atmp, tmp_len-n);\n" if suffix == "expanded" else "")
                   + "\t\t\treturn FALCON_ERR_INTERNAL;\n\t\t}")
        body = replace_once(body, call[0], bounded)
        body = replace_once(body, "\t\tes = sig;\n\t\tes_len = *sig_len;", """\t\tes = candidate;
        es_len = *sig_len < sizeof candidate ? *sig_len : sizeof candidate;""")
        body = replace_once(body, "\t\t*sig_len = u + v;", "\t\tmemcpy(sig, candidate, u + v);\n\t\t*sig_len = u + v;")
        if suffix == "expanded":
            anchor = """			v = Zf(comp_encode)(es + u, es_len - u, sv, logn);
			timecop_unpoison(&v, sizeof v);
			if (v == 0) {
				return FALCON_ERR_SIZE;
			}"""
            body = replace_once(body, anchor, """			v = Zf(comp_encode)(es + u, es_len - u, sv, logn);
#if defined(FXP_CERTIFIED_TREE) && defined(FXP_FORCE_COMPRESSED_RETRY)
            v = 0;
#endif
			timecop_unpoison(&v, sizeof v);
			if (v == 0) {
#ifdef FXP_CERTIFIED_TREE
                continue;
#else
				return FALCON_ERR_SIZE;
#endif
			}""")
        anchor = "\t\t\tv = Zf(comp_encode)(es + u, tu - u, sv, logn);"
        body = replace_once(body, anchor, anchor + """
#ifdef FXP_FORCE_PADDING_RETRY
            v = 0;
#endif""")
        if suffix == "expanded":
            body = replace_once(body, "atmp = align_u64(sv + n);",
                                "atmp = (uint8_t *)align_fpr(sv + n);")
            body = body.replace("tmp_len-n", "tmp_len - (size_t)(atmp - (uint8_t *)tmp)")
        if suffix == "expanded":
            body = replace_once(body, "\n{\n\tunsigned logn;", """\n{
#ifdef FXP_REFRESH_NONCE
    return FALCON_ERR_BADARG;
#else
\tunsigned logn;""")
            body = body.removesuffix("\n}\n") + "\n#endif\n}\n"
        source = source[:start] + body + source[end:]

    begin = source.index("\nint\nfalcon_sign_tree(")
    source = source[:begin] + """
#ifdef FXP_REFRESH_NONCE
#include "refreshed_sign.h"
#endif
""" + source[begin:]
    start = source.index("\nfalcon_sign_tree(")
    end = source.index("\n}\n", start) + 3
    wrapper = source[start:end]
    wrapper = replace_once(wrapper, "\n{\n\tshake256_context hd;", """\n{
#ifdef FXP_REFRESH_NONCE
    return research_sign_refreshed(rng, sig, sig_len, sig_type, expanded_key,
        data, data_len, tmp, tmp_len);
#else
\tshake256_context hd;""")
    wrapper = wrapper.removesuffix("\n}\n") + "\n#endif\n}\n"
    return source[:start] + wrapper + source[end:]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, symbol in zip(("sign_ref_ntru_root.c", "sign.c"), SIGN):
        (OUT / name).write_text(limited_signer((STAGES / name).read_text(), symbol))
    exact = (STAGES / "sign_exact_target.c").read_text()
    (OUT / "sign_exact_target.c").write_text(limited_signer(exact, SIGN[1]))
    spectral = (STAGES / "sign_spectral.c").read_text()
    (OUT / "sign_spectral.c").write_text(limited_signer(spectral, SIGN[1]))
    generic = (STAGES / "sign_spectral_generic.c").read_text()
    (OUT / "sign_spectral_generic.c").write_text(limited_signer(generic, SIGN[1]))
    verify = Path("upstream/fixed-point-c/vrfy.c").read_text()
    (OUT / "vrfy_target.c").write_text(verify + Path("c/target_ntt.inc").read_text())
    (OUT / "falcon.c").write_text(bounded_api((STAGES / "falcon.c").read_text()))


if __name__ == "__main__":
    main()
