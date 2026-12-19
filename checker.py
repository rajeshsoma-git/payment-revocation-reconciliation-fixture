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

def authorization(c: dict) -> str:
    # A witnessed effective revocation wins over any purported positive scope check.
    at, revoked = time(c.get("checkpoint_at")), time(c.get("revocation_effective_at"))
    if at is None or revoked is None:
        return NE
    if at >= revoked:
        return "REFUSE"
    checks = c.get("scope_checks")
    if not isinstance(checks, dict):
        return NE
    names = ("agent_identity", "mandate", "payee", "amount", "currency", "reference", "deadline")
    if any(checks.get(n) is False for n in names):
        return "REFUSE"
    return "ALLOW" if all(checks.get(n) is True for n in names) else NE

def evaluate(c: dict) -> dict:
    original, request = identity(c.get("original")), identity(c.get("request"))
    op = c.get("operation")
    out = {"authorization": NA, "execution": NE, "handling": "NO_DISPATCH", "reported_status": None}
    if op in {"original_checkpoint", "new_payment"}:
        decision = authorization(c)
        # Missing identity cannot turn the affirmative policy result into ALLOW.
        # A known refusal remains a refusal.
        if decision != "REFUSE" and (request is None or
                (op == "original_checkpoint" and request != original)):
            decision = NE
        out["authorization"] = decision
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
    return out
