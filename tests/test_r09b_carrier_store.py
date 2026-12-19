"""H6/S2: persistent carrier records, never host confirmation authority.

T-only invokes the real D2 native producer and fails at the named saved-record
assertion. Missing imports, skipped native fixtures and timeouts are not reds.
"""
from copy import deepcopy
import hashlib
import importlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for directory in (ROOT, ROOT / "geometry-core", ROOT / "geometry-web"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

from modeling import ModelError, canonical_bytes
from tests import test_r09b_model_carrier_edit as d2_fixture
from tests.test_r09b_model_carrier_edit import PROJECT, OLD_USES, raw_record
import model_carrier_edit as d2
import scenario_verify

SCHEMA = "geometry-saved-space-model/1"
CAPS = ["model-carrier-edit/1", "source-reassociation/1"]


def engine():
    return importlib.import_module("model_carrier_store") if importlib.util.find_spec("model_carrier_store") else None


def selection(uses=OLD_USES, labels=None):
    return [{"carrierId": label, **deepcopy(use)} for label, use in zip(
        labels if labels is not None else ["legacy:" + str(i) for i in range(len(uses))], uses)]


def allocation_oracle(current, chosen, high, *, legacy=False):
    """Independent relation: retained keys agree; only births consume sequence."""
    if (type(high) is not int or not 0 <= high <= 9007199254740991 or
            not 1 <= len(current) <= 16 or not 1 <= len(chosen) <= 16 or
            len(set(current)) != len(current) or len(set(chosen)) != len(chosen)):
        raise ValueError("shape")
    expected_current = ["legacy:" + str(i) for i in range(len(current))]
    if legacy:
        if high != 0 or current != expected_current:
            raise ValueError("legacy")
    else:
        for label in current:
            if not label.startswith("c:") or not label[2:].isdigit() or str(int(label[2:])) != label[2:] or not 1 <= int(label[2:]) <= high:
                raise ValueError("key")
    output = []
    for label in chosen:
        if label not in current and not (label.startswith("new:") and len(label) > 4 and len(label.encode()) <= 128):
            raise ValueError("birth")
        if label in current and not legacy:
            output.append(label)
        else:
            high += 1
            if high > 9007199254740991:
                raise ValueError("capacity")
            output.append("c:" + str(high))
    return {"carrierIds": output, "carrierIdHighWater": high}


class CarrierAllocator(unittest.TestCase):
    def test_01_finite_allocator_relation_and_input_immutability(self):
        product = engine()
        self.assertTrue(product and callable(getattr(product, "allocate_carriers", None)), "H6_S2_ALLOCATOR_REQUIRED")
        count = 0
        for current, high, legacy in ((["legacy:0", "legacy:1"], 0, True), (["c:1", "c:3"], 3, False)):
            alphabet = [*current, "new:a", "new:b", "c:2", "legacy:7"]
            for length in range(4):
                for chosen in itertools.product(alphabet, repeat=length):
                    chosen = list(chosen)
                    before = deepcopy((current, chosen))
                    try:
                        expected = allocation_oracle(current, chosen, high, legacy=legacy)
                    except ValueError:
                        with self.assertRaises(ModelError, msg="H6_S2_ALLOCATOR_INVALID_RELATION"):
                            product.allocate_carriers(current, chosen, high, legacy=legacy)
                    else:
                        self.assertEqual(product.allocate_carriers(current, chosen, high, legacy=legacy), expected,
                                         "H6_S2_ALLOCATOR_RELATION")
                    self.assertEqual((current, chosen), before, "H6_S2_ALLOCATOR_INPUT_UNCHANGED")
                    count += 1
        print("H6_S2_ALLOCATOR_CASES", count)

    def test_02_capacity_deleted_key_and_no_consumption(self):
        product = engine()
        self.assertTrue(product and callable(getattr(product, "allocate_carriers", None)), "H6_S2_ALLOCATOR_REQUIRED")
        for chosen, high in ((["c:2"], 3), (["c:1", "new:x"], 9007199254740991), (["new:" + str(i) for i in range(17)], 3)):
            with self.assertRaises(ModelError, msg="H6_S2_ALLOCATOR_CAPACITY_AND_TOMBSTONE"):
                product.allocate_carriers(["c:1", "c:3"], chosen, high)
        self.assertEqual(product.allocate_carriers(["c:1", "c:3"], ["new:x"], 3),
                         {"carrierIds": ["c:4"], "carrierIdHighWater": 4}, "H6_S2_DELETED_KEY_NEVER_REUSED")


class CarrierStoreNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d2_fixture.NativeCarrierEdit.setUpClass()
        cls.fixture = d2_fixture.NativeCarrierEdit
        cls.native = cls.fixture.native
        cls.cache = {}

    def make(self, record=None, selected=None, scene=None, record_project=None):
        record = self.fixture.legacy if record is None else record
        selected = selection() if selected is None else selected
        scene = self.fixture.active if scene is None else scene
        key = (canonical_bytes(record), canonical_bytes(selected), scene, record_project)
        if key not in self.cache:
            product = engine()
            if product:
                value = product.materialize(raw_record(record), scene, selected, project_id=PROJECT,
                    record_project_id=record_project, **self.native)
            else:
                value = d2.prepare_candidate(raw_record(record), scene, selected, project_id=PROJECT,
                    record_project_id=record_project, carrier_ids=["legacy:" + str(i) for i in range(len(record["input"]["uses"]))], **self.native)
            self.cache[key] = value
        return deepcopy(self.cache[key])

    def formal(self):
        value = self.make()
        self.assertEqual(value.get("schema"), SCHEMA, "H6_S2_FORMAL_RECORD_REQUIRED")
        return value

    def verify(self, record):
        return engine().verify_record(record, project_id=PROJECT, **self.native)

    def test_00_real_native_d2_baseline_is_valid(self):
        value = d2.prepare_candidate(raw_record(self.fixture.legacy), self.fixture.active, selection(),
            project_id=PROJECT, carrier_ids=["legacy:0", "legacy:1"], **self.native)
        self.assertEqual(value["schema"], "geometry-model-carrier-draft/1", "H6_S2_NATIVE_BASELINE")

    def test_01_first_migration_preserves_unknown_and_entire_geometry(self):
        before = deepcopy(self.fixture.legacy)
        value = self.formal()
        self.assertEqual([u["carrierId"] for u in value["input"]["uses"]], ["c:1", "c:2"], "H6_S2_FIRST_KEYS")
        self.assertEqual(value["carrierIdHighWater"], 2, "H6_S2_FIRST_HIGHWATER")
        self.assertEqual([r["status"] for r in value["carrierHistory"][0]["comparison"]], ["unknown", "unknown"], "H6_S2_OLD_UNKNOWN_NOT_REWRITTEN")
        self.assertEqual(value["carrierHistory"][0]["before"], before, "H6_S2_COMPLETE_BEFORE")
        self.assertEqual(self.fixture.legacy, before, "H6_S2_INPUT_UNCHANGED")
        self.assertTrue(self.verify(value), "H6_S2_NATIVE_REPLAY")
        projected = engine().geometry_record(value)
        self.assertNotIn("carrierId", json.dumps(projected["input"]), "H6_S2_IDENTITY_FREE_GEOMETRY")
        self.assertNotIn("identity-ledger", projected["input"]["base_scene"], "H6_S2_IDENTITY_FREE_SOURCE")

    def test_02_true_noop_keeps_complete_legacy_and_formal_records(self):
        value = self.formal()
        self.assertEqual(self.make(self.fixture.identified, selection(), record_project=PROJECT), self.fixture.identified,
                         "H6_S2_LEGACY_NOOP_NO_MIGRATION")
        self.assertEqual(self.make(value, deepcopy(value["input"]["uses"]), record_project=PROJECT), value,
                         "H6_S2_FORMAL_NOOP_NO_HISTORY")

    def test_03_remove_add_reorder_retarget_keep_permanent_keys(self):
        first = self.formal()
        chosen = [{"carrierId": "c:1", "placement_id": 1, "orientation": 1, "purpose": "boundary"},
                  {"carrierId": "new:wall", "placement_id": 3, "orientation": 1, "purpose": "calculation-cap"}]
        invalid = deepcopy(chosen)
        invalid[1]["orientation"] = -1
        with self.assertRaises(ModelError, msg="H6_S2_ORIENTATION_RECHECK"):
            self.make(first, invalid, record_project=PROJECT)
        second = self.make(first, chosen, record_project=PROJECT)
        self.assertEqual([u["carrierId"] for u in second["input"]["uses"]], ["c:1", "c:3"], "H6_S2_RETAIN_AND_BIRTH")
        self.assertEqual(second["carrierIdHighWater"], 3, "H6_S2_MONOTONIC_HIGHWATER")
        self.assertEqual([r["carrierId"] for r in second["carrierHistory"][-1]["comparison"]], ["c:1", "c:2"], "H6_S2_REMOVED_COMPARISON_RETAINED")
        self.assertTrue(self.verify(second), "H6_S2_CHAIN_REPLAY")
        self.assertEqual(engine().allocate_carriers(["c:1", "c:3"], ["c:3", "c:1"], 3)["carrierIds"], ["c:3", "c:1"], "H6_S2_REORDER_FOLLOWS_KEY")

    def test_04_complete_before_hash_includes_history_and_name(self):
        value = self.formal()
        entry = value["carrierHistory"][0]
        self.assertEqual(entry["beforeSha256"], hashlib.sha256(canonical_bytes(entry["before"])).hexdigest(), "H6_S2_COMPLETE_BEFORE_HASH")
        changed = deepcopy(value)
        changed["carrierHistory"][0]["before"]["name"] += " changed"
        with self.assertRaises(ModelError, msg="H6_S2_BEFORE_HASH_REFUSED"):
            self.verify(changed)

    def test_05_forged_old_comparison_requires_native_replay(self):
        value = self.formal()
        value["carrierHistory"][0]["comparison"][0]["status"] = "continuous"
        with self.assertRaises(ModelError, msg="H6_S2_NATIVE_COMPARISON_REFUSED"):
            self.verify(value)

    def test_06_bad_complete_i70_witness_is_not_absent(self):
        value = self.formal()
        entry = value["carrierHistory"][0]
        entry["sourceScene"] = "\n".join(line for line in entry["sourceScene"].split("\n") if not line.startswith("identity placement 0 "))
        with self.assertRaises(ModelError, msg="H6_S2_BAD_WITNESS_REFUSED"):
            self.verify(value)

    def test_07_only_display_name_may_differ_from_last_after(self):
        value = self.formal()
        value["name"] = "已改名"
        self.assertTrue(self.verify(value), "H6_S2_DISPLAY_RENAME_ALLOWED")
        value["id"] = "other-model"
        with self.assertRaises(ModelError, msg="H6_S2_CURRENT_ID_REFUSED"):
            self.verify(value)

    def test_08_capacity_refused_before_native_replay(self):
        value = self.formal()
        value["carrierHistory"] *= 65
        with patch.object(d2, "prepare_candidate", side_effect=AssertionError("native must not run")) as probe:
            with self.assertRaises(ModelError, msg="H6_S2_HISTORY_CAPACITY_REFUSED") as caught:
                self.verify(value)
        self.assertEqual(caught.exception.status, "UNSUPPORTED", "H6_S2_HISTORY_CAPACITY_STATUS")
        self.assertEqual(probe.call_count, 0, "H6_S2_CAPACITY_PRECEDES_REPLAY")

    def test_09_foreign_project_and_unknown_record_schema_refused(self):
        value = self.formal()
        with self.assertRaises(ModelError, msg="H6_S2_FOREIGN_PROJECT_REFUSED"):
            engine().verify_record(value, project_id="foreign", **self.native)
        value["schema"] = "geometry-saved-space-model/999"
        with self.assertRaises(ModelError, msg="H6_S2_UNKNOWN_SCHEMA_REFUSED"):
            self.verify(value)

    def test_10_formal_reader_routes_project_caps_without_native_advertisement(self):
        value = self.formal()
        data = {"scene": self.fixture.bare, "manifest": {"projectId": PROJECT, "models": [value], "requiredCapabilities": CAPS}}
        result = scenario_verify.verify_project(data, **self.native)
        self.assertTrue(result["ok"], "H6_S2_FORMAL_READER_REPLAY")
        self.assertFalse(set(CAPS) & set(result["capabilities"]), "H6_S2_PROJECT_CAPS_NOT_NATIVE")
        data["manifest"]["requiredCapabilities"] = []
        with self.assertRaises(ModelError, msg="H6_S2_MISSING_CAPABILITY_REFUSED"):
            scenario_verify.verify_project(data, **self.native)

    def test_11_inactive_source_new_geometry_stores_unknown_without_activation(self):
        self.formal()
        chosen = [*selection(), {"carrierId": "new:third", "placement_id": 3, "orientation": 1, "purpose": "calculation-cap"}]
        value = self.make(selected=chosen, scene=self.fixture.bare)
        self.assertEqual([r["unknownReason"] for r in value["sourceIdentity"]["roots"]], ["ledger-inactive"] * 3, "H6_S2_UNKNOWN_REASON_PERSISTED")
        self.assertTrue(all(r["pin"]["incarnation"] is None for r in value["sourceIdentity"]["roots"]), "H6_S2_NO_MARK_BACKFILL")
        self.assertNotIn("identity-ledger activate", value["carrierHistory"][0]["sourceScene"], "H6_S2_NO_SILENT_ACTIVATION")
        self.assertTrue(self.verify(value), "H6_S2_UNKNOWN_REOPEN_REPLAY")

    def test_12_cold_cli_replays_witness_and_rejects_forgery(self):
        value = self.formal()
        data = {"scene": self.fixture.bare, "manifest": {"projectId": PROJECT, "models": [value], "requiredCapabilities": CAPS}}
        command = [sys.executable, "-B", str(ROOT / "geometry-web/scenario_verify.py"), "--bridge", self.native["bridge_executable"], "--base", self.native["base_executable"]]
        child = subprocess.run(command, input=canonical_bytes(data), capture_output=True, timeout=90)
        self.assertEqual(child.returncode, 0, "H6_S2_COLD_CLI_ACCEPTS " + child.stdout.decode() + child.stderr.decode())
        data["manifest"]["models"][0]["carrierHistory"][0]["comparison"][0]["status"] = "continuous"
        child = subprocess.run(command, input=canonical_bytes(data), capture_output=True, timeout=90)
        self.assertEqual(child.returncode, 2, "H6_S2_COLD_CLI_REFUSES")
        self.assertFalse(json.loads(child.stdout)["ok"], "H6_S2_COLD_CLI_NO_FALSE_ACCEPT")

    def test_13_failure_does_not_change_record_or_allocator(self):
        value = self.formal()
        before = canonical_bytes(value)
        with self.assertRaises(ModelError, msg="H6_S2_FAILED_CHANGE_REFUSED"):
            self.make(value, [{"carrierId": "c:99", "placement_id": 3, "orientation": 1, "purpose": "boundary"}], record_project=PROJECT)
        self.assertEqual(canonical_bytes(value), before, "H6_S2_FAILURE_ZERO_MUTATION")


def generate_fixture():
    """Export only actual native-produced data; no receipt or pin is authored."""
    CarrierStoreNative.setUpClass()
    test = CarrierStoreNative("test_01_first_migration_preserves_unknown_and_entire_geometry")
    record = test.make()
    inactive = test.make(selected=[*selection(), {"carrierId": "new:third", "placement_id": 3,
        "orientation": 1, "purpose": "calculation-cap"}], scene=test.fixture.bare)
    return {"projectId": PROJECT, "sourceScene": test.fixture.active, "scene": test.fixture.bare,
            "legacy": deepcopy(test.fixture.legacy), "identified": deepcopy(test.fixture.identified),
            "record": record, "inactiveRecord": inactive}


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--fixture-output":
        Path(sys.argv[2]).write_bytes(canonical_bytes(generate_fixture()) + b"\n")
    else:
        unittest.main(verbosity=2)
