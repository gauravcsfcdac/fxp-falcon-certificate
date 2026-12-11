	.text
	.syntax unified
	.eabi_attribute	67, "2.09"	@ Tag_conformance
	.cpu	cortex-m4
	.eabi_attribute	6, 13	@ Tag_CPU_arch
	.eabi_attribute	7, 77	@ Tag_CPU_arch_profile
	.eabi_attribute	8, 0	@ Tag_ARM_ISA_use
	.eabi_attribute	9, 2	@ Tag_THUMB_ISA_use
	.eabi_attribute	34, 0	@ Tag_CPU_unaligned_access
	.eabi_attribute	17, 1	@ Tag_ABI_PCS_GOT_use
	.eabi_attribute	20, 1	@ Tag_ABI_FP_denormal
	.eabi_attribute	21, 0	@ Tag_ABI_FP_exceptions
	.eabi_attribute	23, 3	@ Tag_ABI_FP_number_model
	.eabi_attribute	24, 1	@ Tag_ABI_align_needed
	.eabi_attribute	25, 1	@ Tag_ABI_align_preserved
	.eabi_attribute	38, 1	@ Tag_ABI_FP_16bit_format
	.eabi_attribute	18, 4	@ Tag_ABI_PCS_wchar_t
	.eabi_attribute	26, 2	@ Tag_ABI_enum_size
	.eabi_attribute	14, 0	@ Tag_ABI_PCS_R9_use
	.file	"-"
	.globl	fxp_mul63_cortex_m4             @ -- Begin function fxp_mul63_cortex_m4
	.p2align	2
	.type	fxp_mul63_cortex_m4,%function
	.code	16                              @ @fxp_mul63_cortex_m4
	.thumb_func
fxp_mul63_cortex_m4:
	.fnstart
@ %bb.0:
	.save	{r4, r5, r6, r7, lr}
	push	{r4, r5, r6, r7, lr}
	.setfp	r7, sp, #12
	add	r7, sp, #12
	.save	{r8, r9, r11}
	push.w	{r8, r9, r11}
	umull	r12, lr, r2, r0
	umull	r2, r12, r2, r1
	umull	r1, r6, r3, r1
	adds.w	r5, lr, r2
	adcs.w	r1, r1, r12
	umull	r9, r8, r3, r0
	mov	r2, r5
	mov	r4, r1
	umlal	r2, r4, r3, r0
	adc	r0, r6, #0
	adds.w	r3, r5, r9
	adcs.w	r1, r1, r8
	adc	r0, r0, #0
	lsls	r0, r0, #1
	orr.w	r1, r0, r4, lsr #31
	lsls	r0, r4, #1
	orr.w	r0, r0, r2, lsr #31
	pop.w	{r8, r9, r11}
	pop	{r4, r5, r6, r7, pc}
.Lfunc_end0:
	.size	fxp_mul63_cortex_m4, .Lfunc_end0-fxp_mul63_cortex_m4
	.cantunwind
	.fnend
                                        @ -- End function
	.ident	"Ubuntu clang version 18.1.3 (1ubuntu1)"
	.section	".note.GNU-stack","",%progbits
	.addrsig
	.eabi_attribute	30, 2	@ Tag_ABI_optimization_goals
