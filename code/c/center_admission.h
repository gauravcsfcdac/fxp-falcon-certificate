#ifndef FXP_CENTER_ADMISSION_H
#define FXP_CENTER_ADMISSION_H

#include "center_allowlist.inc"

enum { FXP_CENTER_WORDS = 4 * 512 + 512 + 9 * 256 };

static int center_certificate_matches(const fpr *expanded_basis)
{
    static const char domain[] = "fxp-falcon center certificate v1";
    shake256_context hash;
    uint8_t digest[32];
    shake256_init(&hash);
    shake256_inject(&hash, domain, sizeof domain - 1);
    for (unsigned i = 0; i < FXP_CENTER_WORDS; ++i) {
        uint8_t encoded[16];
        uint128_t raw = expanded_basis[i].v;
        for (unsigned j = 0; j < sizeof encoded; ++j) {
            encoded[j] = (uint8_t)raw;
            raw >>= 8;
        }
        shake256_inject(&hash, encoded, sizeof encoded);
    }
    shake256_flip(&hash);
    shake256_extract(&hash, digest, sizeof digest);
    for (size_t i = 0; i < sizeof center_allowlist / sizeof center_allowlist[0]; ++i) {
        if (memcmp(digest, center_allowlist[i], sizeof digest) == 0)
            return 1;
    }
    return 0;
}
#endif
