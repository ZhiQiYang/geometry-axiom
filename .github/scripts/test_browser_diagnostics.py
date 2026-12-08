"""R550：實際執行 workflow 的診斷派發片段；不冒充真 Chromium 驗收。"""
from pathlib import Path
import json
import os
import re
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/integration-tests.yml"
SCRIPTS = (
    "tests/diagnostics/r13_summary_long_name_browser.cjs",
    "tests/diagnostics/r13_library_card_layout_browser.cjs",
)


def job(text, name):
    match = re.search(r"(?m)^  " + re.escape(name) + r":\n", text)
    if match is None:
        return ""
    following = re.search(r"(?m)^  [a-z][a-z0-9-]*:\n", text[match.end():])
    return text[match.start():match.end() + following.start()] if following else text[match.start():]


class BrowserDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.workflow = WORKFLOW.read_text(encoding="utf-8")
        self.browser = job(self.workflow, "browser")

    def dispatch(self, failure="", missing=""):
        match = re.search(r"(?ms)^            diagnostics\)\n(.*?)\s*;;", self.browser)
        self.assertIsNotNone(match, "R550_DIAGNOSTICS_DISPATCH_REQUIRED")
        body = textwrap.dedent(match.group(1))
        with tempfile.TemporaryDirectory(prefix="r550-diagnostics-") as directory:
            root = Path(directory)
            for relative in SCRIPTS:
                if relative == missing:
                    continue
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture only\n", encoding="utf-8")
            binary = root / "bin"
            binary.mkdir()
            node = binary / "node"
            node.write_text(textwrap.dedent('''\
                #!/usr/bin/env python3
                import json, os, pathlib, sys
                script = sys.argv[1]
                with open(os.environ["R550_CALLS"], "a", encoding="utf-8") as handle:
                    handle.write(json.dumps({"script": script, "url": os.environ.get("GEOMETRY_TEST_URL")}) + "\\n")
                print("fixture node " + script, flush=True)
                if not pathlib.Path(script).is_file():
                    print("fixture missing " + script, file=sys.stderr)
                    sys.exit(9)
                sys.exit(17 if script == os.environ.get("R550_FAIL") else 0)
                '''), encoding="utf-8")
            node.chmod(0o755)
            calls = root / "calls.jsonl"
            env = dict(os.environ, PATH=str(binary) + os.pathsep + os.environ["PATH"],
                       R550_CALLS=str(calls), R550_FAIL=failure, RUNNER_TEMP=str(root / "raw"),
                       GEOMETRY_TEST_URL="http://127.0.0.1:18839/")
            # 與現行 workflow 相同：case 之前 set +e，case 的結束碼由 status=$? 保存。
            result = subprocess.run(["bash", "-o", "pipefail", "-c",
                                     "set +e\n" + body + "\nstatus=$?\nexit \"$status\"\n"],
                                    cwd=root, env=env, capture_output=True, text=True)
            rows = [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []
            logs = {p.name: p.read_text(encoding="utf-8") for p in (root / "raw").rglob("*.log")}
            return result, rows, logs

    def test_r550_dispatch_runs_each_registered_script_once_and_keeps_raw_logs(self):
        result, rows, logs = self.dispatch()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual([row["script"] for row in rows], list(SCRIPTS), "R550_DIAGNOSTICS_EXACT_ENTRY_POINTS")
        self.assertTrue(all(row["url"] == "http://127.0.0.1:18839/" for row in rows),
                        "R550_DIAGNOSTICS_ISOLATED_URL_INHERITED")
        for relative in SCRIPTS:
            self.assertIn("fixture node " + relative, logs.get(Path(relative).stem + ".log", ""),
                          "R550_DIAGNOSTICS_RAW_OUTPUT_REQUIRED")
            self.assertIn("R550_DIAGNOSTIC_EXIT script=" + relative + " child=0 capture=0",
                          logs.get(Path(relative).stem + ".log", ""), "R550_DIAGNOSTICS_CHILD_EXIT_LOGGED")

    def test_r550_child_failure_stays_red_and_does_not_hide_other_scripts(self):
        for relative in SCRIPTS:
            with self.subTest(script=relative):
                result, rows, logs = self.dispatch(failure=relative)
                self.assertNotEqual(result.returncode, 0, "R550_DIAGNOSTICS_CHILD_FAILURE_PROPAGATES")
                self.assertEqual([row["script"] for row in rows], list(SCRIPTS),
                                 "R550_DIAGNOSTICS_ALL_SCRIPTS_ATTEMPTED")
                self.assertIn("R550_DIAGNOSTIC_EXIT script=" + relative + " child=17 capture=0",
                              logs.get(Path(relative).stem + ".log", ""), "R550_DIAGNOSTICS_CHILD_EXIT_LOGGED")

    def test_r550_missing_script_is_a_failure_not_a_skip(self):
        result, rows, logs = self.dispatch(missing=SCRIPTS[0])
        self.assertNotEqual(result.returncode, 0, "R550_DIAGNOSTICS_MISSING_SCRIPT_FAILS")
        self.assertEqual([row["script"] for row in rows], list(SCRIPTS))
        self.assertIn("fixture missing " + SCRIPTS[0], logs.get(Path(SCRIPTS[0]).stem + ".log", ""))

    def test_r550_matrix_uses_owned_service_and_existing_permissions(self):
        self.assertRegex(self.browser, r"- suite: diagnostics\n\s+timeout: 15\n",
                         "R550_DIAGNOSTICS_MATRIX_REQUIRED")
        self.assertIn("GEOMETRY_TEST_URL: http://127.0.0.1:18839/", self.browser)
        self.assertIn("GEOMETRY_FEEDBACK_DIR: /tmp/geometry-integration-feedback", self.browser)
        self.assertIn("start_local.py --port 18839", self.browser)
        self.assertIn("runtime_version.py --probe 18839", self.browser)
        self.assertIn('kill "$server"', self.browser)
        self.assertIn("needs: path-scope", self.browser)
        self.assertNotIn("continue-on-error", self.browser)
        self.assertEqual(re.search(r"(?ms)^permissions:\n(.*?)(?=^\S)", self.workflow).group(1).strip(),
                         "contents: read\n  actions: write", "R550_NO_ADDITIONAL_PERMISSIONS")
        self.assertNotRegex(self.browser, r"(?m)^    permissions:")
        self.assertIn('test "$BROWSER_RESULT" = success', job(self.workflow, "browser-canvas-complete"))
        self.assertIn("python3 -B .github/scripts/test_browser_diagnostics.py", job(self.workflow, "path-scope"),
                      "R550_DIAGNOSTICS_WIRING_GATE_REQUIRED")

    def test_r550_locked_playwright_and_raw_artifact_are_wired(self):
        self.assertIn("npm ci --prefix .github/browser-diagnostics --ignore-scripts --no-audit --no-fund", self.browser,
                      "R550_DIAGNOSTICS_DEPENDENCY_INSTALL_REQUIRED")
        self.assertIn('export NODE_PATH="$PWD/.github/browser-diagnostics/node_modules"', self.browser)
        self.assertIn("if: always() && matrix.suite == 'diagnostics'", self.browser)
        self.assertIn("name: browser-diagnostics", self.browser)
        self.assertIn("${{ runner.temp }}/browser-diagnostics/", self.browser)
        self.assertIn("/tmp/geometry-integration-server.log", self.browser)
        package = ROOT / ".github/browser-diagnostics/package.json"
        lock = ROOT / ".github/browser-diagnostics/package-lock.json"
        self.assertTrue(package.is_file() and lock.is_file(), "R550_DIAGNOSTICS_LOCKFILE_REQUIRED")
        specification = json.loads(package.read_text(encoding="utf-8"))
        frozen = json.loads(lock.read_text(encoding="utf-8"))
        version = specification["dependencies"]["playwright"]
        self.assertRegex(version, r"^\d+\.\d+\.\d+$", "R550_DIAGNOSTICS_EXACT_PLAYWRIGHT_VERSION")
        self.assertEqual(frozen["packages"][""]["dependencies"]["playwright"], version)
        self.assertEqual(frozen["packages"]["node_modules/playwright"]["version"], version)
        self.assertTrue(frozen["packages"]["node_modules/playwright"]["integrity"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
