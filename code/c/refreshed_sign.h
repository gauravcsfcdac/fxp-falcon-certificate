#ifndef FXP_REFRESHED_SIGN_H
#define FXP_REFRESHED_SIGN_H

#ifdef FXP_LOADED_KEY
#include <sys/mman.h>
#include "loaded_signer.h"
#endif

#ifdef FXP_PADDED_TRACE
extern void research_padded_rejection(void);
#endif

#ifdef FXP_REFRESH_TEST
extern void research_refresh_test_attempt(const uint8_t *, const uint16_t *);
extern int research_refresh_test_reject_encoding(void);
#endif

/* Owns the message and RNG for the full retry loop. */
static int research_sign_with_tree(shake256_context *rng,
    void *sig, size_t *sig_len, int sig_type, const fpr *key, int verify_key,
    const void *data, size_t data_len, void *tmp, size_t tmp_len)
{
    enum { LOGN = 9, N = 1 << LOGN, PREFIX = 41 };
#ifdef FXP_PADDED_PILOT
    enum { FORMAT = FALCON_SIG_PADDED, CAPACITY = FALCON_SIG_PADDED_SIZE(LOGN) };
#else
    enum { FORMAT = FALCON_SIG_COMPRESSED, CAPACITY = FALCON_SIG_COMPRESSED_MAXSIZE(LOGN) };
#endif
    if (sig_type != FORMAT)
        return FALCON_ERR_FORMAT;
    if (tmp_len < FALCON_TMPSIZE_SIGNTREE(LOGN) || *sig_len < CAPACITY)
        return FALCON_ERR_SIZE;
    uint16_t *target = (uint16_t *)align_u16(tmp);
    uint8_t *work = (uint8_t *)align_fpr(target + N);
    if (verify_key && (!center_certificate_matches(key) || !research_expanded_admission(key, work)))
        return FALCON_ERR_FORMAT;

    size_t work_len = tmp_len - (size_t)(work - (uint8_t *)tmp);
    uint8_t candidate[CAPACITY];
    candidate[0] = 0x30 + LOGN;
    for (unsigned attempt = 0; attempt < FXP_TRAVERSAL_CAP; ++attempt) {
        shake256_context hash;
        int err = falcon_sign_start(rng, candidate + 1, &hash);
        if (err != 0)
            return err;
        shake256_inject(&hash, data, data_len);
        shake256_flip(&hash);
        Zf(hash_to_point_vartime)((inner_shake256_context *)&hash, target, LOGN);
#ifdef FXP_REFRESH_TEST
        research_refresh_test_attempt(candidate + 1, target);
#endif
        research_outer_round();
        research_target(target);
        timecop_poison(work, work_len);
        unsigned oldcw = set_fpu_cw(2);
        unsigned one = 1;
        int16_t *result = (int16_t *)target;
        int accepted = research_bounded_expanded(result, (inner_shake256_context *)rng,
            key, target, LOGN, work, &one);
        set_fpu_cw(oldcw);
        timecop_unpoison(work, work_len);
        if (accepted < 0)
            return FALCON_ERR_INTERNAL;
        if (accepted == 0)
            continue;
        size_t len = Zf(comp_encode)(candidate + PREFIX, sizeof candidate - PREFIX, result, LOGN);
#ifdef FXP_REFRESH_TEST
        if (research_refresh_test_reject_encoding())
            len = 0;
#endif
        timecop_unpoison(&len, sizeof len);
        if (len == 0) {
#ifdef FXP_PADDED_TRACE
            research_padded_rejection();
#endif
            continue;
        }
#ifdef FXP_PADDED_PILOT
        memset(candidate + PREFIX + len, 0, sizeof candidate - PREFIX - len);
        len = sizeof candidate - PREFIX;
#endif
        memcpy(sig, candidate, PREFIX + len);
        *sig_len = PREFIX + len;
        return 0;
    }
    return FALCON_ERR_INTERNAL;
}

static int research_sign_refreshed(shake256_context *rng,
    void *sig, size_t *sig_len, int sig_type, const void *expanded_key,
    const void *data, size_t data_len, void *tmp, size_t tmp_len)
{
    if (*(const uint8_t *)expanded_key != 9)
        return FALCON_ERR_FORMAT;
    const fpr *key = align_fpr((uint8_t *)expanded_key + 1);
    return research_sign_with_tree(rng, sig, sig_len, sig_type, key, 1,
        data, data_len, tmp, tmp_len);
}

#ifdef FXP_LOADED_KEY
struct fxp_loaded_key {
    fpr words[FXP_CENTER_WORDS];
};

int fxp_load_key(fxp_loaded_key **out, const void *expanded, size_t expanded_len,
    void *scratch, size_t scratch_len)
{
    enum { LOGN = 9, N = 1 << LOGN };
    if (out == NULL || expanded == NULL || scratch == NULL)
        return FALCON_ERR_BADARG;
    *out = NULL;
    if (expanded_len != FALCON_EXPANDEDKEY_SIZE(LOGN)
        || scratch_len < FALCON_TMPSIZE_SIGNTREE(LOGN))
        return FALCON_ERR_SIZE;
    if (*(const uint8_t *)expanded != LOGN)
        return FALCON_ERR_FORMAT;
    fxp_loaded_key *key = mmap(NULL, sizeof *key, PROT_READ | PROT_WRITE,
        MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (key == MAP_FAILED)
        return FALCON_ERR_INTERNAL;
    const fpr *source = align_fpr((uint8_t *)expanded + 1);
    memcpy(key->words, source, sizeof key->words);
    uint8_t *work = (uint8_t *)align_fpr((uint16_t *)align_u16(scratch) + N);
    int result = FALCON_ERR_FORMAT;
    if (center_certificate_matches(key->words)
        && research_expanded_admission(key->words, work)) {
        if (mprotect(key, sizeof *key, PROT_READ) == 0) {
            *out = key;
            return 0;
        }
        result = FALCON_ERR_INTERNAL;
    }
    munmap(key, sizeof *key);
    return result;
}

void fxp_unload_key(fxp_loaded_key *key)
{
    if (key != NULL)
        munmap(key, sizeof *key);
}

int fxp_sign_loaded(shake256_context *rng, void *signature, size_t *signature_len,
    int format, const fxp_loaded_key *key, const void *message, size_t message_len,
    void *scratch, size_t scratch_len)
{
    if (key == NULL)
        return FALCON_ERR_BADARG;
    return research_sign_with_tree(rng, signature, signature_len, format,
        key->words, 0, message, message_len, scratch, scratch_len);
}
#endif

#endif
