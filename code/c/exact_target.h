#ifndef FXP_EXACT_TARGET_H
#define FXP_EXACT_TARGET_H

enum { FXP_TARGET_N = 512, FXP_TARGET_LOGN = 9, FXP_TARGET_Q = 12289 };

/* Split 2^64 = scale*q + remainder. For a canonical residue the
 * correction fits in 32 bits and division is by a compile-time constant.
 * This avoids the variable-time compiler helper for 128-bit division. */
static inline uint64_t target_q64(uint16_t residue)
{
    const uint64_t scale = UINT64_MAX / FXP_TARGET_Q;
    const uint32_t remainder = UINT64_MAX % FXP_TARGET_Q + 1;
    uint32_t correction = (uint32_t)residue * remainder + FXP_TARGET_Q / 2;
    return (uint64_t)residue * scale + correction / FXP_TARGET_Q;
}

static uint16_t target_mod_q(int64_t value)
{
    int64_t residue = value % FXP_TARGET_Q;
    residue += (int64_t)FXP_TARGET_Q * (residue < 0);
    return (uint16_t)residue;
}

#ifdef FXP_TARGET_NTT
extern void research_target_residues(uint16_t *, uint16_t *, const uint16_t *);
#else
static void research_target_residues(uint16_t *a, uint16_t *b, const uint16_t *hm)
{
    int64_t x[FXP_TARGET_N] = {0}, y[FXP_TARGET_N] = {0};
    for (unsigned i = 0; i < FXP_TARGET_N; ++i) {
        for (unsigned j = 0; j < FXP_TARGET_N - i; ++j) {
            x[i + j] += (int64_t)a[i] * hm[j];
            y[i + j] += (int64_t)b[i] * hm[j];
        }
        for (unsigned j = FXP_TARGET_N - i; j < FXP_TARGET_N; ++j) {
            x[i + j - FXP_TARGET_N] -= (int64_t)a[i] * hm[j];
            y[i + j - FXP_TARGET_N] -= (int64_t)b[i] * hm[j];
        }
    }
    for (unsigned i = 0; i < FXP_TARGET_N; ++i) {
        a[i] = target_mod_q(x[i]);
        b[i] = target_mod_q(y[i]);
    }
}
#endif

/* Applies to internally expanded keys containing Q64 FFTs of signed bytes. */
static void research_exact_target(fpr *t0, fpr *t1, const uint16_t *hm,
    const fpr *b01, const fpr *b11)
{
    fpr f[FXP_TARGET_N], F[FXP_TARGET_N];
    uint16_t x[FXP_TARGET_N], y[FXP_TARGET_N];
    memcpy(f, b01, sizeof f);
    memcpy(F, b11, sizeof F);
    Zf(iFFT)(f, FXP_TARGET_LOGN);
    Zf(iFFT)(F, FXP_TARGET_LOGN);
    for (unsigned i = 0; i < FXP_TARGET_N; ++i) {
        x[i] = target_mod_q(fpr_rint(F[i]));
        y[i] = target_mod_q(-fpr_rint(f[i]));
    }
    research_target_residues(x, y, hm);
    for (unsigned i = 0; i < FXP_TARGET_N; ++i) {
        t0[i].v = target_q64(x[i]);
        t1[i].v = target_q64(y[i]);
    }
    Zf(FFT)(t0, FXP_TARGET_LOGN);
    Zf(FFT)(t1, FXP_TARGET_LOGN);
}
#endif
