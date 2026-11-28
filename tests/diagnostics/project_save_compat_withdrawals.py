"""Named 0/1/0 X2 withdrawals in isolated Node module loaders, with bounded waits.

A red counts only from the structured test event of the one selected test: the failure
must be the test's own AssertionError (code ERR_ASSERTION) whose message is exactly the
required assertion. Text found elsewhere in TAP, stacks or diagnostics never qualifies.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "geometry-web/project-store.js"
TEST = "tests/test_project_save_compat.js"
GUARD = '''    // An explicit version must be readable before normalization can select an
    // output format. Inspect the descriptor without invoking an input getter.
    const declaredFormat = Object.getOwnPropertyDescriptor(manifest, "format");
    if (declaredFormat) {
      if (!Object.hasOwn(declaredFormat, "value")) fail("專案資料欄位不合法。");
      formatPolicy(declaredFormat.value);
    }
'''


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise AssertionError("X2_MUTATION_ANCHOR: expected one exact occurrence")
    return source.replace(old, new, 1)


# Negative self-tests for the classifier itself: each spoof makes the selected test fail
# for an unrelated reason while the raw output still carries the required assertion text.
SPOOF_TEST, SPOOF_ASSERTION = "X2_HISTORY_canvas-9_ENTRY_BYTES", "X2_ENTRY_SET:canvas-9"
UNPACK_ANCHOR = "  async function unpack(bytes, zip) {\n"
SPOOFS = [
    ("X2_WITHDRAWAL_REJECTS_NON_ASSERTION_SPOOF",
     UNPACK_ANCHOR + '    throw new TypeError("unrelated decoder crash: X2_ENTRY_SET:canvas-9 ERR_ASSERTION");\n'),
    ("X2_WITHDRAWAL_REJECTS_UNRELATED_ASSERTION_SPOOF",
     UNPACK_ANCHOR + '    if (!globalThis.__x2Spoof) { globalThis.__x2Spoof = true;\n'
     '      try { const r = await unpack(bytes, zip); r.manifest.format = "X2_ENTRY_SET:canvas-9 ERR_ASSERTION"; return r; }\n'
     '      finally { globalThis.__x2Spoof = false; } }\n'),
]


# Emits one JSON line per test outcome; the TAP reporter still writes the human log.
REPORTER = r'''export default async function* x2Events(source) {
  for await (const event of source) {
    if (event.type !== "test:pass" && event.type !== "test:fail") continue;
    const data = event.data, error = data.details && data.details.error;
    const cause = error && error.cause;
    const describe = value => value && typeof value === "object"
      ? {name: value.name ?? null, code: value.code ?? null, message: typeof value.message === "string" ? value.message : null}
      : {name: null, code: null, message: null, primitive: String(value)};
    yield JSON.stringify({type: event.type, name: data.name, nesting: data.nesting,
      skip: data.skip ?? false, todo: data.todo ?? false,
      error: error ? {code: error.code ?? null, failureType: error.failureType ?? null,
                      cause: cause === undefined ? null : describe(cause)} : null}) + "\n";
  }
}
'''


class Runner:
    """Runs one selected Node test against a candidate product source, bounded to 45 s."""

    def __init__(self, scratch, out):
        self.scratch, self.out = scratch, out
        self.candidate, self.hook = scratch / "candidate.js", scratch / "loader.cjs"
        self.reporter, self.events = scratch / "x2-events.mjs", scratch / "events.jsonl"
        self.reporter.write_text(REPORTER, encoding="utf-8")
        self.hook.write_text(
            "const Module=require('node:module'),fs=require('node:fs');\n"
            "const original=Module._extensions['.js'];\n"
            "Module._extensions['.js']=function(module,filename){\n"
            "if(filename===" + json.dumps(str(SOURCE)) + ") return module._compile(fs.readFileSync("
            + json.dumps(str(self.candidate)) + ",'utf8'),filename);\n"
            "return original(module,filename);};\n", encoding="utf-8")

    def run(self, label, test, text):
        self.candidate.write_text(text, encoding="utf-8")
        if self.events.exists():
            self.events.unlink()
        command = ["node", "--require", str(self.hook), "--test",
                   "--test-reporter=tap", "--test-reporter-destination=stdout",
                   "--test-reporter=" + self.reporter.as_uri(), "--test-reporter-destination=" + str(self.events),
                   "--test-name-pattern=^" + re.escape(test) + "$", TEST]
        run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=45)
        raw = run.stdout + run.stderr
        (self.out / (label + ".log")).write_text(raw, encoding="utf-8")
        try:
            events = [json.loads(line) for line in self.events.read_text(encoding="utf-8").splitlines() if line]
        except (OSError, ValueError):
            events = None
        (self.out / (label + ".events.json")).write_text(json.dumps(events, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return command, run.returncode, (raw, events)


def own_assertion_message(message, assertion):
    """The assertion's own message line, not text Node appends after it or found elsewhere.

    Node 24 appends a blank line and the actual/expected diff after a custom message, and
    assert.rejects/throws with a message report "Missing expected rejection (…): <message>".
    """
    if not isinstance(message, str):
        return False
    first = message.split("\n", 1)[0]
    return first == assertion or re.fullmatch(
        r"Missing expected (?:rejection|exception)(?: \([^)]*\))?: " + re.escape(assertion), first) is not None


def judge(name, phase, test, assertion, expected, code, output):
    raw, events = output
    if code != expected:
        raise AssertionError(f"X2_WITHDRAWAL_EXIT:{name}:{phase}:{code}")
    if not re.search(r"^# tests 1$", raw, re.M):
        raise AssertionError(f"X2_WITHDRAWAL_CENSUS:{name}:{phase}")
    if type(events) is not list:
        raise AssertionError(f"X2_WITHDRAWAL_EVENTS_REQUIRED:{name}:{phase}")
    selected = [row for row in events if row.get("name") == test]
    others = [row for row in events if row.get("name") != test]
    if (len(selected) != 1 or selected[0].get("nesting") != 0 or selected[0].get("skip") or selected[0].get("todo")
            or any(row.get("type") != "test:pass" or not row.get("skip") for row in others)):
        raise AssertionError(f"X2_WITHDRAWAL_SELECTION:{name}:{phase}")
    row = selected[0]
    if expected:
        error = row.get("error") or {}
        cause = error.get("cause") or {}
        if (row.get("type") != "test:fail" or error.get("code") != "ERR_TEST_FAILURE"
                or error.get("failureType") != "testCodeFailure"
                or cause.get("name") != "AssertionError" or cause.get("code") != "ERR_ASSERTION"
                or not own_assertion_message(cause.get("message"), assertion)):
            raise AssertionError(f"X2_WITHDRAWAL_WRONG_RED:{name}")
    elif (row.get("type") != "test:pass" or row.get("error") is not None
          or "# fail 0" not in raw or "# skipped 0" not in raw):
        raise AssertionError(f"X2_WITHDRAWAL_NOT_GREEN:{name}:{phase}")


def selftest(runner, source):
    """Every spoof must be refused as a wrong red; accepting one is a classifier defect."""
    receipts = []
    for marker, injected in SPOOFS:
        mutant = replace_once(source, UNPACK_ANCHOR, injected)
        _command, code, output = runner.run("selftest." + marker, SPOOF_TEST, mutant)
        if code != 1 or SPOOF_ASSERTION not in output[0] or "ERR_ASSERTION" not in output[0]:
            raise AssertionError("X2_WITHDRAWAL_SPOOF_PRECONDITION:" + marker)
        try:
            judge(marker, "withdrawn", SPOOF_TEST, SPOOF_ASSERTION, 1, code, output)
        except AssertionError as refused:
            receipts.append({"spoof": marker, "refused": str(refused)})
            continue
        raise AssertionError(marker + ": classifier accepted an unrelated failure as the named red")
    return receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--selftest", action="store_true", help="only run the classifier's negative self-tests")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    source = SOURCE.read_text(encoding="utf-8")
    inputs = [SOURCE, ROOT / TEST, ROOT / "tests/fixtures/project-save-history.json"]
    input_hashes = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs}
    cases = [
        ("remove-version-guard", "X2_FUTURE_ORIGINAL_WRITE_REFUSED", "X2_FUTURE_WRITE_REFUSED",
         replace_once(source, GUARD, "")),
        ("invoke-format-getter", "X2_FORMAT_ACCESSOR_NOT_INVOKED", "X2_FORMAT_ACCESSOR_NOT_INVOKED",
         replace_once(source, GUARD, '    if (Object.hasOwn(manifest, "format")) formatPolicy(manifest.format);\n')),
        ("delete-explicit-undefined", "X2_UNKNOWN_FORMAT_WRITE_REFUSED", "X2_EXPLICIT_UNDEFINED_FORMAT:INPUT_UNCHANGED",
         replace_once(source, '      formatPolicy(declaredFormat.value);',
                      '      if (declaredFormat.value === undefined) delete manifest.format;\n      formatPolicy(declaredFormat.value);')),
        ("rewrite-manifest-value", "X2_HISTORY_canvas-1_ENTRY_BYTES", "X2_ENTRY_BYTES:canvas-1:manifest.json",
         replace_once(source, 'const manifestBytes = new TextEncoder().encode(JSON.stringify(m));',
                      'const manifestBytes = new TextEncoder().encode(JSON.stringify({...m, name:m.name + " changed"}));')),
        ("upgrade-unknown-generator", "X2_UNKNOWN_GENERATOR_PRESERVED_READONLY", "X2_ENTRY_BYTES:unknown-generator:manifest.json",
         replace_once(source, 'const manifestBytes = new TextEncoder().encode(JSON.stringify(m));',
                      'const manifestBytes = new TextEncoder().encode(JSON.stringify(m, (key,value) => key === "version" && value === 999 ? 1 : value));')),
        ("drop-source-member", "X2_HISTORY_canvas-9_ENTRY_BYTES", "X2_ENTRY_SET:canvas-9",
         replace_once(source, 'zip.zip(entries, { level: 0 },',
                      'zip.zip(Object.fromEntries(Object.entries(entries).filter(([name]) => !name.startsWith("sources/"))), { level: 0 },')),
    ]
    results = []
    with tempfile.TemporaryDirectory(prefix="x2-withdrawal-") as temporary:
        runner = Runner(Path(temporary), args.out)
        spoofs = selftest(runner, source)
        (args.out / "selftest.json").write_text(json.dumps(spoofs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("X2_WITHDRAWAL_SELFTEST: " + str(len(spoofs)) + " spoofs refused", flush=True)
        if args.selftest:
            cases = []
        for name, test, assertion, mutant in cases:
            exits = []
            for phase, text, expected in [("before", source, 0), ("withdrawn", mutant, 1), ("restored", source, 0)]:
                command, code, output = runner.run(name + "." + phase, test, text)
                judge(name, phase, test, assertion, expected, code, output)
                exits.append(code)
                results.append({"name": name, "phase": phase, "command": shlex.join(command),
                                "exit": code, "test": test, "requiredAssertion": assertion})
            print(name + ": " + "/".join(map(str, exits)), flush=True)
    if SOURCE.read_text(encoding="utf-8") != source:
        raise AssertionError("X2_SOURCE_CHANGED_DURING_WITHDRAWALS")
    if input_hashes != {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs}:
        raise AssertionError("X2_INPUT_CHANGED_DURING_WITHDRAWALS")
    if args.selftest:
        return
    (args.out / "results.json").write_text(json.dumps({"acceptance": False, "inputSha256": input_hashes, "executions": results}, indent=2) + "\n", encoding="utf-8")
    print("X2_NAMED_WITHDRAWALS: 6 verified; product source unchanged", flush=True)


if __name__ == "__main__":
    main()
