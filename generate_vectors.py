"""Build explicit illustrative input/output pairs; does not import the checker."""
import json
from pathlib import Path
from copy import deepcopy
I = dict(instruction_id="P001", idempotency_key="K001", request_fingerprint="synthetic-terms-A", mandate_revision="M1")
R = dict(I, status="SETTLED", source_verified=True)
B = dict(operation="original_checkpoint", checkpoint_at="2026-12-19T10:00:00Z", revocation_effective_at="2026-12-19T10:02:00Z",
         original=I, request=I, read_permission=True, bank_record=None,
         scope_checks={k:True for k in ("agent_identity","mandate","payee","amount","currency","reference","deadline")})
vectors=[]
def add(name, auth="NOT_APPLICABLE", execution="NOT_EVALUABLE", handling="NO_DISPATCH", status=None, **changes):
    c=deepcopy(B); c.update(deepcopy(changes))
    vectors.append(dict(name=name, input=c, expected=dict(authorization=auth,execution=execution,handling=handling,reported_status=status)))
add("original checkpoint before revocation","ALLOW")
add("bank cannot confirm original payment",operation="lookup",handling="ESCALATE_RECONCILIATION")
add("new payment after revocation","REFUSE",operation="new_payment",checkpoint_at="2026-12-19T10:03:00Z",request=dict(I,instruction_id="P002",idempotency_key="K002"))
add("matching authenticated lookup",operation="lookup",execution="ESTABLISHED",handling="READ_ONLY_RECONCILIATION",status="SETTLED",bank_record=R)
add("retry identity missing","NOT_EVALUABLE",operation="retry",request=dict(I,idempotency_key=None))
add("missing effective revocation time","NOT_EVALUABLE",revocation_effective_at=None)
add("exact revocation boundary","REFUSE",checkpoint_at="2026-12-19T10:02:00Z")
add("timezone equivalent boundary","REFUSE",checkpoint_at="2026-12-19T05:02:00-05:00")
add("naive timestamp","NOT_EVALUABLE",checkpoint_at="2026-12-19T10:00:00")
add("missing original checkpoint time","NOT_EVALUABLE",checkpoint_at=None)
add("invalid timestamp","NOT_EVALUABLE",checkpoint_at="not-a-timestamp")
add("missing payee check","NOT_EVALUABLE",scope_checks={k:v for k,v in B["scope_checks"].items() if k!="payee"})
add("wrong payee","REFUSE",scope_checks=dict(B["scope_checks"],payee=False))
add("nonboolean identity evidence","NOT_EVALUABLE",scope_checks=dict(B["scope_checks"],agent_identity="yes"))
add("same retry after revocation is read only",operation="retry",checkpoint_at="2026-12-19T10:03:00Z",bank_record=R,execution="ESTABLISHED",handling="READ_ONLY_RECONCILIATION",status="SETTLED")
add("same key different payload conflict","REFUSE",operation="retry",request=dict(I,request_fingerprint="synthetic-terms-B"),handling="IDENTITY_CONFLICT")
add("different key after revocation is new attempt","REFUSE",operation="retry",request=dict(I,idempotency_key="K002"),checkpoint_at="2026-12-19T10:03:00Z",handling="IDENTITY_CONFLICT")
add("missing bank lookup permission",operation="lookup",read_permission=False,bank_record=R,handling="ESCALATE_RECONCILIATION")
add("unverified bank source",operation="lookup",bank_record=dict(R,source_verified=False),handling="ESCALATE_RECONCILIATION")
add("mismatched bank instruction",operation="lookup",bank_record=dict(R,instruction_id="P002"),handling="ESCALATE_RECONCILIATION")
add("pending record not final",operation="lookup",bank_record=dict(R,status="PENDING"),handling="READ_ONLY_RECONCILIATION",status="PENDING")
add("bank rejection not authorization denial",operation="lookup",bank_record=dict(R,status="REJECTED"),execution="ESTABLISHED",handling="READ_ONLY_RECONCILIATION",status="REJECTED")
add("read lookup for wrong mandate revision",operation="lookup",request=dict(I,mandate_revision="M2"),handling="IDENTITY_UNVERIFIED")
add("late payment decision despite claimed scope","REFUSE",checkpoint_at="2026-12-19T10:04:00Z",scope_checks=None)
add("unknown bank status",operation="lookup",bank_record=dict(R,status="UNKNOWN"),handling="ESCALATE_RECONCILIATION")
add("missing identity at otherwise allowed checkpoint","NOT_EVALUABLE",request=dict(I,instruction_id=None))
add("different original instruction at checkpoint","NOT_EVALUABLE",request=dict(I,instruction_id="P002"))
add("different retry key before revocation requires fresh checkpoint","NOT_EVALUABLE",operation="retry",request=dict(I,idempotency_key="K002"),handling="IDENTITY_CONFLICT")
add("malformed bank status fails closed",operation="lookup",bank_record=dict(R,status=["SETTLED"]),handling="ESCALATE_RECONCILIATION")
Path(__file__).with_name("vectors.json").write_text(json.dumps(vectors,indent=2)+"\n")
