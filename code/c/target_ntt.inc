/* Appended to pinned vrfy.c to share the scalar NTT. */
void research_target_residues(uint16_t *x, uint16_t *y, const uint16_t *hm)
{
    enum { LOGN = 9, N = 512 };
    uint16_t target[N];
    memcpy(target, hm, sizeof target);
    Zf(to_ntt_monty)(target, LOGN);
    mq_NTT(x, LOGN);
    mq_NTT(y, LOGN);
    mq_poly_montymul_ntt(x, target, LOGN);
    mq_poly_montymul_ntt(y, target, LOGN);
    mq_iNTT(x, LOGN);
    mq_iNTT(y, LOGN);
}
