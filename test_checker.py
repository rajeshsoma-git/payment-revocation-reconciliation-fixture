import json
import unittest
from pathlib import Path
from checker import evaluate, gate_trace
VECTORS=json.loads(Path(__file__).with_name("vectors.json").read_text())
class TestFixture(unittest.TestCase):
    def test_expected_results(self):
        for v in VECTORS:
            with self.subTest(v=v["name"]):
                self.assertEqual(evaluate(v["input"]),v["expected"])
    def test_lookup_never_grants_payment_authority(self):
        for v in VECTORS:
            if v["input"]["operation"]=="lookup":
                with self.subTest(v=v["name"]):
                    self.assertEqual(evaluate(v["input"])["authorization"],"NOT_APPLICABLE")
    def test_settlement_does_not_establish_authority(self):
        for v in VECTORS:
            result=evaluate(v["input"])
            if result["reported_status"]=="SETTLED":
                self.assertEqual(result["authorization"],"NOT_APPLICABLE")
    def test_retry_never_returns_allow(self):
        for v in VECTORS:
            if v["input"]["operation"]=="retry":
                self.assertNotEqual(evaluate(v["input"])["authorization"],"ALLOW")
    def test_unknown_operation_rejected(self):
        with self.assertRaises(ValueError):
            evaluate({"operation":"dispatch"})
    def test_vectors_are_unique(self):
        self.assertEqual(len({v["name"] for v in VECTORS}),len(VECTORS))

    def test_gate_trace_agrees_with_authorization_and_stops_at_first_blocker(self):
        for v in VECTORS:
            if v["input"]["operation"] not in {"original_checkpoint","new_payment"}:
                continue
            with self.subTest(v=v["name"]):
                trace = gate_trace(v["input"])
                self.assertEqual(trace["authorization"], v["expected"]["authorization"])
                statuses = [g["status"] for g in trace["gates"]]
                self.assertTrue(all(s in {"PASS","FAIL","NOT_EVALUATED"} for s in statuses))
                blocked = [i for i,s in enumerate(statuses) if s != "PASS"]
                first = trace["first_blocking_gate"]
                if first is None:
                    self.assertEqual(blocked,[])
                    self.assertEqual(trace["authorization"],"ALLOW")
                else:
                    self.assertEqual(first, trace["gates"][blocked[0]]["gate"])
                    self.assertTrue(all(s == "NOT_EVALUATED" for s in statuses[blocked[0]+1:]))
                got = evaluate(v["input"], with_trace=True)
                self.assertEqual(got["gates"], trace["gates"])
                self.assertEqual(got["first_blocking_gate"], first)

    def test_first_blocking_gate_cases(self):
        expected = {
            "exact revocation boundary": "revocation",
            "missing effective revocation time": "revocation",
            "wrong payee": "scope",
            "missing payee check": "scope",
            "missing identity at otherwise allowed checkpoint": "identity",
            "validity window elapsed is stale": "validity",
            "checkpoint decision record missing": "checkpoint_record",
            "checkpoint decision record dated after checkpoint": "checkpoint_record",
            "revocation outranks missing identity": "revocation",
            "revocation outranks missing scope and identity": "revocation",
        }
        by_name = {v["name"]: v for v in VECTORS}
        for name, gate in expected.items():
            with self.subTest(v=name):
                self.assertEqual(gate_trace(by_name[name]["input"])["first_blocking_gate"], gate)

    def test_validity_window_is_not_refusal(self):
        by_name = {v["name"]: v for v in VECTORS}
        out = evaluate(by_name["validity window elapsed is stale"]["input"])
        self.assertEqual(out["authorization"], "STALE")
        self.assertNotIn(out["authorization"], {"ALLOW", "REFUSE"})

if __name__=="__main__":
    unittest.main(verbosity=2)
