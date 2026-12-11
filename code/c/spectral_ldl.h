#ifndef FXP_SPECTRAL_LDL_H
#define FXP_SPECTRAL_LDL_H

/* Left subtree of an auto-adjoint positive real spectrum.
 * Work requires fewer than 3*n elements, with n = 2^logn. */
#define FXP_INVALID_SPECTRAL_TREE ((__uint128_t)1 << 127)

static int research_spectral_root_allowed(const fpr *spectrum, unsigned logn)
{
    const unsigned half = 1u << (logn - 1);
    const __uint128_t lower = (__uint128_t)512 << 64;
    const __uint128_t upper = (__uint128_t)262144 << 64;
    for (unsigned i = 0; i < half; ++i)
        if (spectrum[i].v < lower || spectrum[i].v > upper)
            return 0;
    return 1;
}

static int research_spectral_ldl(fpr *tree, const fpr *spectrum,
    unsigned logn, unsigned original_logn, fpr *work)
{
    if (logn == 1) {
        if (spectrum[0].v < ((__uint128_t)8192 << 64)
            || spectrum[0].v > ((__uint128_t)16823 << 64))
            return 0;
        tree[0] = fpr_mul(fpr_sqrt(spectrum[0]), fpr_inv_sigma[original_logn]);
        research_width_stage('N', spectrum[0].v, tree[0].v);
        return 1;
    }
    size_t half = (size_t)1 << (logn - 1), quarter = half >> 1;
    fpr *mean = work, *difference = mean + half, *harmonic = difference + half;
    Zf(poly_split_fft)(mean, difference, spectrum, logn);
    for (size_t i = 0; i < quarter; ++i) {
        tree[i] = fpr_div(difference[i], mean[i]);
        tree[i + quarter] = fpr_neg(fpr_div(difference[i + quarter], mean[i]));
        fpr product = fpr_mul(spectrum[2 * i], spectrum[2 * i + 1]);
        harmonic[i] = fpr_div(product, mean[i]);
        harmonic[i + quarter] = fpr_zero;
    }
    fpr *next = harmonic + half;
    return research_spectral_ldl(tree + half, mean, logn - 1, original_logn, next)
        && research_spectral_ldl(tree + half + ffLDL_treesize(logn - 2),
        harmonic, logn - 1, original_logn, next);
}
#endif
