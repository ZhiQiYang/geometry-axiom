"""#118 parameters.inc 靜態審查的實跑查證（未登錄診斷檔，不屬任何 suite）。

三個具名 marker 對應審查第 1–3 項，全部經真 bridge，不用測試端求值器：

  P118_PARAMETER_AST_DEPTH_32_IS_IDENTICAL_ACROSS_ALL_ENTRY_PATHS
      同一個 canonical AST（n 個 neg 包一個 literal）經 `input` 文字、`expression` 直接 AST、
      `import-parameters` 做法包三條入口，接受／拒絕必須一致。只比三路是否同判，
      不替「32 層」選計數法（根算第 1 層或第 0 層）——那是待決定的事。
  P118_PARAMETER_SCENE_REJECTION_USES_CURRENT_RECORD_ONLY
      先讓參數預覽留下 I38 DIV_ZERO，再原子載入壞的 parameter block；拒絕訊息只能描述本次紀錄。
  P118_PARAMETER_SCENE_JSON_DIAGNOSTIC_SURVIVES_CLEANUP
      parameter record 的 base64 可解但 JSON 壞掉時，parser 的具體原因要穿過 scene loader。

執行（bridge 必須是 tests/binaries.py 認可的 fresh exe）：
    GEOMETRY_TEST_BRIDGE=<bridge> python3 -B tests/diagnostics/p118_parameters_inc_review.py
"""
import base64
import json
from pathlib import Path
import sys
import unittest

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from tests import test_engineering_core as harness  # noqa: E402

DEPTH = "P118_PARAMETER_AST_DEPTH_32_IS_IDENTICAL_ACROSS_ALL_ENTRY_PATHS"
STALE = "P118_PARAMETER_SCENE_REJECTION_USES_CURRENT_RECORD_ONLY"
PARSER = "P118_PARAMETER_SCENE_JSON_DIAGNOSTIC_SURVIVES_CLEANUP"


def literal():
    return {"op": "literal", "num": "1", "den": "1", "unit": "1"}


def negated(n):
    node = literal()
    for _ in range(n):
        node = {"op": "neg", "left": node}
    return node


def encoded(value):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


class P118ParametersReview(unittest.TestCase):
    setUpClass = classmethod(harness.EngineeringCore.setUpClass.__func__)
    setUp = harness.EngineeringCore.setUp
    command = harness.EngineeringCore.command
    read = harness.EngineeringCore.read
    request = harness.EngineeringCore.request

    def put(self, field):
        value = {"id": 1, "name": "x", "fields": [dict({"id": 1, "name": "a", "type": "ratio"}, **field)]}
        return [{"op": "put-parameter", "value": value}]

    def entry_validity(self, negs):
        package = {"schema": "geometry-parameters/1", "cards": [{"id": 5, "name": "x", "fields": [
            {"id": 1, "name": "a", "type": "ratio", "expression": negated(negs)}]}]}
        paths = {
            "input": self.put({"input": "=" + "-" * negs + "1"}),
            "expression": self.put({"expression": negated(negs)}),
            "import-parameters": [{"op": "import-parameters", "value": package}],
        }
        result = {}
        for name, operations in paths.items():
            r = self.request(operations)
            self.assertTrue(r["ok"], r)
            result[name] = (r["preview"]["valid"], json.dumps(r, ensure_ascii=False))
        return result

    def test_ast_depth_is_identical_across_entry_paths(self):
        before = self.command("dump")["text"]
        revision = self.read()["revision"]
        for negs in (31, 32, 33):
            with self.subTest(negs=negs):
                outcome = self.entry_validity(negs)
                verdicts = {name: valid for name, (valid, _) in outcome.items()}
                self.assertEqual(1, len(set(verdicts.values())),
                                 "%s: %d neg + literal (%d AST levels) judged differently per entry: %s"
                                 % (DEPTH, negs, negs + 1, verdicts))
                for name, (valid, text) in outcome.items():
                    if not valid:
                        self.assertIn("UNSUPPORTED/CAPACITY", text, "%s: %s rejection is not a capacity error" % (DEPTH, name))
        self.assertEqual(before, self.command("dump")["text"], DEPTH + ": previews wrote World")
        self.assertEqual(revision, self.read()["revision"], DEPTH + ": previews moved revision")

    def load_block(self, rows):
        path = self.directory / "p118.scene"
        path.write_text("\n".join(["requires parameters/1", "parameters begin", *rows, "parameters end", ""]), encoding="utf-8")
        return self.command("loadfile " + str(path))

    def test_scene_rejection_uses_current_record_only(self):
        poisoned = self.request(self.put({"input": "=1/0"}))
        self.assertIn("I38 DIV_ZERO", json.dumps(poisoned, ensure_ascii=False), STALE + ": setup must leave DIV_ZERO")
        before = self.command("dump")["text"]
        revision = self.read()["revision"]
        card = "parameters card " + encoded({"id": 8, "name": "c", "nextFieldId": 2})
        field = "parameters field " + encoded({"parameterId": 8, "id": 1, "name": "f", "type": 2, "expression": literal()})
        cases = {
            "duplicate card identity": ([card, card, field], 4),
            "invalid base64": (["parameters card !!!!"], 3),
            "nested parameters begin": (["parameters begin"], 3),
        }
        for name, (rows, line) in cases.items():
            with self.subTest(case=name):
                r = self.load_block(rows)
                self.assertFalse(r["ok"], r)
                error = r.get("error", "")
                self.assertTrue(error.startswith("line %d: " % line), "%s: %s wrong line: %r" % (STALE, name, error))
                for stale in ("DIV_ZERO", "[1:1 x.a]"):
                    self.assertNotIn(stale, error, "%s: %s reports the previous preview: %r" % (STALE, name, error))
                self.assertIn("I39", error, "%s: %s is not an I39 block rejection: %r" % (STALE, name, error))
                self.assertEqual(before, self.command("dump")["text"], STALE + ": rejected load wrote World")
                self.assertEqual(revision, self.read()["revision"], STALE + ": rejected load moved revision")

    def test_scene_json_diagnostic_survives_cleanup(self):
        before = self.command("dump")["text"]
        revision = self.read()["revision"]
        cases = {
            "Duplicate JSON object key": '{"id":8,"id":8,"name":"c","nextFieldId":2}',
            "Missing colon after JSON key": '{"id" 8,"name":"c","nextFieldId":2}',
            "Trailing data after JSON value": '{"id":8,"name":"c","nextFieldId":2} x',
        }
        for reason, text in cases.items():
            with self.subTest(reason=reason):
                r = self.load_block(["parameters card " + encoded(text)])
                self.assertFalse(r["ok"], r)
                error = r.get("error", "")
                self.assertTrue(error.startswith("line 3: "), "%s: wrong line: %r" % (PARSER, error))
                self.assertIn("I39", error, "%s: not an I39 block rejection: %r" % (PARSER, error))
                self.assertIn(reason, error, "%s: parser reason %r lost: %r" % (PARSER, reason, error))
                self.assertEqual(before, self.command("dump")["text"], PARSER + ": rejected load wrote World")
                self.assertEqual(revision, self.read()["revision"], PARSER + ": rejected load moved revision")


if __name__ == "__main__":
    unittest.main()
