"""R05 S1 CLI contract with fresh native bridge/model receipts.

The baseline capability probe uses the existing product reader when the new CLI
is absent. Its failure is an assertion about the missing advertised capability,
not a missing-module exception. Successful facts below come only from C replies.
"""
from __future__ import annotations

from copy import deepcopy
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "geometry-web"))
CLI = ROOT / "geometry-app" / "cutting-plan2-cli.js"


def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def record_hash(record):
    # Fixture values are integers and plain strings; this matches JSON.stringify.
    return hashlib.sha256(encoded(record).encode()).hexdigest()


def tuple_of(member):
    return [member["kind"], member.get("recordId"), "timber", member["timber"]["id"],
            "placement", member["placement"]["id"]]


class R05NativeCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="r05-native-")
        cls.out = Path(os.environ.get("R05_NATIVE_OUT", cls.temp.name))
        cls.out.mkdir(parents=True, exist_ok=True)
        cls.counter = 0
        cls.native = None
        if not CLI.is_file():
            return
        from tests import binaries, _bridge
        import space_modeling
        bridge = _bridge.find_bridge()
        base = Path(os.environ.get("GEOMETRY_MODEL_BASE", str(binaries.BY_NAME["model-base"].path)))
        info = binaries.inspect_one(binaries.BY_NAME["model-base"], path=base)
        if info.state != "fresh":
            raise AssertionError("R05_NATIVE_MODEL_RECEIPT_REQUIRED: " + info.state)
        cls.bridge, cls.base = str(bridge), str(base)
        cls.native = _bridge.BridgeSession(bridge, cwd=cls.out)
        cls.native_log = (cls.out / "fixture-native.jsonl").open("w", encoding="utf-8")
        cls.call("reset")
        cls.call("identity-epoch " + secrets.token_hex(16))
        for text in ["boundary 1 outline 0,0 4000,0 4000,3000 0,3000 kind room_plan",
                     "placement 0 on boundary 1 origin 0 0 2500 u +x v +y",
                     "timber 0 27 33 role boundary", "place 0 on 0 at-face e0 +u +n",
                     "timber 4 27 33 role boundary", "place 4 on 0 at-face e2 +u +n",
                     "identity-ledger activate"]:
            cls.line(text)
        cls.scene = cls.call("dump")["text"]
        cls.deidentified = cls.call("dump-deidentified")["text"]
        cls.graph = cls.call("source-inspect")
        cls.references = cls.call("references")
        cls.nodes = {node["key"]: node for node in cls.graph["nodes"]}
        data = {"mode": "plan", "base_scene": cls.deidentified, "placement_id": 0,
                "settings": {"bottom": 0, "height": 3000, "edges": [0, 1, 2, 3],
                             "floor": "boundary", "ceiling": "boundary", "holes": "none", "wall_thickness": None},
                "obstacles": [], "timbers": [{"kind": "timber", "id": 0}, {"kind": "timber", "id": 4}]}
        result = space_modeling.preview(data, base_executable=cls.base)
        roots = []
        for kind, identifier in [("placement", 0), ("boundary", 1), ("timber", 0), ("timber", 4)]:
            node = cls.nodes[f"{kind}:{identifier}"]
            roots.append({"role": kind, "kind": kind, "id": identifier, "incarnation": node["incarnation"],
                          "definitionPin": node["definitionFingerprint"]})
        cls.record = {"id": "native-model", "name": "原生模型", "created_at": "2026-12-08T00:00:00Z",
                      "source": {"kind": "scene", "placement_id": 0, "boundary_id": 1,
                                 "scene_hash": result["source_sha256"]},
                      "input": data, "result": result,
                      "sourceIdentity": {"schema": "model-source-identity/1", "roots": roots}}
        cls.settings = {"kerf": 3, "allowance": 0, "minRemnant": 100,
                        "stockTypes": [{"key": 1, "name": "原料", "section": [27, 33], "material": None,
                                        "length": 4500, "endTrim": 0}],
                        "remnants": [], "nextStockKey": 2, "nextRemnantKey": 1}

    @classmethod
    def tearDownClass(cls):
        if cls.native is not None:
            cls.native.stop()
            cls.native_log.close()
        cls.temp.cleanup()

    @classmethod
    def call(cls, command):
        result = cls.native.command(command)
        cls.native_log.write(encoded({"command": command, "result": result}) + "\n")
        cls.native_log.flush()
        if result.get("ok") is not True and not result.get("preview", {}).get("valid"):
            raise AssertionError((command, result))
        return result

    @classmethod
    def line(cls, text):
        result = cls.call("line " + text)
        if result.get("preview", {}).get("valid"):
            cls.call("line confirm " + str(result["preview"]["token"]))

    def require_cli(self):
        self.assertTrue(CLI.is_file(), "R05_NATIVE_CLI_REQUIRED: first-slice native command is unavailable")

    def member(self, identifier, kind="live"):
        t, p = self.nodes[f"timber:{identifier}"], self.nodes["placement:0"]
        member = {"kind": kind, "projectScope": "r05-native", "scenario": "main",
                  "timber": {"kind": "timber", "id": identifier, "mark": t["incarnation"]},
                  "placement": {"kind": "placement", "id": 0, "mark": p["incarnation"]},
                  "definitionPin": {"timber": t["definitionFingerprint"], "placement": p["definitionFingerprint"]},
                  "effectivePin": {"timber": t["valueFingerprint"], "placement": p["valueFingerprint"]}}
        if kind == "model":
            member.update(recordId=self.record["id"], recordSha256=record_hash(self.record))
        return member

    def request(self, groups):
        items = [{"itemKey": n, "members": deepcopy(members), "representative": tuple_of(members[0])}
                 for n, members in enumerate(groups, 1)]
        return {"schema": "cutting-plan2-request/1", "scene": self.scene, "models": [deepcopy(self.record)],
                "owner": {"id": "r05-native", "scenario": "main", "revision": 0}, "settings": deepcopy(self.settings),
                "takeoff": {"schema": "timber-takeoff-sets/1", "projectScope": "r05-native", "scenario": "main",
                            "nextItemKey": len(items) + 1, "items": items, "excluded": []}}

    def run_cli(self, action, request, *, output=None, project=None):
        self.require_cli()
        type(self).counter += 1
        source = self.out / f"request-{self.counter}.json"
        raw = (encoded(request) + "\n").encode()
        source.write_bytes(raw)
        args = ["node", str(CLI), action, "--input", str(source), "--bridge", self.bridge, "--base", self.base]
        if output is not None:
            args += ["--output", str(output)]
        if project is not None:
            args += ["--project", str(project)]
        result = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=120)
        (self.out / f"cli-{self.counter}.stdout").write_bytes(result.stdout)
        (self.out / f"cli-{self.counter}.stderr").write_bytes(result.stderr)
        self.assertEqual(source.read_bytes(), raw, "R05_CLI_READONLY_INPUT")
        return result

    def inspect(self, request):
        result = self.run_cli("inspect", request)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return json.loads(result.stdout)

    def changed_scene(self, *commands):
        path = self.out / "restore.scene"
        path.write_text(self.scene, encoding="utf-8")
        self.call("loadfile " + str(path))
        self.call("identity-epoch " + secrets.token_hex(16))
        for command in commands:
            self.line(command)
        return self.call("dump")["text"]

    def test_000_product_advertises_explicit_takeoff_and_both_plan_versions(self):
        if CLI.is_file():
            result = subprocess.run(["node", str(CLI), "capabilities"], cwd=ROOT, capture_output=True, text=True, timeout=30)
        else:
            # Probe the existing real reader, so the red is semantic and named.
            result = subprocess.run(["node", "-e", "console.log(JSON.stringify({capabilities:require('./geometry-web/project-store.js').readerCapabilities([])}))"],
                                    cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        capabilities = json.loads(result.stdout)["capabilities"]
        self.assertIn("cutting-plan/2", capabilities, "R05_NATIVE_CAPABILITY_CUTTING_PLAN2")
        self.assertIn("cutting-plan/1", capabilities)
        self.assertIn("timber-takeoff-sets/1", capabilities)

    def test_same_dimensions_do_not_merge_and_explicit_aliases_count_once(self):
        self.require_cli()
        request = self.request([[self.member(0), self.member(0, "model")], [self.member(4)]])
        read = self.inspect(request)
        self.assertEqual((read["status"], read["itemCount"]), ("COMPLETE", 2), read["diagnostics"])
        self.assertEqual([row["L"] for row in read["items"]], [4000, 4000])
        self.assertEqual([len(row["aliases"]) for row in read["items"]], [2, 1])
        self.assertEqual(read["accounting"]["physicalItemLengthMm"], 8000)
        result = self.run_cli("solve", request)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        plan = json.loads(result.stdout)
        self.assertEqual((plan["schema"], plan["status"]), ("cutting-plan/2", "COMPLETE"))
        pieces = [piece for group in plan["groups"] for stock in group["stocks"] for piece in stock["pieces"]]
        self.assertEqual(sorted(piece["itemKey"] for piece in pieces), [1, 2])
        self.assertTrue(all("timberId" not in piece for piece in pieces))

    def test_duplicate_source_across_keys_requires_review_without_partial_plan(self):
        self.require_cli()
        request = self.request([[self.member(0)], [self.member(0, "model")], [self.member(4)]])
        read = self.inspect(request)
        self.assertEqual((read["status"], read["items"], read["itemCount"]), ("INCOMPLETE", [], None))
        self.assertIn("DUPLICATE_SOURCE_NEEDS_REVIEW", [entry["code"] for entry in read["diagnostics"]])
        target = self.out / "refused.csv"
        result = self.run_cli("csv", request, output=target)
        self.assertNotEqual(result.returncode, 0, "R05_CSV_REQUIRES_COMPLETE")
        self.assertFalse(target.exists(), "R05_CSV_REFUSAL_WRITES_NO_FILE")
        self.assertEqual(result.stdout, b"", "R05_CSV_REFUSAL_WRITES_NO_PARTIAL_STDOUT")

    def test_identity_is_reported_per_root_before_geometry_lookup(self):
        self.require_cli()
        cases = [("unknown", self.deidentified),
                 ("absent", self.changed_scene("delete timber 0")),
                 ("replaced", self.changed_scene("delete timber 0", "timber 0 27 33 role boundary", "place 0 on 0 at-face e0 +u +n"))]
        for status, scene in cases:
            with self.subTest(status=status):
                request = self.request([[self.member(0)], [self.member(4)]])
                request["scene"] = scene
                read = self.inspect(request)
                self.assertEqual((read["status"], read["items"], read["itemCount"]), ("INCOMPLETE", [], None))
                diagnoses = [row for row in read["diagnostics"] if row["code"] == "TAKEOFF_SOURCE_NOT_CONTINUOUS"]
                self.assertTrue(diagnoses, read["diagnostics"])
                roots = [root for row in diagnoses for root in row["detail"]["roots"]]
                self.assertTrue(any(root["kind"] == "timber" and root["id"] == 0 and root["status"] == status for root in roots), roots)
                self.assertTrue(any(root["kind"] == "placement" and root["id"] == 0 for root in roots), roots)

    def test_changed_native_content_invalidates_the_whole_collection(self):
        self.require_cli()
        request = self.request([[self.member(0), self.member(0, "model")], [self.member(4)]])
        request["scene"] = self.changed_scene("timber 0 30 33 role boundary")
        read = self.inspect(request)
        self.assertEqual((read["status"], read["items"]), ("INCOMPLETE", []))
        self.assertTrue({"TAKEOFF_DECLARATION_PIN_CHANGED", "TAKEOFF_SOURCE_CONTENT_CHANGED"} &
                        {row["code"] for row in read["diagnostics"]}, read["diagnostics"])

    def test_complete_model_replay_rejects_forgery_even_with_a_new_record_hash(self):
        self.require_cli()
        request = self.request([[self.member(0, "model")]])
        request["models"][0]["result"]["summary"]["timber_count"] += 1
        request["takeoff"]["items"][0]["members"][0]["recordSha256"] = record_hash(request["models"][0])
        read = self.inspect(request)
        self.assertNotEqual(read["status"], "COMPLETE")
        self.assertEqual(read["items"], [])
        self.assertIsNone(read["itemCount"])

    def test_cli_does_not_auto_create_collection_from_legacy_scopes(self):
        self.require_cli()
        request = self.request([])
        request.pop("takeoff")
        request["scopes"] = [{"surface": 0, "ids": [0, 4]}]
        result = self.run_cli("solve", request)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        refs = self.out / "legacy-references.json"
        refs.write_text(encoded(self.references), encoding="utf-8")
        source = self.out / "legacy-request.json"
        source.write_text(encoded(request), encoding="utf-8")
        code = "const fs=require('node:fs'),P=require('./geometry-web/cutting-plan.js');const r=JSON.parse(fs.readFileSync(process.argv[1])),q=JSON.parse(fs.readFileSync(process.argv[2]));P.evaluate(r,q.settings,{world:{kind:'live'},scopes:q.scopes}).then(p=>process.stdout.write(JSON.stringify(p)+'\\n'));"
        previous = subprocess.run(["node", "-e", code, str(refs), str(source)], cwd=ROOT, capture_output=True, timeout=30)
        self.assertEqual(previous.returncode, 0, previous.stderr.decode())
        self.assertEqual(result.stdout, previous.stdout, "R05_LEGACY_RESULT_BYTE_IDENTICAL")

    def test_native_actor_rejects_mutation_commands(self):
        self.require_cli()
        actor = ROOT / "geometry-app" / "takeoff_native.py"
        self.assertTrue(actor.is_file(), "R05_NATIVE_READONLY_ACTOR_REQUIRED")
        requests = [{"id": 1, "op": "open", "scene": self.scene},
                    {"id": 2, "op": "line", "line": "delete timber 0"},
                    {"id": 3, "op": "source"}, {"id": 4, "op": "close"}]
        result = subprocess.run([sys.executable, "-B", str(actor), "--bridge", self.bridge, "--base", self.base],
                                input="".join(encoded(row) + "\n" for row in requests), capture_output=True, text=True, cwd=ROOT, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        replies = {row["id"]: row for row in map(json.loads, result.stdout.splitlines())}
        self.assertFalse(replies[2]["ok"], "R05_NATIVE_ACTOR_NO_EDIT_OPERATION")
        self.assertTrue(replies[3]["ok"], replies[3])
        node = next(row for row in replies[3]["result"]["nodes"] if row["key"] == "timber:0")
        self.assertEqual(node["incarnation"], self.nodes["timber:0"]["incarnation"])

    def test_old_project_opens_without_promotion_and_requires_explicit_scopes(self):
        self.require_cli()
        source = self.out / "archive-source.json"
        source.write_text(encoded({"scene": self.scene, "model": self.record}), encoding="utf-8")
        archive = self.out / "legacy.gcanvas"
        code = "const fs=require('node:fs'),P=require('./geometry-web/project-store.js'),z=require('./geometry-web/vendor/fflate/umd/index.js');const q=JSON.parse(fs.readFileSync(process.argv[1]));P.pack(q.scene,{projectId:'r05-native',name:'舊檔',sources:[],faces:[],models:[q.model]},new Map(),z).then(b=>fs.writeFileSync(process.argv[2],b));"
        packed = subprocess.run(["node", "-e", code, str(source), str(archive)], cwd=ROOT, capture_output=True, timeout=30)
        self.assertEqual(packed.returncode, 0, packed.stderr.decode())
        saved = archive.read_bytes()
        request = {"schema": "cutting-plan2-request/1", "owner": {"id": "r05-native", "scenario": "main", "revision": 0},
                   "settings": self.settings, "scopes": [{"surface": 0, "ids": [0, 4]}]}
        result = self.run_cli("solve", request, project=archive)
        direct = {**request, "scene": self.scene, "models": [self.record]}
        previous = self.run_cli("solve", direct)
        self.assertEqual((result.returncode, previous.returncode), (0, 0), result.stderr.decode())
        self.assertEqual(result.stdout, previous.stdout, "R05_OLD_ARCHIVE_LEGACY_BYTES")
        self.assertEqual(archive.read_bytes(), saved, "R05_OPEN_DOES_NOT_UPGRADE_ARCHIVE")
        request.pop("scopes")
        refused = self.run_cli("solve", request, project=archive)
        self.assertNotEqual(refused.returncode, 0, "R05_OLD_ARCHIVE_NEEDS_EXPLICIT_SCOPE")
        self.assertEqual(refused.stdout, b"")
        self.assertEqual(archive.read_bytes(), saved)

    def test_complete_csv_preserves_one_item_and_both_native_aliases(self):
        self.require_cli()
        request = self.request([[self.member(0), self.member(0, "model")]])
        target = self.out / "complete.csv"
        result = self.run_cli("csv", request, output=target)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertEqual(result.stdout, b"", "R05_CSV_FILE_MODE_HAS_NO_PARTIAL_STDOUT")
        raw = target.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), "R05_CSV_UTF8_BOM")
        self.assertTrue(raw.endswith(b"\r\n"), "R05_CSV_TRAILING_CRLF")
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), "R05_CSV_ONLY_CRLF")
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
        header, body = rows[0], rows[1:]
        self.assertTrue(body)
        self.assertTrue(all(len(row) == len(header) for row in body), "R05_CSV_EVERY_ROW_MATCHES_HEADER")
        records = [dict(zip(header, row)) for row in body]
        pieces = [row for row in records if row["row_kind"] == "piece"]
        self.assertEqual(len(pieces), 1, "R05_CSV_ALIASES_NEVER_DUPLICATE_DEMAND")
        piece = pieces[0]
        self.assertEqual((piece["schema"], piece["units"], piece["itemKey"]), ("cutting-plan/2", "mm", "1"))
        self.assertEqual((piece["surface_id"], piece["finished_length_mm"], piece["section_mm"]), ("0", "4000", "27x33"))
        self.assertEqual(json.loads(piece["representative"]), request["takeoff"]["items"][0]["representative"])
        aliases = json.loads(piece["aliases"])
        self.assertEqual(len(aliases), 2)
        declared = request["takeoff"]["items"][0]["members"]
        self.assertEqual([{key: value for key, value in alias.items() if key != "sourceFingerprint"} for alias in aliases], declared)
        self.assertTrue(all(len(alias["sourceFingerprint"]) == 64 for alias in aliases))
        self.assertEqual(aliases[0]["sourceFingerprint"], self.graph["sourceFingerprint"])
        self.assertEqual(list(self.out.glob(".complete.csv.*.tmp")), [], "R05_CSV_ONE_ATOMIC_OUTPUT")

    def test_old_model_identity_without_optional_definition_pins_still_proves_marks(self):
        self.require_cli()
        request = self.request([[self.member(0, "model")]])
        record = request["models"][0]
        for root in record["sourceIdentity"]["roots"]:
            root.pop("definitionPin")
        request["takeoff"]["items"][0]["members"][0]["recordSha256"] = record_hash(record)
        before = encoded(request)
        read = self.inspect(request)
        self.assertEqual((read["status"], read["itemCount"]), ("COMPLETE", 1),
                         "R05_OLD_K3_OPTIONAL_CONTENT_PIN: " + encoded(read["diagnostics"]))
        self.assertEqual(read["items"][0]["L"], 4000)
        self.assertEqual(encoded(request), before, "R05_OLD_MODEL_NO_SOURCE_IDENTITY_REWRITE")
        self.assertEqual([root["incarnation"] for root in record["sourceIdentity"]["roots"]],
                         [root["incarnation"] for root in self.record["sourceIdentity"]["roots"]])
        self.assertTrue(all("definitionPin" not in root for root in record["sourceIdentity"]["roots"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
