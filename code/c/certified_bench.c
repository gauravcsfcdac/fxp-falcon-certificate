#include "capped_bench.c"
#include <assert.h>

#ifdef FXP_PADDED_PILOT
enum { TEST_FORMAT = FALCON_SIG_PADDED, REJECT_FORMAT = FALCON_SIG_COMPRESSED };
#else
enum { TEST_FORMAT = FALCON_SIG_COMPRESSED, REJECT_FORMAT = FALCON_SIG_PADDED };
#endif

#ifdef FXP_REFRESH_TEST
static unsigned norm_rejections, encoding_rejections, attempts_seen;
static const uint8_t *test_message;
static size_t test_message_len;
static shake256_context expected_rng;
static uint8_t last_nonce[40];

void research_refresh_test_attempt(const uint8_t *nonce, const uint16_t *target)
{
    uint8_t expected_nonce[40], attempt_seed[56];
    shake256_extract(&expected_rng, expected_nonce, sizeof expected_nonce);
    assert(memcmp(nonce, expected_nonce, sizeof expected_nonce) == 0);
    shake256_extract(&expected_rng, attempt_seed, sizeof attempt_seed);
    if (attempts_seen != 0)
        assert(memcmp(nonce, last_nonce, sizeof last_nonce) != 0);
    memcpy(last_nonce, nonce, sizeof last_nonce);
    ++attempts_seen;

    shake256_context hash;
    shake256_init(&hash);
    shake256_inject(&hash, nonce, sizeof expected_nonce);
    shake256_inject(&hash, test_message, test_message_len);
    shake256_flip(&hash);
    for (size_t i = 0; i < (1u << LOGN);) {
        uint8_t bytes[2];
        shake256_extract(&hash, bytes, sizeof bytes);
        unsigned value = 256u * bytes[0] + bytes[1];
        if (value < 5u * 12289u)
            assert(target[i++] == value % 12289u);
    }
}

int research_refresh_test_reject_norm(void)
{
    if (norm_rejections == 0)
        return 0;
    --norm_rejections;
    return 1;
}

int research_refresh_test_reject_encoding(void)
{
    if (encoding_rejections == 0)
        return 0;
    --encoding_rejections;
    return 1;
}
#endif

static void check(unsigned key, const char *label, int type, int dynamic, int expected)
{
    uint8_t sig[FALCON_SIG_CT_SIZE(LOGN)];
    const uint8_t message[] = {'C', 'E', 'R', 'T', key};
    shake256_context rng;
    shake256_init_prng_from_seed(&rng, message, sizeof message);
    size_t len = sizeof sig;
    memset(sig, 0xA5, len);
    uint8_t *work = scratch + key + 1;
    size_t work_len = sizeof scratch - key - 1;
    traversals = 0;
#ifdef FXP_REFRESH_TEST
    unsigned forced = norm_rejections + encoding_rejections;
    attempts_seen = 0;
    test_message = message;
    test_message_len = sizeof message;
    expected_rng = rng;
#endif
    int result = dynamic
        ? falcon_sign_dyn(&rng, sig, &len, type, private_key, sizeof private_key,
            message, sizeof message, scratch, sizeof scratch)
        : falcon_sign_tree(&rng, sig, &len, type, expanded, message,
            sizeof message, work, work_len);
    assert(result == expected);
    if (result == 0) {
#ifdef FXP_PADDED_PILOT
        assert(len == FALCON_SIG_PADDED_SIZE(LOGN));
#endif
        assert(traversals > 0 && traversals <= FXP_TRAVERSAL_CAP);
        assert(falcon_verify(sig, len, type, public_key, sizeof public_key,
            message, sizeof message, scratch, sizeof scratch) == 0);
    } else {
        assert(traversals == (expected == FALCON_ERR_INTERNAL ? FXP_TRAVERSAL_CAP : 0));
        assert(len == sizeof sig);
        for (size_t i = 0; i < len; ++i)
            assert(sig[i] == 0xA5);
    }
#ifdef FXP_REFRESH_TEST
    assert(attempts_seen == traversals);
    assert(norm_rejections == 0 && encoding_rejections == 0);
    if (!dynamic) {
        uint8_t actual_next[32], expected_next[32];
        shake256_extract(&rng, actual_next, sizeof actual_next);
        shake256_extract(&expected_rng, expected_next, sizeof expected_next);
        assert(memcmp(actual_next, expected_next, sizeof actual_next) == 0);
    }
    if (result == 0) {
        assert(attempts_seen > forced);
        assert(memcmp(sig + 1, last_nonce, sizeof last_nonce) == 0);
    }
#endif
    printf("key=%u %s status=%d traversals=%u\n", key, label, result, traversals);
}

