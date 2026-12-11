#!/usr/bin/env python3
"""L3 合併就緒報告契約：真 Git 夾具、唯讀輸入，不執行 PR 程式。"""
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


CHECK_IDS = {"scope", "guards", "derived", "claims", "stack", "withdrawals", "decisions"}
STATES = {"observed", "needs_review", "unverified", "not_applicable"}
DECL_SCHEMA = "geometry-merge-readiness-declaration/1"
PROBE_SCHEMA = "geometry-merge-readiness-probe/1"
SUITE_PATH = "tests/suites.d/py__test_example.json"
READER_PATH = "geometry-guide/公理層-閱讀器.html"
FROZEN_PATH = "tests/mutants_results.json"
WITHDRAWAL_PATH = "tests/diagnostics/withdraw_example.py"


class MergeReadinessContract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="l3-report-test-")
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "L3 fixture")
        self.git("config", "user.email", "l3-fixture@example.invalid")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", str(self.repo / "no-hooks"))
        self.write("README.md", "# L3 夾具\n")
        self.write("app.py", "def value():\n    return 1\n")
        self.write("locked.py", "LOCKED = 'A'\n")
        self.write("tests/test_example.py", "import unittest\n\nclass Example(unittest.TestCase):\n    def test_value(self):\n        self.assertEqual(1, 1, 'OLD_ASSERTION')\n    def test_other(self):\n        self.assertTrue(True, 'OTHER_ASSERTION')\n")
        self.write("tests/timeout_example.py", "import subprocess\n\nsubprocess.run(['python', '-V'], timeout=60)\n")
        self.write("tests/test_pin.py", "SOURCE_SHA256 = '" + "ab" * 32 + "'\n")
        self.write("tests/golden/example.json", '{"value":1}\n')
        self.write("tests/skip_list.json", '["known_skip"]\n')
        self.write("tests/mutants.json", '[{"id":"M01","status":"active","source":"app.py"}]\n')
        self.write(SUITE_PATH, json.dumps({"name": "py:example", "kind": "python", "path": "tests/test_example.py", "timeout": 60, "expected": {"count": 2, "passed": 2, "failed": 0, "skipped": 0}}) + "\n")
        self.write(WITHDRAWAL_PATH, "# L3_SAMPLE_ASSERTION\nraise RuntimeError('L3_PR_PROGRAM_MUST_NOT_EXECUTE')\n")
        self.write("geometry-guide/sync_axiom_reader.py", "# L3 fixed fixture tool; never run by build_report.\n")
        self.write("決策佇列.md", "# 決策佇列\n\n## 2026-11-29 🔒 固定選擇\n\n`locked.py` 必須維持選項 A。\n\n## 尚未鎖定的討論\n\n這裡仍在討論。\n")
        self.root = self.commit("initial fixture")
        self.base = self.root
        self.head = None
        self.merge = None

    def git(self, *args):
        result = subprocess.run(["git", "-C", str(self.repo), *args], check=True, text=True, capture_output=True, env={**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"})
        return result.stdout.strip()

    def write(self, path, text):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")

    def commit(self, message):
        self.git("add", "--all")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def branch(self, name, start):
        self.git("checkout", "-q", "-B", name, start)

    def change(self, changes):
        self.branch("feature", self.base)
        for path, content in changes.items():
            if content is None:
                (self.repo / path).unlink()
            else:
                self.write(path, content)
        self.head = self.commit("feature change")
        self.merge = self.make_merge(self.base, self.head)
        return self.metadata()

    def make_merge(self, base, head, tree=None):
        tree = tree or self.git("rev-parse", head + "^{tree}")
        return self.git("commit-tree", tree, "-p", base, "-p", head, "-m", "synthetic PR merge")

    def changed_paths(self):
        return [path for path in self.git("diff", "--name-only", "-z", self.base, self.merge).split("\0") if path]

    def declaration(self, **updates):
        paths = self.changed_paths()
        value = {"schema": DECL_SCHEMA, "base": self.base, "head": self.head, "files": [{"path": path, "reason": "本片修改此來源的行為或測試"} for path in paths], "file_count": len(paths), "tests": [{"suite": "py:example", "expected": 2}], "withdrawals": [], "decisions": []}
        value.update(updates)
        return value

    def metadata(self, declaration=None, **updates):
        declaration = declaration if declaration is not None else self.declaration()
        value = {"number": 7, "repository": "ZhiQiYang/geometry-axiom", "title": "L3 夾具：改善 app value", "body": "只宣告本片資料；以下不是 shell。\n\n```merge-readiness\n" + json.dumps(declaration, ensure_ascii=False) + "\n```\n", "main_sha": self.base, "base": {"sha": self.base}, "head": {"sha": self.head}, "open_prs": []}
        value.update(updates)
        return value

    def checker(self):
        path = Path(__file__).with_name("merge_readiness.py")
        self.assertTrue(path.is_file(), "L3_CHECKER_ENTRYPOINT: T 已到達具名斷言，尚未套用 P")
        spec = importlib.util.spec_from_file_location("l3_merge_readiness_under_test", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    def report(self, metadata=None, probes=None):
        return self.checker().build_report(self.repo, self.base, self.head, self.merge, metadata or self.metadata(), probes=probes)

    def check(self, report, name):
        checks = report.get("checks", {})
        if isinstance(checks, list):
            checks = {item["id"]: item for item in checks}
        self.assertIn(name, checks, "L3_SEVEN_CHECKS_PRESENT: " + name)
        return checks[name]

    def findings(self, report, name):
        return self.check(report, name).get("findings", [])

    def finding_text(self, report, name):
        return json.dumps(self.findings(report, name), ensure_ascii=False)

    def has_path_finding(self, report, name, path, marker):
        findings = self.findings(report, name)
        self.assertTrue(findings, marker + ": 缺少逐項 finding")
        self.assertIn(path, json.dumps(findings, ensure_ascii=False), marker + ": 必須指到實際檔案")

    def probe(self, status="reproduced", **updates):
        content = (self.repo / READER_PATH).read_bytes()
        identity = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
        record = {"schema": PROBE_SCHEMA, "base": self.base, "head": self.head, "merge": self.merge, "merge_tree": self.git("rev-parse", self.merge + "^{tree}"), "tool_base": self.base, "groups": [{"id": "reader", "status": status, "commands": [{"argv": ["python3", "-B", "geometry-guide/sync_axiom_reader.py"], "rc": 0, "stdout_sha256": hashlib.sha256(b"L3 synthetic probe\n").hexdigest(), "stderr_sha256": hashlib.sha256(b"").hexdigest(), "timeout": False}], "tool_changes": [], "outputs": [{"path": READER_PATH, "before": identity, "after": dict(identity), "equal": True}]}]}
        record.update(updates)
        return record

    def test_report_is_advisory_and_has_seven_checks(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        result = self.report()
        self.assertIs(result.get("advisory"), True, "L3_ADVISORY_ONLY")
        self.assertNotEqual(result.get("merge_ready"), True, "L3_NO_MERGE_CERTIFICATE")
        for name in CHECK_IDS:
            self.assertIn(self.check(result, name)["status"], STATES, "L3_EXPLICIT_CHECK_STATUS: " + name)

    def test_scope_declared_unprotected_change_has_no_scope_problem(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        self.assertEqual(self.findings(self.report(), "scope"), [], "L3_SCOPE_DECLARED_NORMAL")

    def test_scope_lists_each_protected_path_even_when_declared(self):
        paths = {"公理層.md": "# fixture axiom\n", ".github/workflows/example.yml": "name: example\n", READER_PATH: "<p>reader</p>\n"}
        self.change(paths)
        result = self.report()
        for path in paths:
            with self.subTest(path=path):
                self.has_path_finding(result, "scope", path, "L3_SCOPE_PROTECTED_PATH")

    def test_scope_detects_undeclared_file(self):
        self.change({"app.py": "def value():\n    return 2\n", "unrelated.txt": "extra\n"})
        declared = self.declaration(files=[{"path": "app.py", "reason": "改 value"}])
        self.has_path_finding(self.report(self.metadata(declared)), "scope", "unrelated.txt", "L3_SCOPE_UNDECLARED_FILE")

    def test_guard_keeps_removed_assertion_visible_despite_equal_net_count(self):
        before = self.git("show", self.base + ":tests/test_example.py") + "\n"
        after = before.replace("self.assertEqual(1, 1, 'OLD_ASSERTION')", "self.assertEqual(2, 2, 'NEW_ASSERTION')")
        self.change({"tests/test_example.py": after})
        text = self.finding_text(self.report(), "guards")
        self.assertIn("OLD_ASSERTION", text, "L3_GUARD_REMOVED_ASSERTION_NOT_NET_COUNT")

    def test_guard_pure_addition_does_not_claim_removed_assertion(self):
        before = self.git("show", self.base + ":tests/test_example.py") + "\n"
        self.change({"tests/test_example.py": before + "    def test_added(self):\n        self.assertTrue(True, 'NEW_ASSERTION')\n"})
        self.assertEqual(self.findings(self.report(), "guards"), [], "L3_GUARD_PURE_ADDITION")

    def test_guard_lists_timeout_increase(self):
        self.change({"tests/timeout_example.py": "import subprocess\n\nsubprocess.run(['python', '-V'], timeout=120)\n"})
        self.has_path_finding(self.report(), "guards", "tests/timeout_example.py", "L3_GUARD_TIMEOUT_INCREASE")

    def test_guard_lists_expected_count_decrease(self):
        current = json.loads((self.repo / SUITE_PATH).read_text())
        current["expected"]["count"] = 1
        current["expected"]["passed"] = 1
        self.change({SUITE_PATH: json.dumps(current) + "\n"})
        self.has_path_finding(self.report(), "guards", SUITE_PATH, "L3_GUARD_EXPECTED_COUNT_DECREASE")

    def test_guard_lists_golden_change(self):
        self.change({"tests/golden/example.json": '{"value":2}\n'})
        self.has_path_finding(self.report(), "guards", "tests/golden/example.json", "L3_GUARD_GOLDEN_CHANGE")

    def test_guard_lists_byte_pin_change(self):
        self.change({"tests/test_pin.py": "SOURCE_SHA256 = '" + "cd" * 32 + "'\n"})
        self.has_path_finding(self.report(), "guards", "tests/test_pin.py", "L3_GUARD_BYTE_PIN_CHANGE")

    def test_guard_lists_skip_expansion(self):
        self.change({"tests/skip_list.json": '["known_skip", "new_skip"]\n'})
        self.has_path_finding(self.report(), "guards", "tests/skip_list.json", "L3_GUARD_SKIP_EXPANSION")

    def test_guard_lists_retired_mutant(self):
        self.change({"tests/mutants.json": '[{"id":"M01","status":"retired","source":"app.py"}]\n'})
        self.has_path_finding(self.report(), "guards", "tests/mutants.json", "L3_GUARD_RETIRED_MUTANT")

    def test_guard_lists_equivalent_mutant(self):
        self.change({"tests/mutants.json": '[{"id":"M01","status":"equivalent","source":"app.py"}]\n'})
        self.has_path_finding(self.report(), "guards", "tests/mutants.json", "L3_GUARD_EQUIVALENT_MUTANT")

    def test_derived_frozen_history_change_is_reported(self):
        self.write(FROZEN_PATH, '{"fixture":"fixed-history"}\n')
        self.base = self.commit("add frozen history")
        self.change({FROZEN_PATH: '{"fixture":"changed-history"}\n'})
        self.has_path_finding(self.report(), "derived", FROZEN_PATH, "L3_DERIVED_FROZEN_HISTORY_CHANGE")

    def test_derived_missing_probe_cannot_claim_reproduction(self):
        self.change({READER_PATH: "<p>reader</p>\n"})
        self.assertEqual(self.check(self.report(), "derived")["status"], "unverified", "L3_DERIVED_MISSING_PROBE_UNVERIFIED")

    def test_derived_wrong_tree_probe_cannot_claim_reproduction(self):
        self.change({READER_PATH: "<p>reader</p>\n"})
        record = self.probe(merge_tree="f" * 40)
        self.assertEqual(self.check(self.report(probes=record), "derived")["status"], "unverified", "L3_DERIVED_WRONG_TREE_UNVERIFIED")

    def test_derived_changed_tool_probe_cannot_claim_reproduction(self):
        self.change({READER_PATH: "<p>reader</p>\n"})
        record = self.probe()
        record["groups"][0]["tool_changes"] = ["geometry-guide/sync_axiom_reader.py"]
        self.assertEqual(self.check(self.report(probes=record), "derived")["status"], "unverified", "L3_DERIVED_CHANGED_TOOL_UNVERIFIED")

    def test_derived_validated_is_not_called_reproduced(self):
        self.change({READER_PATH: "<p>reader</p>\n"})
        record = self.probe(status="validated")
        check = self.check(self.report(probes=record), "derived")
        self.assertNotEqual(check.get("reproduced"), True, "L3_VALIDATION_NOT_REPRODUCTION")
        self.assertNotEqual(check.get("reproducible"), True, "L3_VALIDATION_NOT_REPRODUCIBLE")
        self.assertIn("validated", json.dumps(check), "L3_VALIDATION_RETAINS_DISTINCT_STATUS")

    def test_derived_matching_reproduction_keeps_identity(self):
        self.change({READER_PATH: "<p>reader</p>\n"})
        result = self.report(probes=self.probe())
        self.assertIs(result.get("advisory"), True, "L3_REPRODUCTION_REMAINS_ADVISORY")
        self.assertEqual(self.check(result, "derived")["status"], "observed", "L3_REPRODUCTION_IDENTITY_OBSERVED")
        self.assertIn(self.merge, json.dumps(result), "L3_REPRODUCTION_BINDS_MERGE")

    def test_claims_exact_declaration_matches_tree(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        self.assertEqual(self.findings(self.report(), "claims"), [], "L3_CLAIMS_EXACT_DECLARATION")

    def test_claims_wrong_base_and_head_are_listed(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        result = self.report(self.metadata(self.declaration(base="1" * 40, head="2" * 40)))
        text = self.finding_text(result, "claims")
        self.assertIn("base", text.lower(), "L3_CLAIMS_WRONG_BASE")
        self.assertIn("head", text.lower(), "L3_CLAIMS_WRONG_HEAD")

    def test_claims_wrong_file_count_is_listed(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        result = self.report(self.metadata(self.declaration(file_count=9)))
        self.assertTrue(self.findings(result, "claims"), "L3_CLAIMS_FILE_COUNT")

    def test_claims_wrong_native_test_count_is_listed(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        result = self.report(self.metadata(self.declaration(tests=[{"suite": "py:example", "expected": 99}])))
        self.assertIn("py:example", self.finding_text(result, "claims"), "L3_CLAIMS_NATIVE_COUNT")

    def test_claims_malformed_json_is_unverified(self):
        metadata = self.change({"app.py": "def value():\n    return 2\n"})
        metadata["body"] = '```merge-readiness\n{"schema":\n```\n'
        check = self.check(self.report(metadata), "claims")
        self.assertIn(check["status"], {"unverified", "needs_review"}, "L3_MALFORMED_DECLARATION_UNVERIFIED")
        self.assertTrue(check["findings"], "L3_MALFORMED_DECLARATION_DIAGNOSTIC")

    def test_claims_duplicate_json_keys_are_not_silently_accepted(self):
        metadata = self.change({"app.py": "def value():\n    return 2\n"})
        encoded = json.dumps(self.declaration())
        encoded = encoded[:-1] + ', "head": "' + self.head + '"}'
        metadata["body"] = "```merge-readiness\n" + encoded + "\n```\n"
        check = self.check(self.report(metadata), "claims")
        self.assertTrue(check["findings"], "L3_DUPLICATE_DECLARATION_KEY")
        self.assertIn(check["status"], {"unverified", "needs_review"}, "L3_DUPLICATE_KEY_NOT_OBSERVED_CLEAN")

    def test_stack_clean_history_is_not_reported_as_old_peer(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        self.assertEqual(self.findings(self.report(), "stack"), [], "L3_STACK_CLEAN_HISTORY")

    def test_stack_detects_old_peer_head_after_peer_advanced(self):
        self.branch("peer", self.root)
        self.write("peer.txt", "first\n")
        old = self.commit("peer old")
        self.write("peer.txt", "second\n")
        new = self.commit("peer new")
        self.branch("feature", old)
        self.write("app.py", "def value():\n    return 2\n")
        self.head = self.commit("child atop old peer")
        self.merge = self.make_merge(self.base, self.head)
        metadata = self.metadata(open_prs=[{"number": 8, "head_sha": new, "commits": [old, new], "history_complete": True}])
        findings = self.finding_text(self.report(metadata), "stack")
        self.assertIn(old, findings, "L3_STACK_OLD_PEER_HEAD")
        self.assertIn(new, findings, "L3_STACK_NEW_PEER_HEAD")

    def test_stack_peer_current_head_is_not_stale(self):
        self.branch("peer", self.root)
        self.write("peer.txt", "first\n")
        old = self.commit("peer old")
        self.write("peer.txt", "second\n")
        new = self.commit("peer new")
        self.branch("feature", new)
        self.write("app.py", "def value():\n    return 2\n")
        self.head = self.commit("child atop current peer")
        self.merge = self.make_merge(self.base, self.head)
        metadata = self.metadata(open_prs=[{"number": 8, "head_sha": new, "commits": [old, new], "history_complete": True}])
        self.assertEqual(self.findings(self.report(metadata), "stack"), [], "L3_STACK_CURRENT_PEER")

    def test_stack_reports_main_fix_reverted_to_ancestor_blob(self):
        self.write("app.py", "def value():\n    return 20\n")
        self.base = self.commit("main fixes app")
        self.branch("feature", self.root)
        self.write("README.md", "# child change\n")
        self.head = self.commit("old child branch")
        self.merge = self.make_merge(self.base, self.head)
        self.has_path_finding(self.report(), "stack", "app.py", "L3_STACK_MAIN_FIX_REVERTED")

    def test_withdrawal_existing_entry_and_marker_still_runtime_unverified(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        item = {"id": "W1", "entrypoint": WITHDRAWAL_PATH, "argv": [], "assertion": "L3_SAMPLE_ASSERTION"}
        result = self.report(self.metadata(self.declaration(withdrawals=[item])))
        self.assertEqual(self.check(result, "withdrawals")["status"], "unverified", "L3_WITHDRAWAL_SOURCE_IS_NOT_EXECUTION")

    def test_withdrawal_missing_entry_is_reported(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        item = {"id": "W1", "entrypoint": "tests/diagnostics/missing.py", "argv": [], "assertion": "L3_SAMPLE_ASSERTION"}
        result = self.report(self.metadata(self.declaration(withdrawals=[item])))
        self.has_path_finding(result, "withdrawals", item["entrypoint"], "L3_WITHDRAWAL_MISSING_ENTRY")

    def test_withdrawal_missing_assertion_is_reported(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        item = {"id": "W1", "entrypoint": WITHDRAWAL_PATH, "argv": [], "assertion": "L3_DOES_NOT_EXIST"}
        result = self.report(self.metadata(self.declaration(withdrawals=[item])))
        self.assertIn("L3_DOES_NOT_EXIST", self.finding_text(result, "withdrawals"), "L3_WITHDRAWAL_MISSING_ASSERTION")

    def test_decision_unrelated_file_is_not_a_locked_change(self):
        self.change({"README.md": "# unrelated documentation\n"})
        self.assertEqual(self.findings(self.report(), "decisions"), [], "L3_DECISION_UNRELATED_CHANGE")

    def test_decision_changed_locked_section_is_reported(self):
        queue = (self.repo / "決策佇列.md").read_text()
        self.change({"決策佇列.md": queue.replace("必須維持選項 A", "必須維持選項 B")})
        self.has_path_finding(self.report(), "decisions", "決策佇列.md", "L3_DECISION_LOCKED_SECTION")

    def test_decision_deleted_lock_marker_is_still_reported_from_base(self):
        queue = (self.repo / "決策佇列.md").read_text()
        self.change({"決策佇列.md": queue.replace("🔒 ", "")})
        self.has_path_finding(self.report(), "decisions", "決策佇列.md", "L3_DECISION_BASE_LOCK_NOT_REMOVED_BY_PR")

    def test_decision_explicit_backtick_path_is_reported(self):
        self.change({"locked.py": "LOCKED = 'B'\n"})
        self.has_path_finding(self.report(), "decisions", "locked.py", "L3_DECISION_EXPLICIT_PATH")

    def test_decision_nested_section_inherits_locked_parent(self):
        queue = (self.repo / "決策佇列.md").read_text()
        queue = queue.replace("`locked.py` 必須維持選項 A。", "`locked.py` 必須維持選項 A。\n\n### 子節\n\n子節也必須維持選項 A。")
        self.write("決策佇列.md", queue)
        self.base = self.commit("locked parent with nested section")
        self.change({"決策佇列.md": queue.replace("子節也必須維持選項 A", "子節改為選項 B")})
        self.has_path_finding(self.report(), "decisions", "決策佇列.md", "L3_DECISION_NESTED_LOCKED_SECTION")

    def test_decision_path_in_nested_locked_section_is_reported(self):
        queue = (self.repo / "決策佇列.md").read_text()
        queue = queue.replace("`locked.py` 必須維持選項 A。", "`locked.py` 必須維持選項 A。\n\n### 子節\n\n`nested.py` 也必須維持選項 A。")
        self.write("決策佇列.md", queue)
        self.write("nested.py", "CHOICE = 'A'\n")
        self.base = self.commit("nested locked path")
        self.change({"nested.py": "CHOICE = 'B'\n"})
        self.has_path_finding(self.report(), "decisions", "nested.py", "L3_DECISION_NESTED_EXPLICIT_PATH")

    def test_untrusted_metadata_head_is_not_silently_accepted(self):
        metadata = self.change({"app.py": "def value():\n    return 2\n"})
        metadata["head"]["sha"] = self.base
        checker = self.checker()
        try:
            result = checker.build_report(self.repo, self.base, self.head, self.merge, metadata)
        except (ValueError, RuntimeError):
            return
        self.assertTrue(any(self.findings(result, key) for key in CHECK_IDS), "L3_METADATA_HEAD_MISMATCH_REFUSED")
        self.assertNotEqual(result.get("merge_ready"), True, "L3_METADATA_MISMATCH_NO_CERTIFICATE")

    def test_untrusted_metadata_base_is_not_silently_accepted(self):
        metadata = self.change({"app.py": "def value():\n    return 2\n"})
        metadata["base"]["sha"] = self.head
        checker = self.checker()
        try:
            result = checker.build_report(self.repo, self.base, self.head, self.merge, metadata)
        except (ValueError, RuntimeError):
            return
        self.assertTrue(any(self.findings(result, key) for key in CHECK_IDS), "L3_METADATA_BASE_MISMATCH_REFUSED")

    def test_merge_parent_identity_is_checked(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        tree = self.git("rev-parse", self.head + "^{tree}")
        self.merge = self.git("commit-tree", tree, "-p", self.head, "-m", "not a PR merge")
        checker = self.checker()
        try:
            result = checker.build_report(self.repo, self.base, self.head, self.merge, self.metadata())
        except (ValueError, RuntimeError):
            return
        self.assertTrue(any(self.findings(result, key) for key in CHECK_IDS), "L3_MERGE_PARENTS_REFUSED")

    def test_two_merge_parents_must_be_the_requested_base_and_head(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        self.branch("other-base", self.base)
        self.write("other.txt", "different parent\n")
        other = self.commit("unrelated new base")
        self.merge = self.make_merge(other, self.head)
        checker = self.checker()
        try:
            result = checker.build_report(self.repo, self.base, self.head, self.merge, self.metadata())
        except (ValueError, RuntimeError):
            return
        self.assertTrue(any(self.findings(result, key) for key in CHECK_IDS), "L3_MERGE_PARENT_PAIR_REFUSED")

    def test_report_does_not_execute_declared_withdrawal_program(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        item = {"id": "W1", "entrypoint": WITHDRAWAL_PATH, "argv": [], "assertion": "L3_SAMPLE_ASSERTION"}
        result = self.report(self.metadata(self.declaration(withdrawals=[item])))
        self.assertIs(result.get("advisory"), True, "L3_NO_PR_PROGRAM_EXECUTION")

    def test_withdrawal_empty_declaration_is_not_an_execution_claim(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        check = self.check(self.report(self.metadata(self.declaration(withdrawals=[]))), "withdrawals")
        self.assertEqual(check["findings"], [], "L3_EMPTY_WITHDRAWALS_IS_NOT_A_CLAIM")
        self.assertEqual(check["status"], "not_applicable", "L3_EMPTY_WITHDRAWALS_NOT_APPLICABLE")

    def test_stack_reports_main_added_file_deleted_by_merge(self):
        self.write("main_fix.py", "GUARD = True\n")
        self.base = self.commit("main adds a new fix file")
        self.branch("feature", self.root)
        self.write("README.md", "# child changes documentation\n")
        self.head = self.commit("old child before the new main file")
        self.merge = self.make_merge(self.base, self.head)
        self.has_path_finding(self.report(), "stack", "main_fix.py", "L3_STACK_MAIN_ADDED_FILE_DELETED")

    def test_derived_inconsistent_before_after_cannot_claim_reproduction(self):
        self.change({READER_PATH: "<p>reader</p>\n"})
        record = self.probe()
        record["groups"][0]["outputs"][0]["before"] = {"bytes": 999, "sha256": "0" * 64}
        check = self.check(self.report(probes=record), "derived")
        self.assertEqual(check["status"], "unverified", "L3_DERIVED_CONTRADICTORY_IDENTITIES_UNVERIFIED")

    def test_derived_incomplete_command_record_cannot_claim_reproduction(self):
        self.change({READER_PATH: "<p>reader</p>\n"})
        for field in ("argv", "stdout_sha256", "stderr_sha256", "timeout"):
            with self.subTest(missing=field):
                record = self.probe()
                del record["groups"][0]["commands"][0][field]
                check = self.check(self.report(probes=record), "derived")
                self.assertEqual(check["status"], "unverified", "L3_DERIVED_COMMAND_RECORD_REQUIRED: " + field)
        for field, value in (("rc", False), ("timeout", 0)):
            with self.subTest(wrong_type=field):
                record = self.probe()
                record["groups"][0]["commands"][0][field] = value
                check = self.check(self.report(probes=record), "derived")
                self.assertEqual(check["status"], "unverified", "L3_DERIVED_COMMAND_RECORD_TYPES: " + field)

    def test_stack_large_diff_budget_is_reported_unverified(self):
        original = "".join("value_%04d = 'old'\n" % number for number in range(2000))
        self.write("app.py", original)
        self.root = self.commit("large common ancestor")
        self.write("app.py", original.replace("'old'", "'main'"))
        self.base = self.commit("main updates large file")
        self.branch("feature", self.root)
        self.write("app.py", original.replace("'old'", "'feature'"))
        self.head = self.commit("feature updates large file differently")
        self.merge = self.make_merge(self.base, self.head)
        result = self.report()
        self.assertEqual(self.check(result, "stack")["status"], "unverified", "L3_STACK_LARGE_DIFF_UNVERIFIED")
        self.has_path_finding(result, "stack", "app.py", "L3_STACK_LARGE_DIFF_HAS_DIAGNOSTIC")

    def test_withdrawal_missing_assertion_has_a_missing_diagnostic(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        item = {"id": "W1", "entrypoint": WITHDRAWAL_PATH, "argv": [], "assertion": "L3_DOES_NOT_EXIST"}
        result = self.report(self.metadata(self.declaration(withdrawals=[item])))
        missing = [finding for finding in self.findings(result, "withdrawals")
                   if finding.get("path") == WITHDRAWAL_PATH
                   and item["assertion"] in json.dumps(finding, ensure_ascii=False)
                   and any(word in (str(finding.get("code", "")) + " " + str(finding.get("message", "")))
                           for word in ("MISSING", "missing", "缺少", "不存在", "沒有"))]
        self.assertTrue(missing, "L3_WITHDRAWAL_MISSING_ASSERTION_DIAGNOSTIC")

    def test_malformed_probe_group_or_output_is_reported_unverified(self):
        self.change({READER_PATH: "<p>reader</p>\n"})
        for malformed in ("group", "output"):
            with self.subTest(malformed=malformed):
                record = self.probe()
                if malformed == "group":
                    record["groups"] = [None]
                else:
                    record["groups"][0]["outputs"] = [None]
                try:
                    result = self.report(probes=record)
                except AttributeError as error:
                    self.fail("L3_MALFORMED_PROBE_MUST_NOT_RAISE_ATTRIBUTE_ERROR: " + str(error))
                self.assertEqual(self.check(result, "derived")["status"], "unverified", "L3_MALFORMED_PROBE_UNVERIFIED")

    def test_changed_file_budget_is_reported_unverified(self):
        self.change({"app.py": "def value():\n    return 2\n", "other.txt": "extra\n"})
        checker = self.checker()
        self.assertTrue(hasattr(checker, "MAX_CHANGED_FILES"), "L3_CHANGED_FILES_BUDGET_ENTRYPOINT")
        with mock.patch.object(checker, "MAX_CHANGED_FILES", 1):
            result = checker.build_report(self.repo, self.base, self.head, self.merge, self.metadata())
        checks = [self.check(result, name) for name in CHECK_IDS]
        self.assertTrue(any(check["status"] == "unverified" for check in checks), "L3_CHANGED_FILES_BUDGET_UNVERIFIED")
        diagnostics = json.dumps([finding for check in checks for finding in check["findings"]], ensure_ascii=False).lower()
        self.assertTrue(any(word in diagnostics for word in ("budget", "上限", "超過", "超出")), "L3_CHANGED_FILES_BUDGET_DIAGNOSTIC")

    def test_total_blob_budget_is_reported_unverified(self):
        self.change({"app.py": "def value():\n    return 2\n"})
        checker = self.checker()
        self.assertTrue(hasattr(checker, "MAX_TOTAL_BLOB_BYTES"), "L3_TOTAL_BLOB_BUDGET_ENTRYPOINT")
        with mock.patch.object(checker, "MAX_TOTAL_BLOB_BYTES", 1):
            result = checker.build_report(self.repo, self.base, self.head, self.merge, self.metadata())
        checks = [self.check(result, name) for name in CHECK_IDS]
        self.assertTrue(any(check["status"] == "unverified" for check in checks), "L3_TOTAL_BLOB_BUDGET_UNVERIFIED")
        diagnostics = json.dumps([finding for check in checks for finding in check["findings"]], ensure_ascii=False).lower()
        self.assertTrue(any(word in diagnostics for word in ("budget", "上限", "超過", "超出")), "L3_TOTAL_BLOB_BUDGET_DIAGNOSTIC")


if __name__ == "__main__":
    unittest.main(verbosity=2)
