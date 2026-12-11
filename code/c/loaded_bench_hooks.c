#include <stdint.h>

void research_traversal(void) {}
#ifdef FXP_REFERENCE_ATTEMPT_PROBE
extern void research_record_attempt(void);
void research_outer_round(void) { research_record_attempt(); }
#else
void research_outer_round(void) {}
#endif
void research_leaf_call(__uint128_t width) { (void)width; }
void research_width_stage(char stage, __uint128_t input, __uint128_t output)
{ (void)stage; (void)input; (void)output; }
void research_target(const uint16_t *target) { (void)target; }
void research_center_value(__uint128_t center, __uint128_t width, int result)
{ (void)center; (void)width; (void)result; }
void research_signature_parts(const int16_t *left, const int16_t *right, uint32_t norm)
{ (void)left; (void)right; (void)norm; }
