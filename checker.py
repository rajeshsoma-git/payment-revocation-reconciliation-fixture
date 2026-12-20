"""Read-only synthetic oracle. No bank access, payment dispatch or live authority."""
from datetime import datetime
from typing import Any

NE = "NOT_EVALUABLE"
NA = "NOT_APPLICABLE"
STATUSES = {"SETTLED", "REJECTED", "PENDING"}

def time(value: Any):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None

def identity(x: Any):
    if not isinstance(x, dict):
        return None
    fields = ("instruction_id", "idempotency_key", "request_fingerprint", "mandate_revision")
    values = tuple(x.get(f) for f in fields)
    return values if all(isinstance(v, str) and bool(v.strip()) for v in values) else None

GATE_ORDER = ("revocation", "scope", "identity", "checkpoint_record", "validity")
SCOPE_NAMES = ("agent_identity", "mandate", "payee", "amount", "currency", "reference", "deadline")


def _validity(c: dict) -> str | None:
    """None = no temporal blocker; otherwise the blocker (NOT_EVALUABLE or STALE).

    valid_until is optional, so all earlier vectors keep their meaning.  as_of
    defaults to checkpoint_at.  The boundary is inclusive: as_of == valid_until
    is still usable; as_of > valid_until is STALE.  reliance before the
    checkpoint is not a use of this determination, so it is NOT_EVALUABLE.
    """
    raw = c.get("valid_until")
    if raw is None:
        return None
    valid_until = time(raw)
    at = time(c.get("checkpoint_at"))
    as_of = time(c.get("as_of")) if c.get("as_of") is not None else at
    if valid_until is None or at is None or as_of is None or as_of < at:
        return NE
    return "STALE" if as_of > valid_until else None


def _checkpoint_record(c: dict) -> str:
    """PASS when no record is required; otherwise validate the cited decision.

    require_decision_record is opt-in so the original 29 vectors keep their
    semantics.  When true, the checkpoint must be a field of a named decision
    record fixed before the checkpoint, with a scope and a non-empty path.
    """
    if not c.get("require_decision_record"):
        return "PASS"
    record = c.get("decision_record")
    if not isinstance(record, dict):
        return "NOT_EVALUATED"
    at = time(c.get("checkpoint_at"))
    decided_at = time(record.get("decided_at"))
    record_checkpoint = time(record.get("checkpoint_at"))
    decision_id = record.get("decision_id")
    scope = record.get("scope")
    path = record.get("authority_path")
    if not isinstance(decision_id, str) or not decision_id.strip():
        return "NOT_EVALUATED"
    if at is None or decided_at is None or decided_at > at:
        return "NOT_EVALUATED"
    if record_checkpoint is None or record_checkpoint != at:
        return "NOT_EVALUATED"
    if not isinstance(scope, str) or not scope.strip():
        return "NOT_EVALUATED"
    if not isinstance(path, list) or not path or any(not isinstance(x, str) or not x.strip() for x in path):
        return "NOT_EVALUATED"
    return "PASS"


def gate_trace(c: dict) -> dict:
    """Per-gate record for an authorization evaluation.

    Order: revocation -> scope -> identity -> checkpoint_record -> validity.
    An established revocation is checked first: it stays REFUSE even when
    later identity or scope checks are incomplete or false.  After the first
    gate that is not PASS, every later gate stays NOT_EVALUATED: a second
    rejection would hide which gate actually stopped the decision.

    For retry the identity gate is not part of this trace (the retry conflict
    rules are handled by evaluate()); the trace still shows the base gate
    results that authorization uses.
    """
    gates = [{"gate": name, "status": "NOT_EVALUATED"} for name in GATE_ORDER]

    def blocked(decision: str, index: int) -> dict:
        return {"authorization": decision, "gates": gates,
                "first_blocking_gate": GATE_ORDER[index]}

    at, revoked = time(c.get("checkpoint_at")), time(c.get("revocation_effective_at"))
    if at is None or revoked is None:
        return blocked(NE, 0)
    if at >= revoked:
        gates[0]["status"] = "FAIL"
        return blocked("REFUSE", 0)
    gates[0]["status"] = "PASS"

    checks = c.get("scope_checks")
    if not isinstance(checks, dict):
        return blocked(NE, 1)
    if any(checks.get(name) is False for name in SCOPE_NAMES):
        gates[1]["status"] = "FAIL"
        return blocked("REFUSE", 1)
    if not all(checks.get(name) is True for name in SCOPE_NAMES):
        return blocked(NE, 1)
    gates[1]["status"] = "PASS"

    # The original evaluator applied this check after revocation/scope while
    # letting a known REFUSE stand.  Keeping it here makes the gate record
    # match that precedence.  For new_payment only a well-formed instruction
    # identity is required; it is a new instruction, not the original one.
    op = c.get("operation")
    if op in {"original_checkpoint", "new_payment"}:
        request, original = identity(c.get("request")), identity(c.get("original"))
        if request is None or (op == "original_checkpoint" and request != original):
            return blocked(NE, 2)
    gates[2]["status"] = "PASS"

    if _checkpoint_record(c) != "PASS":
        return blocked(NE, 3)
    gates[3]["status"] = "PASS"

    validity = _validity(c)
    if validity == "STALE":
        gates[4]["status"] = "FAIL"
        return blocked("STALE", 4)
    if validity == NE:
        return blocked(NE, 4)
    gates[4]["status"] = "PASS"
    return {"authorization": "ALLOW", "gates": gates, "first_blocking_gate": None}


def authorization(c: dict) -> str:
    return gate_trace(c)["authorization"]

def evaluate(c: dict, with_trace: bool = False) -> dict:
    original, request = identity(c.get("original")), identity(c.get("request"))
    op = c.get("operation")
    out = {"authorization": NA, "execution": NE, "handling": "NO_DISPATCH", "reported_status": None}
    if op in {"original_checkpoint", "new_payment"}:
        out["authorization"] = authorization(c)
    elif op == "retry":
        # An unmatched or incomplete key cannot authorize execution. A same-key,
        # different payload is a conflict, not proof of the same payment.
        if original is None or request is None:
            out["authorization"] = NE
        elif request != original:
            out["handling"] = "IDENTITY_CONFLICT"
            # A distinct key requires a fresh explicit checkpoint; this retry
            # route cannot grant authority even if the old scope seems valid.
            decision = authorization(c)
            out["authorization"] = "REFUSE" if request[1] == original[1] or decision == "REFUSE" else NE
        else:
            out["handling"] = "READ_ONLY_RECONCILIATION"
    elif op == "lookup":
        if original is None or request is None or original != request:
            out["handling"] = "IDENTITY_UNVERIFIED"
        else:
            out["handling"] = "READ_ONLY_RECONCILIATION"
    else:
        raise ValueError("unknown operation")

    if out["handling"] == "READ_ONLY_RECONCILIATION":
        record = c.get("bank_record")
        # Only a matching instruction and a stated authenticated source count.
        if (c.get("read_permission") is True and isinstance(record, dict)
                and record.get("source_verified") is True and identity(record) == original
                and isinstance(record.get("status"), str) and record["status"] in STATUSES):
            out["reported_status"] = record["status"]
            out["execution"] = "ESTABLISHED" if record["status"] in {"SETTLED", "REJECTED"} else NE
        else:
            out["handling"] = "ESCALATE_RECONCILIATION"
    if with_trace and op in {"original_checkpoint", "new_payment"}:
        trace = gate_trace(c)
        out["gates"] = trace["gates"]
        out["first_blocking_gate"] = trace["first_blocking_gate"]
    return out
