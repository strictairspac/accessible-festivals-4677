from unittest import TestCase

from app.domain.contracts import POLICY, RECORDS
from app.domain.engine import evaluate
from app.domain.workflow import apply

CONTEXT = {"actor": "demo-viewer", "role": "viewer", "generation": 1, "revision": 1}


class WorkflowTests(TestCase):
    def result(self, query, records=RECORDS, policy=POLICY):
        return evaluate(query, records, policy, CONTEXT)

    def test_live_change_recomputes_result(self):
        query = {'minute': 170, 'zone': 'garden', 'width_mm': 900, 'slope_bp': 750, 'firm': True}
        change = apply('publish_survey', {'route_id': 'FA-WALK',
 'revision': 1,
 'survey': {'schema': 2, 'timestamp': 155, 'width_mm': 800, 'slope_bp': 400, 'firmness': 'firm'},
 'captured_by': 161}, RECORDS, POLICY, CONTEXT)
        by_id = {row["id"]: row for row in RECORDS}
        for record in change.get("changes", []):
            if record.get("withdrawn"):
                by_id.pop(record["id"], None)
            else:
                by_id[record["id"]] = record
        before = self.result(query)["items"]
        after = self.result(query, list(by_id.values()), change.get("policy", POLICY))["items"]
        key = lambda matches: matches[0]["id"] if matches else None
        self.assertEqual(key(after), 'FA-LOOP')
        self.assertNotEqual(key(before), key(after))

    def test_old_centimeters_converted(self):
        query = {'minute': 170, 'zone': 'garden', 'width_mm': 900, 'slope_bp': 750, 'firm': True}
        result = self.result(query)
        self.assertEqual(result["items"][0]["evidence"]["width_mm"], 1000)

    def test_unknown_schema_stays_out(self):
        query = {'minute': 170, 'zone': 'garden', 'width_mm': 900, 'slope_bp': 750, 'firm': True}
        result = self.result(query)
        self.assertEqual(result["excluded"]["unknown_schema"], 1)

    def test_review_never_certifies_unknown(self):
        query = {'minute': 170,
 'zone': 'garden',
 'width_mm': 900,
 'slope_bp': 750,
 'firm': True,
 'allow_review': True}
        result = self.result(query)
        self.assertEqual(result["items"][-1]["status"], 'pending_manual_review')

    def test_clearance_is_exact(self):
        query = {'minute': 170, 'zone': 'garden', 'width_mm': 1000, 'slope_bp': 750, 'firm': True}
        result = self.result(query)
        self.assertEqual(result["items"][0]["id"], 'FA-WALK')

    def test_lookup_respects_as_of(self):
        query = {'minute': 115, 'zone': 'garden', 'width_mm': 900, 'slope_bp': 750, 'firm': True}
        result = self.result(query)
        self.assertEqual(len(result["items"]), 1)

    def test_reject_string_boolean(self):
        query = {'minute': 170, 'zone': 'garden', 'width_mm': 900, 'slope_bp': 750, 'firm': 'yes'}
        with self.assertRaises(ValueError):
            self.result(query)

    def test_reject_invalid_slope(self):
        query = {'minute': 170, 'zone': 'garden', 'width_mm': 900, 'slope_bp': 9999, 'firm': True}
        with self.assertRaises(ValueError):
            self.result(query)

    def test_observed_at_cannot_exceed_received(self):
        payload = {'route_id': 'FA-WALK',
 'revision': 1,
 'survey': {'schema': 2, 'timestamp': 155, 'width_mm': 800, 'slope_bp': 400, 'firmness': 'firm'},
 'captured_by': 154}
        with self.assertRaisesRegex(ValueError, '晚于'):
            apply('publish_survey', payload, RECORDS, POLICY, CONTEXT)
