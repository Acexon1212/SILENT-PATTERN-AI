# Detector integration contract

Every detector adapter must:

1. Expose a stable `detector_id` and semantic `version`.
2. Accept only an `EvaluationContext` supplied by the platform.
3. Declare minimum history, pivot confirmation delay, and required fields in its adapter documentation.
4. Return normalized `PatternEvidence` objects with source provenance, evidence statements, and limitations.
5. Avoid network access and hidden data fetching inside `detect()`.
6. Be deterministic for identical context and version.
7. Never mutate the supplied context.
8. Emit DEVELOPING or UNVERIFIED when its own confirmation requirements or data requirements are unmet.
9. Emit INVALIDATED only when its documented invalidation rule is observed.
10. Never infer profitability from pattern recognition.

Third-party libraries must be wrapped by adapters. They must not bypass the shared data-quality and closed-candle boundary.
