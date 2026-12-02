#!/usr/bin/env python3
"""L6 歷史取數純函式的反例；不呼叫網路、不改正式守門。"""
import copy
import json
import unittest
try:
    import ci_history as H
except ModuleNotFoundError as exc:
    if exc.name != "ci_history":
        raise
    H = None


def job(ident=1, attempt=1, conclusion="failure", name="browser (canvas 1/2)"):
    return {"id": ident, "run_id": 42, "run_attempt": attempt, "name": name,
            "html_url": "https://github.com/example/jobs/" + str(ident),
            "conclusion": conclusion, "started_at": "2026-12-01T00:00:00Z",
            "completed_at": "2026-12-01T00:00:10Z", "steps": [
                {"number": 1, "name": "Run actual browser regression group", "conclusion": conclusion,
                 "started_at": "2026-12-01T00:00:00Z", "completed_at": "2026-12-01T00:00:08Z"}]}


def line(result):
    return "2026-12-01T00:00:07Z CDP_RESULT " + json.dumps(result)


class HistoryContract(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(H, "L6_HISTORY_COLLECTOR_REQUIRED")

    def test_p90_is_nearest_rank_and_median_is_not_mean(self):
        self.assertEqual(H.percentile90(list(range(1, 11))), 9, "L6_HISTORY_P90_NEAREST_RANK")
        self.assertEqual(H.percentile90(list(range(1, 12))), 10, "L6_HISTORY_P90_NEAREST_RANK")
        self.assertEqual(H.percentile90([1]), 1)
        self.assertIsNone(H.percentile90([]))
        rows = [job(ident=i) for i in range(3)]
        rows[2]["completed_at"] = "2026-12-01T00:10:00Z"
        self.assertEqual(H.measurements(rows)["median_seconds"], 10)

    def test_first_failed_step_is_by_number_not_array_order(self):
        row = job()
        row["steps"] = [dict(row["steps"][0], number=3, name="upload"),
                        dict(row["steps"][0], number=1, name="real failure")]
        self.assertEqual(H.first_failed_step(row)["name"], "real failure", "L6_HISTORY_FIRST_FAILURE")

    def test_no_cdp_requires_zero_sections_and_zero_assertions(self):
        empty = {"completed": False, "fatal": "no CDP", "sections": {}, "sectionOrder": [],
                 "passedAssertions": 0, "failedAssertions": 0}
        self.assertEqual(H.classify(job(), line(empty))["category"], "environment")
        for field, value in (("sections", {"P1": 0}), ("sectionOrder", ["P1"]),
                             ("passedAssertions", 1), ("failedAssertions", 1)):
            changed = dict(empty, **{field: value})
            self.assertNotEqual(H.classify(job(), line(changed))["category"], "environment",
                                "L6_HISTORY_PRODUCT_FAILURE_NOT_ENVIRONMENT: " + field)

    def test_in_section_timeout_is_not_startup_flake(self):
        value = {"completed": False, "fatal": "UI condition timed out in P1", "sections": {"P1": 1},
                 "sectionOrder": ["P1"], "passedAssertions": 1, "failedAssertions": 0}
        self.assertEqual(H.classify(job(), line(value))["category"], "timeout")

    def test_completed_run_with_failed_assertions_is_still_product_red(self):
        value = {"completed": True, "failedAssertions": 2, "sectionsFailed": {"P42": 1}}
        self.assertEqual(H.classify(job(), line(value))["category"], "product_or_contract",
                         "L6_HISTORY_COMPLETED_DOES_NOT_MEAN_PASSED")

    def test_negative_probe_marker_is_not_registration_failure(self):
        raw = "2026-12-01T00:00:07Z R386_CANVAS_COST_RECEIPT_REQUIRED: expected withdrawal 0/1/0"
        self.assertEqual(H.classify(job(), raw)["category"], "unconfirmed")

    def test_materialize_stale_is_not_product_failure(self):
        raw = "2026-12-01T00:00:07Z EVIDENCE_RECORDS_REFUSED: original strict mutation check failed: stale=149"
        self.assertEqual(H.classify(job(), raw)["category"], "evidence_or_registry")

    def test_later_upload_error_cannot_replace_first_failure(self):
        raw = ("2026-12-01T00:00:07Z registry migration rejected: timed out after 60 seconds\n"
               "2026-12-01T00:00:09Z EVIDENCE_RECORDS_REFUSED: upload not found")
        self.assertEqual(H.classify(job(), raw)["category"], "timeout")
        self.assertNotIn("upload", H.failed_step_log(job(), raw))

    def test_success_cancelled_and_skip_are_not_failures(self):
        for conclusion in ("success", "cancelled", "skipped"):
            self.assertEqual(H.classify(job(conclusion=conclusion), "timed out after 60 seconds")["category"], conclusion)

    def test_unknown_never_inferred_as_flake(self):
        self.assertEqual(H.classify(job(), "2026-12-01T00:00:07Z unknown error")["category"], "unconfirmed")
        self.assertEqual(H.classify(job(), "")["category"], "unconfirmed")
        header = "2026-12-01T00:00:07Z suite 測試數 pass fail skip 秒 備註"
        self.assertEqual(H.classify(job(), header)["category"], "unconfirmed")
        comment = "2026-12-01T00:00:07Z # named withdrawals must fail as specified"
        self.assertEqual(H.classify(job(), comment)["category"], "unconfirmed")

    def test_attempts_are_kept_and_latest_statistics_do_not_double_count(self):
        rows = [job(1, 1), job(2, 2, "success"), job(3, 2, "cancelled")]
        run = {"id": 42, "run_attempt": 2, "head_sha": "a" * 40, "html_url": "https://github.com/run/42",
               "created_at": "2026-12-01T00:00:00Z", "conclusion": "success"}
        snapshot = {"collected_at": "2026-12-01T00:20:00Z", "runs": [run], "jobs": rows + [rows[0]]}
        result = H.summarize(snapshot, {"1": "2026-12-01T00:00:07Z timed out after 60 seconds"})
        self.assertEqual(result["scope"]["jobs"], 3, "L6_HISTORY_NO_DUPLICATE_JOBS")
        metric = result["jobs"]["browser (canvas 1/2)"]
        self.assertEqual(metric["all_attempts"]["n"], 2)
        self.assertEqual(metric["latest_attempts"]["n"], 1)
        self.assertEqual(metric["success_latest_attempts"]["n"], 1)
        self.assertEqual(result["retry_transitions"][0]["categories"], ["timeout"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