int main(void)
{
    for (unsigned key = 0; key < 5; ++key) {
        const uint8_t seed[] = {'Q', '6', '4', 'L', key};
        shake256_context rng;
        shake256_init_prng_from_seed(&rng, seed, sizeof seed);
        assert(falcon_keygen_make(&rng, LOGN, private_key, sizeof private_key,
            public_key, sizeof public_key, scratch, sizeof scratch) == 0);
        assert(falcon_expand_privkey(expanded, sizeof expanded, private_key,
            sizeof private_key, scratch, sizeof scratch) == 0);
        if (key == 4) {
            check(key, "unlisted", TEST_FORMAT, 0, FALCON_ERR_FORMAT);
            break;
        }
#ifdef FXP_FORCE_COMPRESSED_RETRY
        check(key, "forced encoding rejection", TEST_FORMAT, 0, FALCON_ERR_INTERNAL);
#else
        check(key, "listed", TEST_FORMAT, 0, 0);
#endif
#ifdef FXP_REFRESH_TEST
        norm_rejections = 1;
        check(key, "norm retry then success", TEST_FORMAT, 0, 0);
        encoding_rejections = 1;
        check(key, "encoding retry then success", TEST_FORMAT, 0, 0);
        norm_rejections = FXP_TRAVERSAL_CAP;
        check(key, "norm cap exhausted", TEST_FORMAT, 0, FALCON_ERR_INTERNAL);
        encoding_rejections = FXP_TRAVERSAL_CAP;
        check(key, "encoding cap exhausted", TEST_FORMAT, 0, FALCON_ERR_INTERNAL);
        norm_rejections = FXP_TRAVERSAL_CAP - 1;
        encoding_rejections = 1;
        check(key, "mixed cap exhausted", TEST_FORMAT, 0, FALCON_ERR_INTERNAL);
#endif
        uint8_t *basis = (uint8_t *)(((uintptr_t)(expanded + 1) + 15) & ~(uintptr_t)15);
        basis[0] ^= 1;
        check(key, "altered basis", TEST_FORMAT, 0, FALCON_ERR_FORMAT);
        basis[0] ^= 1;
        basis[4 * 512 * 16] ^= 1;
        check(key, "altered tree", TEST_FORMAT, 0, FALCON_ERR_FORMAT);
        basis[4 * 512 * 16] ^= 1;
        check(key, "other format", REJECT_FORMAT, 0, FALCON_ERR_FORMAT);
        check(key, "dynamic", FALCON_SIG_COMPRESSED, 1, FALCON_ERR_FORMAT);
    }
#ifdef FXP_REFRESH_NONCE
    shake256_context unused = {0};
    uint8_t nonce[40] = {0}, sig[FALCON_SIG_COMPRESSED_MAXSIZE(LOGN)];
    size_t sig_len = sizeof sig;
    assert(falcon_sign_tree_finish(&unused, sig, &sig_len, FALCON_SIG_COMPRESSED,
        expanded, &unused, nonce, scratch, sizeof scratch) == FALCON_ERR_BADARG);
    puts("streaming finish rejected in refreshed build");
#endif
}
