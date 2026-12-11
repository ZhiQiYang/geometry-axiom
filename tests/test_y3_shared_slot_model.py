"""Y3 model calibrations; none of these are native or browser replay evidence."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

try:
    from . import z3_transaction_model as M
except ImportError:
    import z3_transaction_model as M


@dataclasses.dataclass(frozen=True)
class Node:
    name: str = "root"


class AllShortestCalibrations(unittest.TestCase):
    def search(self, transitions, *, faults=None, depth=4, **bounds):
        events = tuple(dict.fromkeys(event for _, event in transitions))
        return M.bfs(Node(), events,
            lambda state, event: Node(transitions[state.name, event])
                if (state.name, event) in transitions else None,
            lambda before, event, after: (faults or {}).get((before.name, event), ()),
            depth=depth, state_limit=100, deadline=time.monotonic()+2, **bounds)

    def test_y3_all_shortest_diamond_prefixes_survive_state_merge(self):
        report = self.search({("root", "left"): "a", ("root", "right"): "b",
            ("a", "join"): "joined", ("b", "join"): "joined",
            ("joined", "fail"): "bad"}, faults={("joined", "fail"): ("TARGET",)})
        self.assertEqual([x["events"] for x in report["counterexamples"]],
            [["left", "join", "fail"], ["right", "join", "fail"]])
        self.assertEqual(report["counterexampleCounts"], {"TARGET": 2})
        self.assertEqual(report["shortestCounterexampleLengths"], {"TARGET": 3})
        self.assertTrue(report["searchSemantics"]["allShortestCounterexamplesComplete"])

    def test_y3_all_shortest_parallel_actions_and_terminal_edges(self):
        report = self.search({("root", "first"): "joined", ("root", "second"): "joined",
            ("joined", "fail_a"): "bad", ("joined", "fail_b"): "bad"},
            faults={("joined", "fail_a"): ("TARGET", "OTHER"),
                    ("joined", "fail_b"): ("TARGET",)}, depth=2)
        self.assertEqual([x["events"] for x in report["counterexamples"]
                          if x["assertion"] == "TARGET"],
            [["first", "fail_a"], ["first", "fail_b"],
             ["second", "fail_a"], ["second", "fail_b"]])
        self.assertEqual(report["counterexampleCounts"], {"OTHER": 2, "TARGET": 4})

    def test_y3_violating_endpoint_does_not_poison_later_safe_visit(self):
        report = self.search({("root", "bad_edge"): "same", ("root", "detour"): "detour",
            ("detour", "clean_edge"): "same", ("same", "later_fault"): "bad"},
            faults={("root", "bad_edge"): ("EARLY",),
                    ("same", "later_fault"): ("LATER",)})
        self.assertEqual([(x["assertion"], x["events"]) for x in report["counterexamples"]],
            [("EARLY", ["bad_edge"]), ("LATER", ["detour", "clean_edge", "later_fault"])])

    def test_y3_full_bound_is_explored_after_shortest_failure_is_known(self):
        report = self.search({("root", "direct"): "bad", ("root", "detour"): "a",
            ("a", "second"): "b", ("b", "third"): "c", ("c", "fourth"): "d"},
            faults={("root", "direct"): ("EARLY",)}, depth=3)
        self.assertEqual(report["eventCounts"]["third"], 1)
        self.assertEqual(report["eventCounts"]["fourth"], 0)
        self.assertEqual(report["counterexamples"][0]["events"], ["direct"])

    def test_y3_counterexample_enumeration_limit_fails_closed(self):
        with self.assertRaisesRegex(M.BoundExceeded, "counterexample limit"):
            self.search({("root", "first"): "bad", ("root", "second"): "bad"},
                faults={("root", "first"): ("TARGET",), ("root", "second"): ("TARGET",)},
                counterexample_limit=1)

    def test_y3_deadline_after_last_judge_fails_closed_without_sleep(self):
        clock = [0.0]
        def judge(*_):
            clock[0] = 101.0
            return ()
        with mock.patch.object(M.time, "monotonic", side_effect=lambda: clock[0]):
            with self.assertRaisesRegex(M.BoundExceeded, "time limit"):
                M.bfs(Node(), ("last",), lambda *_: Node("end"), judge,
                    depth=1, state_limit=10, deadline=100.0)

    def test_y3_deadline_during_witness_materialization_fails_closed(self):
        clock = [0.0]
        original = dataclasses.asdict
        def serialize(state):
            clock[0] = 101.0
            return original(state)
        with mock.patch.object(M.time, "monotonic", side_effect=lambda: clock[0]), \
             mock.patch.object(M.dataclasses, "asdict", side_effect=serialize):
            with self.assertRaisesRegex(M.BoundExceeded, "time limit"):
                M.bfs(Node(), ("fault",), lambda *_: Node("bad"), lambda *_: ("TARGET",),
                    depth=1, state_limit=10, deadline=100.0)

    def test_y3_event_alphabet_cannot_silently_duplicate_witnesses(self):
        with self.assertRaisesRegex(ValueError, "unique event"):
            M.bfs(Node(), ("same", "same"), lambda *_: None, lambda *_: (),
                depth=1, state_limit=10, deadline=time.monotonic()+2)

    def test_y3_cli_failure_replaces_prior_success_with_explicit_incomplete_result(self):
        with tempfile.TemporaryDirectory(prefix="y3-model-fail-closed-") as directory:
            output = Path(directory)/"result.json"
            output.write_text('{"completed":true}', encoding="utf-8")
            run = subprocess.run([sys.executable, "-B", str(Path(M.__file__)), "--shared-only",
                "--depth", "8", "--state-limit", "1", "--output", str(output)],
                capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 2)
            result = json.loads(output.read_text(encoding="utf-8"))
            self.assertFalse(result["completed"])
            self.assertEqual(result["profiles"], [])
            self.assertIn("state limit", result["error"])
            self.assertIn("y3-native-shared-baseline", result["error"])


BASELINE, PROPOSED = M.SHARED_PROFILES


def shared_walk(profile, events, **bounds):
    state = M.SharedSlotState()
    for event in events:
        after = M.shared_step(profile, state, event, **bounds)
        if after is None:
            raise AssertionError("disabled shared-slot event: "+event)
        state = after
    return state


class SharedSlotCalibrations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline = M.explore_shared(BASELINE, depth=8, preview_bound=3, suggestion_bound=2)
        cls.proposed = M.explore_shared(PROPOSED, depth=8, preview_bound=3, suggestion_bound=2)

    def test_y3_baseline_lists_every_shortest_owner_failure_for_both_clients(self):
        expected_r03 = {(f"r03.c{owner}.preview", f"{family}.c{other}.preview")
            for owner in range(2) for family in ("engineering", "r02-panel") for other in range(2)}
        expected_pf6 = set()
        for owner in range(2):
            prefix = (f"pf6.c{owner}.suggest", f"pf6.c{owner}.select")
            for family in ("engineering", "r02-panel"):
                for other in range(2):
                    expected_pf6.add(prefix+(f"{family}.c{other}.preview",))
            for other in range(2):
                expected_pf6.add(prefix+(f"pf6.c{other}.suggest",))
            expected_pf6.add(prefix+(f"pf6.c{owner}.select",))
        for family, expected in (("r03", expected_r03), ("pf6", expected_pf6)):
            for invariant in ("Y3_EXCLUSIVE_OWNER_PRESERVED", "Y3_LIVE_EXACT_OWNER_CANCEL_REACHABLE"):
                code = invariant+":"+family
                actual = {tuple(row["events"]) for row in self.baseline["counterexamples"]
                          if row["assertion"] == code}
                self.assertEqual(actual, expected, code)
                self.assertEqual(self.baseline["counterexampleCounts"][code], len(expected))
        self.assertEqual(len(self.baseline["counterexamples"]), 44)

    def test_y3_proposed_complete_depth_eight_graph_has_no_counterexample(self):
        self.assertTrue(self.proposed["completed"])
        self.assertTrue(self.proposed["searchSemantics"]["allShortestCounterexamplesComplete"])
        self.assertEqual(self.proposed["counterexamples"], [])
        self.assertGreater(self.proposed["enabledTransitions"], 1000)
        self.assertEqual(self.proposed["bounds"]["callersPerFamily"], 2)
        self.assertEqual(self.proposed["bounds"]["successfulPreviewStages"], 3)
        self.assertEqual(self.proposed["bounds"]["successfulSuggestionGenerations"], 2)
        self.assertEqual(set(self.proposed["disabledEventCounts"]), set(M.SHARED_EVENTS))

    def test_y3_named_three_family_acquisition_and_contention_witnesses_are_reachable(self):
        records = self.proposed["boundedInterleavingWitnesses"]
        self.assertEqual({row["calibration"] for row in records}, set(M.SHARED_INTERLEAVINGS))
        for record in records:
            with self.subTest(calibration=record["calibration"]):
                self.assertEqual(record["status"], "reachable-without-violation")
                self.assertGreaterEqual(len(record["families"]), 3)
                self.assertLessEqual(record["length"], 8)
                self.assertTrue(all(not row["violations"] for row in record["rows"]))

    def test_y3_existing_exclusive_owner_blocks_every_family_and_both_callers(self):
        for events in (("r03.c0.preview",), ("pf6.c0.suggest", "pf6.c0.select")):
            state = shared_walk(PROPOSED, events)
            for event in M.SHARED_EVENTS:
                if event.endswith((".preview", ".select", ".suggest")):
                    with self.subTest(owner=state.slot.family, incoming=event):
                        self.assertEqual(M.shared_step(PROPOSED, state, event), state)
            self.assertEqual(M.shared_cancel_unreachable(PROPOSED, state), ())

    def test_y3_same_family_different_client_cannot_replace_pf6_exclusive_owner(self):
        before = shared_walk(BASELINE, ("pf6.c0.suggest", "pf6.c0.select"))
        after = M.shared_step(BASELINE, before, "pf6.c1.suggest")
        self.assertIsNone(after.slot)
        self.assertEqual(after.exclusive_claims, before.exclusive_claims)
        self.assertEqual(set(M.shared_violations(BASELINE, before, "pf6.c1.suggest", after)), {
            "Y3_EXCLUSIVE_OWNER_PRESERVED:pf6", "Y3_LIVE_EXACT_OWNER_CANCEL_REACHABLE:pf6"})
        self.assertEqual(M.shared_step(PROPOSED, before, "pf6.c1.suggest"), before)
        released = M.shared_step(PROPOSED, before, "pf6.c0.cancel")
        self.assertFalse(released.exclusive_claims)
        self.assertIsNotNone(M.shared_step(PROPOSED, released, "pf6.c1.suggest"))

    def test_y3_same_caller_pf6_must_cancel_before_selecting_again(self):
        state = shared_walk(PROPOSED, ("pf6.c0.suggest", "pf6.c0.select"))
        self.assertEqual(M.shared_step(PROPOSED, state, "pf6.c0.select"), state)
        released = M.shared_step(PROPOSED, state, "pf6.c0.cancel")
        selected = M.shared_step(PROPOSED, released, "pf6.c0.select")
        self.assertEqual(selected.slot.token, state.slot.token+1)
        self.assertEqual(selected.exclusive_claims, (selected.slot,))

    def test_y3_soft_same_family_and_cross_family_replacement_do_not_invent_leases(self):
        for incoming in ("engineering.c1.preview", "r02-panel.c0.preview", "r02-panel.c1.preview"):
            with self.subTest(incoming=incoming):
                state = shared_walk(PROPOSED, ("engineering.c0.preview", incoming))
                self.assertNotEqual(state.slot, state.handles[2])
                self.assertFalse(state.exclusive_claims)
                self.assertEqual(M.shared_step(PROPOSED, state, "engineering.c0.cancel"), state)
                self.assertEqual(M.shared_step(PROPOSED, state, "engineering.c0.confirm"), state)
                self.assertEqual(M.shared_cancel_unreachable(PROPOSED, state), ())
        state = shared_walk(PROPOSED, ("engineering.c0.preview",))
        self.assertEqual(M.shared_step(PROPOSED, state, "r03.c1.preview"), state)
        suggested = M.shared_step(PROPOSED, state, "pf6.c1.suggest")
        self.assertEqual(suggested.slot, state.slot)
        self.assertEqual(M.shared_step(PROPOSED, suggested, "pf6.c1.select"), suggested)

    def test_y3_wrong_family_wrong_token_wrong_key_and_retired_token_preserve_owner(self):
        state = shared_walk(PROPOSED, ("r03.c0.preview", "r03.c0.cancel", "r03.c1.preview"))
        for event in ("engineering.c0.cancel_foreign_family", "r02-panel.c1.cancel_foreign_family",
                      "pf6.c0.cancel_foreign_family", "r03.c0.cancel_wrong_token",
                      "r03.c0.cancel_wrong_key", "r03.c0.cancel_stale"):
            with self.subTest(event=event):
                self.assertEqual(M.shared_step(PROPOSED, state, event), state)
                self.assertEqual(M.shared_violations(PROPOSED, state, event, state), ())
        released = M.shared_step(PROPOSED, state, "r03.c1.cancel")
        self.assertIsNone(released.slot)
        self.assertEqual(M.formal(released), M.formal(state))

    def test_y3_independent_cancelability_rejects_a_self_consistent_but_locked_model(self):
        for events, family in ((("r03.c0.preview",), "r03"),
                               (("engineering.c1.preview",), "engineering"),
                               (("pf6.c0.suggest", "pf6.c0.select"), "pf6")):
            state = shared_walk(PROPOSED, events)
            called = []
            def locked(state, event):
                called.append(event)
                return state
            self.assertEqual(M.shared_cancel_unreachable(PROPOSED, state, locked), (family,))
            self.assertTrue(called)
            self.assertTrue(all(event.endswith(".cancel") for event in called))

    def test_y3_judge_rejects_injected_endpoints_independently_of_generator(self):
        state = shared_walk(PROPOSED, ("r03.c0.preview",))
        cases = [
            ("engineering.c1.preview", dataclasses.replace(state, slot=None), "Y3_EXCLUSIVE_OWNER_PRESERVED:r03"),
            ("engineering.c1.preview", dataclasses.replace(state, exclusive_claims=()), "Y3_EXCLUSIVE_CLAIM_RETAINED:r03"),
            ("engineering.c1.cancel_foreign_family", dataclasses.replace(state, slot=None), "Y3_WRONG_CANCEL_PRESERVES_OWNER"),
            ("r03.c0.cancel", state, "Y3_EXACT_CANCEL_RELEASES_OWNER"),
            ("r03.c0.cancel_wrong_key", dataclasses.replace(state, world=1), "Y3_OVERLAY_ZERO_WRITE"),
            ("r03.c0.confirm", dataclasses.replace(state, world=1), "Y3_CONFIRM_ONE_HISTORY"),
            ("r03.c0.confirm", state, "Y3_CONFIRM_COMPLETE_EFFECT"),
            ("r03.c0.confirm", state, "Y3_CONFIRM_ALLOCATOR_ONCE"),
            ("r03.c0.confirm", state, "Y3_CONFIRM_TERMINATES_EXACT_OWNER"),
        ]
        for event, after, code in cases:
            with self.subTest(assertion=code):
                self.assertIn(code, M.shared_violations(PROPOSED, state, event, after))

    def test_y3_successful_exact_confirmation_has_one_history_and_allocator_step(self):
        before = shared_walk(PROPOSED, ("r03.c0.preview",))
        after = M.shared_step(PROPOSED, before, "r03.c0.confirm")
        self.assertEqual(M.shared_violations(PROPOSED, before, "r03.c0.confirm", after), ())
        self.assertEqual(after.undo, ((0, 0),))
        self.assertEqual(after.serial, 1)
        self.assertIsNone(after.slot)
        self.assertFalse(after.exclusive_claims)
        self.assertEqual(M.shared_step(PROPOSED, after, "r03.c0.cancel_stale"), after)


class RetiredReverseSpecifications(unittest.TestCase):
    """L516-2: PR #498's reproduction of the L498-1/L498-2 lock-up is retired.

    It asserted the fixed behaviour (cleanup-required, repeated TOKEN failures,
    reconnect still in error) as required, so it must not return to the tree."""
    ROOT = Path(__file__).resolve().parents[1]
    RETIRED = "tests/diagnostics/y3_r03_pr498.js"
    SIGNATURE = "PR #498 L498-1 / L498-2: one isolated, real native bridge per case"

    def test_y3_pr498_lockup_reproducer_stays_removed(self):
        self.assertFalse((self.ROOT / self.RETIRED).exists(),
                         "Y3_L516_PR498_REVERSE_SPEC_RETIRED: " + self.RETIRED)
        revived = sorted(str(path.relative_to(self.ROOT)) for path in (self.ROOT / "tests").rglob("*.js")
                         if self.SIGNATURE in path.read_text(encoding="utf-8", errors="replace"))
        self.assertEqual([], revived, "Y3_L516_PR498_REVERSE_SPEC_NOT_RENAMED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
