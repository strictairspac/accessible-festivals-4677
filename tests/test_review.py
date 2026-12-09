import math
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase

from app.domain.contracts import POLICY, RECORDS
from app.domain.engine import evaluate
from app.domain.workflow import apply
from tests.support import VIEWER, CatalogCase

CONTEXT = {"actor": "demo-viewer", "role": "viewer", "generation": 1, "revision": 1}
QUERY = {"minute": 170, "zone": "garden", "width_mm": 900, "slope_bp": 750, "firm": True}
REVIEW_QUERY = {**QUERY, "allow_review": True}


def gate(gid, surveys, **extra):
    return {"id": gid, "route": f"{gid} Approach", "open": True, "zone": "garden",
            "revision": 1, "surveys": list(surveys), **extra}


def conflicting_surveys():
    return [{"schema": 1, "timestamp": 160, "width_cm": 95, "slope_pct": 3, "paved": True},
            {"schema": 2, "timestamp": 160, "width_mm": 850, "slope_bp": 300, "firmness": "firm"}]


def pending(result):
    return [item for item in result["items"] if item["status"] == "pending_manual_review"]


class SameMinuteEvidenceTests(TestCase):
    def result(self, records, query=None):
        return evaluate(query or QUERY, records, POLICY, CONTEXT)

    def test_equivalent_units_same_minute_release_normally(self):
        # 两岗同分钟报 100 厘米和 1000 毫米：换算后等值，达标展道照常放行。
        records = [gate("FA-UNIT", [
            {"schema": 1, "timestamp": 160, "width_cm": 100, "slope_pct": 3, "paved": True},
            {"schema": 2, "timestamp": 160, "width_mm": 1000, "slope_bp": 300, "firmness": "firm"}])]
        result = self.result(records)
        self.assertNotIn("conflicting_survey", result["excluded"])
        self.assertEqual(result["items"][0]["status"], "confirmed")
        self.assertEqual(result["items"][0]["evidence"]["width_mm"], 1000)

    def test_exact_duplicate_same_minute_is_not_a_conflict(self):
        survey = {"schema": 2, "timestamp": 160, "width_mm": 1000, "slope_bp": 300, "firmness": "firm"}
        records = [gate("FA-TWIN", [dict(survey), dict(survey)])]
        self.assertEqual(self.result(records)["items"][0]["status"], "confirmed")

    def test_divergent_same_minute_goes_to_review(self):
        # 同分钟 95 厘米与 85 厘米实测不一致，转复测。
        records = [gate("FA-CONFLICT", conflicting_surveys())]
        result = self.result(records, REVIEW_QUERY)
        self.assertEqual(result["excluded"]["conflicting_survey"], 1)
        self.assertEqual(pending(result)[0]["reason"], "conflicting_survey")

    def test_unknown_schema_same_minute_stays_unknown(self):
        records = [gate("FA-MIXED", [
            {"schema": 1, "timestamp": 160, "width_cm": 100, "slope_pct": 3, "paved": True},
            {"schema": 5, "timestamp": 160, "width_cm": 100, "slope_pct": 3}])]
        result = self.result(records, REVIEW_QUERY)
        self.assertEqual(pending(result)[0]["reason"], "unknown_schema")


class DispatchOrderTests(TestCase):
    def test_seeded_gates_conflict_and_sole_entrance_dispatches_first(self):
        # 东口是 3 辆轮椅的唯一入口，西口 20 辆可绕行半小时：复测名单首项必须是东口。
        result = evaluate(REVIEW_QUERY, list(RECORDS), POLICY, CONTEXT)
        review = pending(result)
        self.assertEqual(review[0]["id"], "FA-GATE-E")
        self.assertEqual(review[0]["wheelchairs"], 3)
        self.assertNotIn("detour_minutes", review[0])
        west = next(item for item in review if item["id"] == "FA-GATE-W")
        self.assertEqual((west["wheelchairs"], west["detour_minutes"]), (20, 30))
        self.assertLess(review.index(review[0]), review.index(west))
        gates = [item for item in review if item["id"] in ("FA-GATE-E", "FA-GATE-W")]
        self.assertTrue(all(item["reason"] == "conflicting_survey" for item in gates))

    def test_sole_entrances_order_by_wheelchairs_then_detour_last(self):
        records = [gate("FA-DETOUR", conflicting_surveys(), wheelchairs=50, detour_minutes=25),
                   gate("FA-SOLE-FEW", conflicting_surveys(), wheelchairs=2),
                   gate("FA-SOLE-MANY", conflicting_surveys(), wheelchairs=9)]
        result = evaluate(REVIEW_QUERY, records, POLICY, CONTEXT)
        self.assertEqual([item["id"] for item in pending(result)],
                         ["FA-SOLE-MANY", "FA-SOLE-FEW", "FA-DETOUR"])


