#ifndef FXP_LOADED_SIGNER_H
#define FXP_LOADED_SIGNER_H

#include "falcon.h"

/* Linux research API. A successful load owns a protected copy.
 * Keep the handle alive throughout each call. RNG and scratch are per caller. */
typedef struct fxp_loaded_key fxp_loaded_key;

int fxp_load_key(fxp_loaded_key **out, const void *expanded, size_t expanded_len,
    void *scratch, size_t scratch_len);
void fxp_unload_key(fxp_loaded_key *key);
int fxp_sign_loaded(shake256_context *rng, void *signature, size_t *signature_len,
    int format, const fxp_loaded_key *key, const void *message, size_t message_len,
    void *scratch, size_t scratch_len);

#endif
