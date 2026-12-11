#ifndef FXP_CENTER_WALKER_H
#define FXP_CENTER_WALKER_H

/* Scalar expanded-key traversal with separate split, merge, and correction.
 * tmp needs 2*(1<<logn) fpr words. Mirror subtrees reverse the children
 * and negate L; the root shares one stored subtree across both halves. */
static void research_center_walk(samplerZ sample, void *ctx, fpr *z0, fpr *z1,
    const fpr *tree, const fpr *t0, const fpr *t1, unsigned logn,
    unsigned original_logn, int mirror, fpr *tmp)
{
    if (logn == 0) {
        fpr width = mirror ? compute_mirror_leaf(tree[0], original_logn) : tree[0];
        z0[0] = fpr_of(sample(ctx, t0[0], width));
        z1[0] = fpr_of(sample(ctx, t1[0], width));
        return;
    }
    size_t n = (size_t)1 << logn, half = n >> 1;
    const fpr *left = tree + n, *right = left;
    int right_mirror = 1;
    if (logn != original_logn) {
        right += ffLDL_treesize(logn - 1);
        if (mirror) {
            const fpr *swap = left;
            left = right;
            right = swap;
        }
        right_mirror = mirror;
    }

    Zf(poly_split_fft)(z1, z1 + half, t1, logn);
    research_center_walk(sample, ctx, tmp, tmp + half, right, z1, z1 + half,
        logn - 1, original_logn, right_mirror, tmp + n);
    Zf(poly_merge_fft)(z1, tmp, tmp + half, logn);

    memcpy(tmp, t1, n * sizeof *tmp);
    Zf(poly_sub)(tmp, z1, logn);
    Zf(poly_mul_fft)(tmp, tree, logn);
    if (mirror)
        Zf(poly_neg)(tmp, logn);
    Zf(poly_add)(tmp, t0, logn);
    Zf(poly_split_fft)(z0, z0 + half, tmp, logn);
    research_center_walk(sample, ctx, tmp, tmp + half, left, z0, z0 + half,
        logn - 1, original_logn, mirror, tmp + n);
    Zf(poly_merge_fft)(z0, tmp, tmp + half, logn);
}
#endif
