# FFT width investigation

## Stage attribution

The expanded key's stored reciprocal widths were already about 1.79e-12 away from the sorted 256-bit reference. Local normalization contributed at most 1.71e-16 and mirror reconstruction at most 3.85e-17 on this sample. That put the main investigation upstream, in the Gram matrix and LDL arithmetic. [Pinned stage measurements](width-stages-pinned.log)

## Variant selection

Direct division by an exactly real diagonal avoided forming the reciprocal of its squared magnitude. It improved the observed widths but triggered 52,257 complex-division fallbacks when the stored diagonal carried a nonzero imaginary rounding residual. The exact Gram diagonal is real by self-adjointness. Projecting onto that real component, and computing the dynamic root's second diagonal as q²/g00, was the next ablation. The projection applies only at the fixed-point LDL division sites. [Direct real division](width-stages-real-ldl.log) · [NTRU root with fallback](width-stages-real-ldl-ntru-root.log)

The projected LDL with the NTRU root gave the smallest observed errors. Across 12 test keys, sorted standard-deviation discrepancies were at most 2.895e-16 in dynamic mode and 4.767e-16 in expanded mode. These numerical results select the next research baseline. This is an ablation in build-directory source copies. A proof must account for division rounding, the real projection, center errors and all accepted keys. [Projected LDL and NTRU root](width-stages-projected-ldl-ntru-root.log)

## Verification checkpoint

The projected variant completed 4,096 guarded signatures across the dynamic and expanded modes and the compressed and padded formats. All verified. Each request used one traversal in this workload. The raw rows were flushed as they were produced. [Verification log](width-verification.log) · [Raw verification rows](width-verification.csv)

## Center replay and budget checkpoint

Common-output replay over four deterministic keys per mode found a worst projected center error of 6.74e-14, with per-position reciprocal-width error below 1.72e-16. Midpoint quadrature tightened the sufficient Gaussian moment bounds to 11 and 132. The observed joint errors fit the one-traversal illustration under those bounds. The two-traversal illustration still has insufficient room for the largest observed expanded center discrepancy. Center-error composition and retry/abort probability are the remaining priorities. [Projected replay](center-replay-projected-ldl-ntru-root.log) · [Revised budget](fft-budget.log)

## Bounded Q56 signing and exact targets

The capped prototype applies one traversal budget across norm and encoding retries and copies a signature out only after successful encoding. The forced-norm and forced-padding builds exercise exhaustion with a protected caller buffer. The research Q56 kernel also guards reciprocal-width and integer-center bounds at its entry. [Capped signing](capped.log)

The expanded signer’s initial approximate fractional target was the main remaining source of its replayed center discrepancy. Exact residues followed by Q64 conversion dropped the largest expanded replay center error to 2.03e-17. The schoolbook convolution established the diagnostic behavior. The scalar NTT reproduced 256 independent residue-vector comparisons and avoided most of the schoolbook overhead. Fractional target construction with two NTT products is prior art in Braga et al., §5.1 and Algorithm 7. The research comparison uses the pinned expanded mode’s [0,1) representative and certifies the Q64 input recovery and conversion. [Replay](center-replay-exact-target.log) · [NTT tests](target-ntt-test.log) · [Input certificate](exact-target-proof.log)

## Retry composition and submission scope

The stop-on-success Rényi calculation prices the failure branch with a higher-order moment. It gives an alternative to multiplying the full attempt loss by a worst-case traversal count. The exact Gaussian compressed-attempt model now has a rational norm-failure bound below 5.0e-5, plus a much smaller coefficient-overflow bound, conditional on exact norm reconstruction and the stated leaf-width range. The C signer still needs an alignment proof for its success predicate and a uniform center/tree arithmetic certificate. [Ideal attempt](ideal-attempt.log) · [Retry budget](retry-budget.log)

Build one submission around the composed correctness argument and the reproducible C implementation. A second paper depends on an independent result; the current negative threshold measurement and the matched-host timings are supporting experiments. The NTRU identity, fractional NTT target, and weighted sampler moments have direct prior art. The distinguishable claims to verify are the pinned endpoint characterization, the code-linked Q56 arithmetic and target certificate, and the forward retry composition with actual error budgets.

## Candidate selection and submission gate

The capped Q56 exact-NTT research signer verified 262,144 compressed projected-tree requests, with two second traversals. The guarded spectral-tree version verified 6,144 requests and has the simpler uniform width envelope, so it is the proof candidate. The degree-12 polynomial also fits the existing leaf-kernel error budget. Its timing improvement is modest and is not the lead contribution.

The spectral proof bounds expanded-mode width error by 1.045e-15. With that width allowance the forward retry model permits a center error of about 8.65e-14, subject to its other assumptions. The measured centers are far below this on a few paired histories. A result covering admitted keys and all relevant histories is still required. Proof alignment must cover orthogonal reconstruction, the common acceptance event, and randomness. [Spectral envelope](spectral-widths-proof.log) · [Retry budget](retry-budget.log) · [Component checks](exact-ntt-signing.log)

The next manuscript gate is a recursive center certificate with enough margin for the compressed exact-target spectral signer. If it closes, pursue one implementation paper first. The current data does not support splitting out a second submission.

## Final checkpoint of this run

The preferred artifact is the compressed expanded-key spectral/NTT Q56 signer with defined scalar division. Keep the fixed cap for explicit exhaustion tests; use the stopped-transcript argument for retrying-game analysis. The ideal spectral residual bound supplies a small tail event for the remaining center propagation proof. On the four sampled spectral trees, the largest interval-certified root coefficient discrepancy is 4.05e-18 per component. That check is finite-key evidence. A full recursive certificate needs to propagate coefficient and arithmetic error on the residual-bounded paths. [Ideal residual tail](residual-tail.log) · [Per-key tree interval comparisons](spectral-tree-certificate.log)

## Recursive center proof checkpoint

The stopped likelihood-ratio argument can transfer the ideal residual-tail event. At order 256, the available divergence factor and ideal probability below 2^-163 give candidate bad-prefix probability below 2^-160, conditional on a certificate for every preceding prefix. The common stopping event must be determined by the reference computation and the shared draw prefix.

An initial scalar sup-norm propagation attempt is too loose. The root correction amplifies the coarse forward merge envelope; this motivates a normalized or weighted error recurrence. The root coefficient interval from four keys remains illustrative. The estimate is an upper envelope and does not show any actual center exceeds the budget. [Tail transfer](stopped-tail.log) · [Root envelope](center-root-envelope.log)
