"""Generate the research-only signer sources from the pinned C artifact."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "upstream/fixed-point-c"
BUILD = ROOT / "build/admission"


def replace_once(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new)


CALLBACK = """
#include "admission.h"

static int admission_sample(void *context, fpr center, fpr isigma)
{
    struct leaf_admission *result = context;
    (void)center;
    ++result->calls;
    result->out_of_range += !leaf_width_allowed(isigma.v);
    return 0;
}
"""

DYNAMIC = """
int research_dynamic_admission(const int8_t *f, const int8_t *g,
    const int8_t *F, const int8_t *G, void *scratch)
{
    uint16_t target[512] = {0};
    int16_t discarded[512];
    struct leaf_admission result = {0};
    do_sign_dyn(admission_sample, &result, discarded, f, g, F, G,
        target, 9, scratch);
#ifdef FXP_TEST_REJECT_ALL
    result.out_of_range += 1;
#endif
    return result.calls == 1024 && result.out_of_range == 0;
}
"""

EXPANDED = """
int research_expanded_admission(const fpr *key, void *scratch)
{
    uint16_t target[512] = {0};
    int16_t discarded[512];
    struct leaf_admission result = {0};
    do_sign_tree(admission_sample, &result, discarded, key, target, 9, scratch);
#ifdef FXP_TEST_REJECT_ALL
    result.out_of_range += 1;
#endif
    return result.calls == 1024 && result.out_of_range == 0;
}
"""


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    for source, wrapper in (("sign_ref.c", DYNAMIC), ("sign.c", EXPANDED)):
        code = (UPSTREAM / source).read_text()
        (BUILD / source).write_text(code + CALLBACK + wrapper)

    api = (UPSTREAM / "falcon.c").read_text()
    declarations = ("extern int research_dynamic_admission(const int8_t *, const int8_t *, "
                    "const int8_t *, const int8_t *, void *);\n"
                    "extern int research_expanded_admission(const fpr *, void *);\n")
    before = "\t/*\n\t * Hash message to a point.\n\t */"
    for entry, next_entry, check in (
        ("falcon_sign_dyn_finish", "falcon_expand_privkey",
         "!research_dynamic_admission(f, g, F, G, atmp)"),
        ("falcon_sign_tree_finish", "falcon_sign_dyn",
         "!research_expanded_admission(expkey, atmp)"),
    ):
        start = api.index("\n" + entry + "(")
        end = api.index("\n" + next_entry + "(", start + 1)
        section = api[start:end]
        insert = ("\tif (logn != 9 || " + check + ") {\n"
                  "\t\treturn FALCON_ERR_FORMAT;\n\t}\n\n")
        section = replace_once(section, before, insert + before)
        api = api[:start] + section + api[end:]
    include = '#include "inner.h"'
    api = replace_once(api, include, include + "\n" + declarations)
    (BUILD / "falcon.c").write_text(api)


if __name__ == "__main__":
    main()
