import json
import unittest
from pathlib import Path
from checker import evaluate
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

if __name__=="__main__":
    unittest.main(verbosity=2)
