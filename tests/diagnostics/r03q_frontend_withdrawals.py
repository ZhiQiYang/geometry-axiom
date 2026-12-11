"""Bounded, named 0/1/0 withdrawals against the shipping Node protocol suite.

The mirror never edits the caller's checkout. Raw commands, exits and original
stdout/stderr are generated under --out. Chrome and formal CI receipts are not
claimed by this diagnostic. Only a named ERR_ASSERTION in the failing-test
report is a kill; a timeout, runtime exception or import failure is blocked.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

TEST = "tests/test_framing_openings_session.js"
SESSION = "geometry-web/framing-template-session.js"
RECIPES = "geometry-web/framing-recipes.js"
PRODUCT = [RECIPES, SESSION, "geometry-web/framing-template-workspace.js", "geometry-web/panel-fill-workspace.js"]
MUTANTS = [
    ("QH_POLICY", RECIPES, "'flat-ceiling/4':Object.freeze({enabled:true,", "'flat-ceiling/4':Object.freeze({enabled:false,", "R03Q_H_POLICY", "R03Q_H01"),
    ("QH_PIN", RECIPES, "if(known&&r.template.policyFingerprint!==known.policyFingerprint)", "if(known&&r.template.version!==4&&r.template.policyFingerprint!==known.policyFingerprint)", "R03Q_H_PIN", "R03Q_H01"),
    ("QH_READ_KEYS", SESSION, "openings?validOpeningSources(r.source):r.source.holes===0", "openings?true:r.source.holes===0", "R03Q_H_READ_KEYS", "R03Q_H04"),
    ("QH_KIND", SESSION, "!openingKinds.includes(row.kind)", "false", "R03Q_H_EXPLICIT", "R03Q_H03"),
    ("QH_SOURCE_KEY", SESSION, "row.key!==source.openings[i].key", "false", "R03Q_H_EXPLICIT", "R03Q_H03"),
    ("QH_UTF8_LIMIT", SESSION, "new TextEncoder().encode(row.classificationSource).length>512", "row.classificationSource.length>512", "R03Q_H_EXPLICIT", "R03Q_H03"),
    ("QH_PREVIEW_BINDINGS", SESSION, "profile(this.template).generator==='openings'&&!same(r?.preview?.openings,this.selectedSource?.openings)", "false", "R03Q_H_PREVIEW_BINDINGS", "R03Q_H04"),
    ("QH_PAYLOAD", SESSION, "{openings:selectedOpenings(this.readResult.source,this.selectedSource.openings)}", "{openings:[]}", "R03Q_H_PAYLOAD", "R03Q_H03"),
    ("QH_NO_LOAD_UPGRADE", SESSION, "this.collection=clone(value); // FT_H11_COLD_OPEN_NO_SEARCH", "this.collection=clone(value);if(this.template.version===4)this.collection.recipes.forEach(r=>{if(r.template.version===4)r.template.version=2;}); // FT_H11_COLD_OPEN_NO_SEARCH", "R03Q_H_RESTORE_EXACT", "R03Q_H07"),
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def assert_named_red(text, marker):
    if not marker or "✖ failing tests:" not in text:
        raise AssertionError("missing failing-test assertion report")
    failures = text.split("✖ failing tests:", 1)[1]
    errors = re.findall(r"^  ((?:[A-Za-z_$][\w.$]*)?Error)(?: \[([^\]]+)\])?: ?([^\n]*)$", failures, re.MULTILINE)
    count = re.search(r"^ℹ fail (\d+)$", text, re.MULTILINE)
    if (not errors or not count or len(errors) != int(count.group(1))
            or any(kind != "AssertionError" or code != "ERR_ASSERTION" for kind, code, _ in errors)
            or not any(marker in message for _, _, message in errors)
            or any(word in text for word in ("ERR_MODULE_NOT_FOUND", "MODULE_NOT_FOUND", "SyntaxError", "ReferenceError", "ENOENT"))):
        raise AssertionError("blocked runtime failure or not its named ERR_ASSERTION")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base", required=True, help="Exact preceding H2 T head, with Q disabled")
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    base = args.base
    if re.fullmatch("[a-f0-9]{40}", base) is None:
        parser.error("--base must be a complete SHA")
    out.mkdir(parents=True, exist_ok=False)
    mirror = out / "mirror"
    # Copy shipping JavaScript dependencies, not links back into a live checkout.
    shutil.copytree(repo / "geometry-web", mirror / "geometry-web", ignore=shutil.ignore_patterns("canvas-registry", "docs", "prototypes", "*.png", "*.jpg", "*.zip", "__pycache__"))
    for directory in ("geometry-app", "geometry-templates"):
        shutil.copytree(repo / directory, mirror / directory, ignore=shutil.ignore_patterns("__pycache__"))
    (mirror / "geometry-core").mkdir()
    shutil.copyfile(repo / "geometry-core/interval-allocation.js", mirror / "geometry-core/interval-allocation.js")
    (mirror / "tests").mkdir()
    shutil.copytree(repo / "tests/fixtures", mirror / "tests/fixtures")
    tests = [TEST, "tests/test_framing_template_session.js", "tests/test_framing_recipe_project_store.js"]
    for file in tests:
        shutil.copyfile(repo / file, mirror / file)
    originals = {file: (repo / file).read_bytes() for file in PRODUCT}
    command = ["node", "--test", "--test-reporter=spec", TEST]
    results = []

    def run(name, expected, marker=None, commands=None, expected_tests=None):
        cmd = commands or command
        completed = subprocess.run(cmd, cwd=mirror, capture_output=True, timeout=30)
        (out / (name + ".stdout")).write_bytes(completed.stdout)
        (out / (name + ".stderr")).write_bytes(completed.stderr)
        (out / (name + ".exit")).write_text(str(completed.returncode) + "\n")
        row = {"id": name, "command": cmd, "cwd": str(mirror), "exit": completed.returncode,
               "stdout": {"bytes": len(completed.stdout), "sha256": sha(completed.stdout)},
               "stderr": {"bytes": len(completed.stderr), "sha256": sha(completed.stderr)}}
        results.append(row)
        text = (completed.stdout + completed.stderr).decode("utf-8", errors="replace")
        if completed.returncode != expected:
            raise AssertionError(f"{name}: expected exit {expected}, got {completed.returncode}")
        if expected_tests is not None and not re.search(r"^ℹ tests " + str(expected_tests) + r"$", text, re.MULTILINE):
            raise AssertionError(f"{name}: the selected test did not run exactly once")
        if expected:
            try:
                assert_named_red(text, marker)
            except AssertionError as error:
                raise AssertionError(f"{name}: {error}") from error
        print(json.dumps({"id": name, "exit": completed.returncode, "marker": marker}, ensure_ascii=False), flush=True)
        return row

    try:
        for file in PRODUCT:
            source_bytes = subprocess.run(["git", "show", base + ":" + file], cwd=repo, capture_output=True, check=True, timeout=30).stdout
            (mirror / file).write_bytes(source_bytes)
        run("T-only", 1, "R03Q_H_POLICY")
        for file, data in originals.items():
            (mirror / file).write_bytes(data)
        run("P-all", 0, commands=["node", "--test", "--test-reporter=spec", *tests])
        for name, file, needle, replacement, marker, test_id in MUTANTS:
            data = originals[file].decode("utf-8")
            if data.count(needle) != 1:
                raise AssertionError(name + ": mutation needle must occur exactly once")
            selected = ["node", "--test", "--test-reporter=spec", "--test-name-pattern=^" + test_id + " ", TEST]
            run(name + ".before", 0, commands=selected, expected_tests=1)
            (mirror / file).write_text(data.replace(needle, replacement), encoding="utf-8", newline="")
            try:
                run(name + ".withdrawn", 1, marker, commands=selected, expected_tests=1)
            finally:
                (mirror / file).write_bytes(originals[file])
            run(name + ".restored", 0, commands=selected, expected_tests=1)
        report = {"schema": "r03q-frontend-withdrawals/1", "base": base, "tests": tests,
                  "products": {p: {"bytes": len(v), "sha256": sha(v)} for p, v in originals.items()},
                  "mutations": [m[0] for m in MUTANTS], "results": results, "chromium": "not run"}
        (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print("R03Q_FRONTEND_WITHDRAWALS " + json.dumps({"count": len(MUTANTS), "sequences": [[0, 1, 0] for _ in MUTANTS], "report": str(out / "report.json")}), flush=True)
    finally:
        # The raw output is the proof; disposable mirror is not a deliverable.
        shutil.rmtree(mirror)


if __name__ == "__main__":
    main()
