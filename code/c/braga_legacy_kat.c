/* Reuse the pinned legacy KAT with independently selected expansion code. */
#define main braga_full_test_main
#include "test_falcon.c"
#undef main

#if !DO_NIST_TESTS
#error "Legacy KAT requires a compatible Falcon build"
#endif

int main(void)
{
    test_nist_KAT(9, "a57400cbaee7109358859a56c735a3cf048a9da2");
    return 0;
}
