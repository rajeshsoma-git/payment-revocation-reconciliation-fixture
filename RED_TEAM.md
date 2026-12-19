# Internal red-team review — draft fixture

This is a simulated review using disciplinary lenses, not independent expert endorsements or a formal standards review.

| Persona | Finding / resolution | Remaining limitation |
|---|---|---|
| Enterprise/product architect | Separate checkpoint authority, execution status and reconciliation operations. | No aggregate budget ledger. |
| Payment systems engineer | Timeout is not failure; pending is not a terminal outcome. Read-only retry never dispatches. | Actual rail semantics and settlement finality excluded. |
| Security architect | Same key with changed request is rejected; missing identity fails closed; different retry key requires a fresh checkpoint. | Authentication, fingerprints and scope evidence are assumed input values. |
| Distributed systems engineer | Revocation equality is explicitly refused; offsets compare correctly; missing/naive timestamps remain unknown. | Clock uncertainty and asynchronous ordering excluded. |
| Standards/interoperability reviewer | JSON vectors contain expected tuples independently of checker implementation. | Labels are proposed local terminology, not an adopted ITU taxonomy. |
| QA/adversarial reviewer | Included wrong payee, missing scope, invalid timestamp, invalid status type, source mismatch and missing read permission. | Not exhaustive; no live protocol integration. |
| Independent researcher | Reproduction command, raw inputs, outputs and exact limitations provided. | Same authoring workflow supplied vectors and checker, so matching outputs are internal consistency checks only. |
| Evidence integrity reviewer | Separate internal test results from public review, future adoption, or independent implementation. | No independent testing verified for this fixture. |

Two design revisions followed review: require matching original instruction identity before an affirmative original checkpoint, and prevent different-key retries from yielding affirmative authority without a dedicated fresh evaluation. A malformed bank status test also verifies fail-closed behavior.

Result: suitable for draft review as a bounded synthetic fixture; not suitable as a production payment engine or proof of security/interoperability.