class LateSyncWorkflowTests(TestCase):
    SURVEY = {"schema": 2, "timestamp": 160, "width_mm": 850, "slope_bp": 300, "firmness": "firm"}

    def publish(self, payload, records):
        return apply("publish_survey", payload, records, POLICY, CONTEXT)

    def test_late_same_minute_reading_is_registered(self):
        records = [gate("FA-SYNC", conflicting_surveys()[:1])]
        result = self.publish({"route_id": "FA-SYNC", "revision": 1,
                               "survey": self.SURVEY, "captured_by": 165}, records)
        updated = result["changes"][0]
        self.assertEqual((updated["revision"], len(updated["surveys"])), (2, 2))
        self.assertEqual(result["response"]["observations"], 2)

    def test_retry_does_not_register_twice(self):
        records = [gate("FA-SYNC", conflicting_surveys())]
        # 断网重试带着旧修订号重发同一条读数：幂等确认，不重复登记。
        retry = self.publish({"route_id": "FA-SYNC", "revision": 1,
                              "survey": self.SURVEY, "captured_by": 165}, records)
        self.assertEqual(retry["changes"], [])
        self.assertTrue(retry["response"]["duplicate"])
        self.assertEqual((retry["response"]["revision"], retry["response"]["observations"]), (1, 2))

    def test_equivalent_reading_in_other_units_is_duplicate(self):
        records = [gate("FA-UNIT", [
            {"schema": 1, "timestamp": 160, "width_cm": 100, "slope_pct": 3, "paved": True}])]
        retry = self.publish({"route_id": "FA-UNIT", "revision": 1,
                              "survey": {"schema": 2, "timestamp": 160, "width_mm": 1000,
                                         "slope_bp": 300, "firmness": "firm"},
                              "captured_by": 165}, records)
        self.assertEqual(retry["changes"], [])
        self.assertTrue(retry["response"]["duplicate"])

    def test_older_minute_is_rejected(self):
        records = [gate("FA-SYNC", conflicting_surveys())]
        with self.assertRaisesRegex(ValueError, "推进"):
            self.publish({"route_id": "FA-SYNC", "revision": 1,
                          "survey": {"schema": 2, "timestamp": 159, "width_mm": 900,
                                     "slope_bp": 300, "firmness": "firm"},
                          "captured_by": 165}, records)


class LateSyncServiceTests(CatalogCase):
    SURVEY = {"schema": 2, "timestamp": 160, "width_mm": 850, "slope_bp": 300, "firmness": "firm"}

    def setUp(self):
        super().setUp()
        generation = self.seed()
        record = gate("GATE-T", conflicting_surveys()[:1], wheelchairs=2)
        self.edit("ingest", {"events": [{"id": "GATE-T", "sequence": 1, "record": record}]}, "ingest-gate")
        published = self.edit("publish", {"revision": 1, "expected_generation": generation}, "publish-gate")
        self.generation = published["generation"]

    def operate(self, key, generation=None):
        return self.edit("operate", {"command": "publish_survey",
                                     "expected_generation": generation or self.generation,
                                     "payload": {"route_id": "GATE-T", "revision": 1,
                                                 "survey": self.SURVEY, "captured_by": 165}}, key)

    def test_late_same_minute_sync_turns_gate_to_review(self):
        first = self.operate("sync-85")
        self.assertEqual(first["changed"], ["GATE-T"])
        self.assertEqual(first["response"]["observations"], 2)
        result = self.catalog.search(VIEWER, REVIEW_QUERY)
        review = {item["id"]: item for item in pending(result)}
        self.assertEqual(review["GATE-T"]["reason"], "conflicting_survey")

    def test_retry_does_not_register_twice(self):
        first = self.operate("sync-85")
        self.assertEqual(self.operate("sync-85"), first)
        retry = self.operate("sync-85-retry", generation=first["generation"])
        self.assertEqual(retry["changed"], [])
        self.assertTrue(retry["response"]["duplicate"])
        self.assertEqual(retry["response"]["observations"], 2)
        self.assertEqual(retry["generation"], first["generation"])


class ReviewListPerformanceTests(CatalogCase):
    def test_p95_under_120ms_with_256_aisles_and_8_viewers(self):
        generation = self.seed()
        events = []
        for index in range(256):
            if index % 2:
                record = gate(f"FA-BULK-{index:03d}", conflicting_surveys(),
                              wheelchairs=index % 7, **({"detour_minutes": 30} if index % 3 else {}))
            else:
                record = gate(f"FA-BULK-{index:03d}", [
                    {"schema": 2, "timestamp": 160, "width_mm": 1000 + index % 5 * 50,
                     "slope_bp": 300, "firmness": "firm"}])
            events.append({"id": record["id"], "sequence": 1, "record": record})
        self.edit("ingest", {"events": events}, "bulk-ingest")
        self.edit("publish", {"revision": 1, "expected_generation": generation}, "bulk-publish")
        self.catalog.search(VIEWER, REVIEW_QUERY)  # 预热
        latencies, counts, lock = [], [], threading.Lock()

        def view(_):
            for _ in range(6):
                start = time.perf_counter()
                result = self.catalog.search(VIEWER, REVIEW_QUERY)
                with lock:
                    latencies.append(time.perf_counter() - start)
                    counts.append(len(result["items"]))

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(view, range(8)))
        self.assertEqual(len(latencies), 48)
        self.assertTrue(all(counts))
        latencies.sort()
        p95 = latencies[math.ceil(0.95 * len(latencies)) - 1]
        self.assertLessEqual(p95, 0.120, f"名单回读 P95={p95 * 1000:.1f}ms 超过 120ms")
