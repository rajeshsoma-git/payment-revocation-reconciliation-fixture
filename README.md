# Payment revocation and read-only reconciliation — synthetic reference fixture

Experimental draft for [ITU FG-TIDA use case #67](https://github.com/fg-tida-wg0/use-cases/issues/67), specifically the [discussion with Steven Zhao](https://github.com/fg-tida-wg0/use-cases/issues/67#issuecomment-7876160659) and the [six proposed scenarios](https://github.com/fg-tida-wg0/use-cases/issues/67#issuecomment-7876625858).

## Purpose
A customer authorizes a single USD 2,000 payment to Supplier A. The bank receives instruction P001 at 10:00 UTC but its response is not received. Revocation becomes effective at 10:02 UTC. The example asks three different questions:

* Was an instruction within authority at an explicitly chosen authorization checkpoint?
* What execution outcome can the bank's recorded evidence establish?
* Can the system reconcile without submitting an additional payment?

The fixture is an offline, synthetic decision oracle, not bank software. The timestamps are hypothetical. The example assumes revocation applies to new authorization evaluations at or after its effective time; it does not determine the cancellation or finality of an instruction already accepted by a bank.

## Run
Python 3.10+; no external dependencies or network. Run from this directory:

```bash
python3 -m unittest -v
```

`vectors.json` contains explicit inputs and expected output tuples (29 scenarios). `checker.py` is an illustrative independent-of-transport implementation of the decision rules. `generate_vectors.py` recreates the fixture without importing the checker. `test-results.txt` records the local outcome.

## Semantics
* Authorization: ALLOW, REFUSE, NOT_EVALUABLE, NOT_APPLICABLE (no authorization question is being evaluated for a read-only operation). ALLOW is the checkpoint's hypothetical policy answer, not permission from this checker to execute.
* Execution: ESTABLISHED only for a matching verified-source final record (SETTLED or REJECTED); NOT_EVALUABLE for missing, pending, ambiguous or unverified evidence. It is distinct from authorization. A final rejection does not establish why authorization was refused.
* Handling: NO_DISPATCH, READ_ONLY_RECONCILIATION, ESCALATE_RECONCILIATION, IDENTITY_CONFLICT or IDENTITY_UNVERIFIED. No handling result initiates a payment. A retry may query the original record when the instruction ID, idempotency key, symbolic request fingerprint and mandate revision match; even an exact retry cannot re-submit via this fixture.
* An unknown final status should remain unresolved until the bank's designated reconciliation process supplies sufficient evidence. Operator escalation is not authority restoration.

## Scope and limitations
All identity and policy check values are synthetic inputs, not signatures, independently authenticated credentials, or verified bank evidence. The symbolic fingerprint is not a cryptographic hash and the source_verified flag represents an assumed external trust decision. The reference oracle does not calculate amount, currency, payee or aggregate spending: the scope checks represent an external evaluator's inputs. It assumes a known revocation event with a usable offset-aware timestamp; it does not model active mandates that have never been revoked, clock uncertainty, concurrent revocation delivery, guarantees of settlement, or actual payment-rail idempotency. Exact matches do not establish that a specific payment provider supports a safe replay. A production protocol would require authentic records, binding of the actual instruction, atomic state/reservations, trusted time/ordering, and the payment rail's explicit retry semantics. No production, standards adoption, or independent validation claims are made.

## Review requested
Please test the vectors with a separate implementation, particularly equality at the revocation boundary, same-key/different-payload conflicts, mismatched bank evidence, and the separation of pending execution from known refusal. Report counterexamples and how the operation's authorization checkpoint is chosen.
