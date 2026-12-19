"""Calibration and bounded contracts for the Z3 transition models.

These are model tests.  They must not be reported as native/bridge/App replay.
Actual R03 lifecycle and retained-candidate regressions have separate tests.
"""
import dataclasses
import time
import unittest

try:
    from . import z3_transaction_model as M
except ImportError:
    import z3_transaction_model as M


P = {p.name: p for p in M.PROFILES}


def walk(profile, events, *, cap=2):
    p = P[profile]
    s = M.PeerState() if p.family == "peer" else M.DraftState() if p.family == "draft" else M.State()
    step = {"draft": M.draft_step, "transport": M.transport_step,
            "project": M.project_step, "peer": M.peer_step}[p.family]
    for event in events:
        after = step(p, s, event, cap)
        if after is None:
            raise AssertionError("disabled model event: "+event)
        s = after
    return s


class ModelContracts(unittest.TestCase):
    def test_shortest_r03_counterexamples_and_navigation_guard(self):
        a = M.explore(P["r03-main"], depth=2)
        self.assertEqual(a["counterexamples"], [])
        a = M.explore(P["r03-main"], depth=4)
        # Both same-length native-retained rejection branches must be emitted;
        # retaining only the first per assertion previously hid TOKEN rejection.
        self.assertEqual([(x["assertion"], x["events"]) for x in a["counterexamples"]], [
            ("Z3_CANCEL_REACHABLE", ["preview.start", "preview.ok", "context.retire"]),
            ("Z3_PENDING_NATIVE_RETAINS_LEASE", ["preview.start", "preview.ok",
                "confirm.start", "confirm.preflight_rejected"]),
            ("Z3_PENDING_NATIVE_RETAINS_LEASE", ["preview.start", "preview.ok",
                "confirm.start", "confirm.token_rejected"]),
        ])
        ready = walk("r03-main", ["preview.start", "preview.ok"])
        self.assertEqual(M.transport_step(P["r03-main"], ready, "workspace.switch", 2), ready)
        self.assertEqual(M.transport_step(P["r03-main"], ready, "form.close", 2), ready)

    def test_proposed_cleanup_and_retention_models_have_no_depth_eight_violation(self):
        result = M.explore(P["r03-proposed"], depth=8)
        self.assertTrue(result["completed"])
        self.assertGreater(result["enabledTransitions"], 1000)
        self.assertEqual(result["counterexamples"], [])
        state = walk("r03-proposed", ["preview.start", "preview.ok", "context.retire"])
        self.assertTrue(state.cleanup)
        state = M.transport_step(P["r03-proposed"], state, "cancel.start", 2)
        self.assertEqual(state.phase, "cancelling")

    def test_preflight_and_terminal_native_refusals_are_different(self):
        s = walk("r03-main", ["preview.start", "preview.ok", "confirm.start"])
        retained = M.transport_step(P["r03-main"], s, "confirm.preflight_rejected", 2)
        consumed = M.transport_step(P["r03-main"], s, "confirm.core_rejected", 2)
        self.assertTrue(retained.native)
        self.assertFalse(retained.handle)
        self.assertFalse(consumed.native)
        self.assertEqual(M.violations(P["r03-main"], s, "confirm.core_rejected", consumed), ())
        fixed = M.transport_step(P["r03-proposed"], s, "confirm.preflight_rejected", 2)
        self.assertTrue(fixed.native and fixed.lease and fixed.handle)

    def test_soft_r02_candidate_does_not_require_preview_lease(self):
        s = walk("r02-finish-layout", ["preview.start", "preview.ok"])
        self.assertTrue(s.native and s.handle)
        self.assertFalse(s.lease)
        self.assertEqual(M.violations(P["r02-finish-layout"], M.State(), "preview.ok", s), ())
        confirming = M.transport_step(P["r02-finish-layout"], s, "confirm.start", 2)
        after = M.transport_step(P["r02-finish-layout"], confirming, "confirm.core_rejected", 2)
        self.assertTrue(after.handle)  # actual adapter catch retains it
        self.assertFalse(after.native or after.lease)

    def test_pf6_analysis_and_empty_selection_have_no_native_token(self):
        s = walk("pf6-app", ["suggest.start", "suggest.ok"])
        self.assertTrue(s.lease and s.suggestions)
        self.assertFalse(s.native or s.handle)
        no_op = walk("pf6-app", ["suggest.start", "suggest.ok", "preview.start", "preview.no_op"])
        self.assertEqual(M.formal(no_op), M.formal(M.State()))
        self.assertFalse(no_op.native or no_op.handle)
        late = walk("pf6-app", ["suggest.start", "suggest.ok", "preview.start",
                                "context.retire", "preview.no_op"])
        self.assertFalse(late.lease or late.native)
        self.assertEqual(M.explore(P["pf6-app"], depth=8)["counterexamples"], [])

    def test_lost_confirmation_is_not_retried_or_double_recorded(self):
        s = walk("r03-proposed", ["preview.start", "preview.ok", "confirm.start", "confirm.reply_lost"])
        self.assertEqual(s.phase, "unknown")
        self.assertEqual(len(s.undo), 1)
        self.assertTrue(s.unobserved_commit)
        for event in ("preview.start", "confirm.start", "cancel.start"):
            self.assertIsNone(M.transport_step(P["r03-proposed"], s, event, 2))
        recovered = M.transport_step(P["r03-proposed"], s, "receipt.recover", 2)
        self.assertEqual(M.formal(recovered), M.formal(s))
        self.assertTrue(recovered.dirty)
        self.assertFalse(recovered.lease)
        self.assertIsNone(M.transport_step(P["r03-proposed"], recovered, "receipt.recover", 2))

    def test_restart_does_not_invent_an_old_receipt_or_reuse_authority(self):
        s = walk("r03-proposed", ["preview.start", "preview.ok", "confirm.start", "confirm.reply_lost", "service.restart"])
        self.assertEqual((s.phase, s.receipt, s.epoch), ("unknown", "unavailable", 1))
        self.assertFalse(s.native or s.fresh)
        self.assertIsNone(M.transport_step(P["r03-proposed"], s, "receipt.recover", 2))
        self.assertEqual(M.transport_step(P["r03-proposed"], s, "network.still_unavailable", 2), s)

    def test_peer_slot_replacement_remains_a_first_patch_residual(self):
        for name in ("r03-main-peer", "r03-proposed-peer"):
            with self.subTest(profile=name):
                report = M.explore(P[name], depth=8)
                self.assertEqual([(x["assertion"], x["events"]) for x in report["counterexamples"]],
                    [("Z3_PEER_REPLACED_EXACT_OWNER", ["preview.start", "preview.ok", "peer.engineering_preview"])])
                s = walk(name, ["preview.start", "preview.ok", "peer.engineering_preview", "cancel.start", "cancel.token_rejected"])
                self.assertTrue(s.lease and s.handle)
                self.assertEqual(s.slot_owner, "engineering")
                self.assertEqual((s.world, s.history), (0, ()))
        s = walk("r03-main-peer", ["preview.start", "preview.ok"])
        self.assertIn("Z3_PEER_PREVIEW_ZERO_WRITE", M.violations(P["r03-main-peer"], s,
            "peer.engineering_preview", dataclasses.replace(s, world=1)))

    def test_r09b_validation_is_advisory_not_confirmation(self):
        for name in ("r09b-source-reassociation", "r09b-model-carrier-edit"):
            with self.subTest(profile=name):
                a = walk(name, ["candidate.prepare", "candidate.validate"])
                self.assertTrue(a.validated)
                b = walk(name, ["candidate.prepare", "source.change", "candidate.validate"])
                self.assertFalse(b.validated)
                c = walk(name, ["candidate.prepare", "source.change", "source.restore", "candidate.validate"])
                self.assertTrue(c.validated)
                self.assertFalse(c.committed)
                self.assertEqual(c.history, ())
                self.assertNotIn("confirm.start", M.explore(P[name], depth=6)["events"])

    def test_r13_saved_inputs_and_uncommitted_model_are_distinct(self):
        p = P["r13-reconstruction-model"]
        saved_input = walk(p.name, ["record.edit"])
        self.assertEqual(saved_input.world, 0)
        self.assertEqual(len(saved_input.undo), 1)
        candidate = walk(p.name, ["record.edit", "model.prepare_start", "model.prepare_ok"])
        cancelled = M.project_step(p, candidate, "model.cancel", 2)
        self.assertEqual(M.formal(cancelled), M.formal(saved_input))
        self.assertTrue(cancelled.dirty)
        # ABA of project contents does not revive the prepared handle.
        a = walk(p.name, ["model.prepare_start", "model.prepare_ok", "record.edit", "history.undo"])
        self.assertEqual(M.snapshot(a), (0, 0))
        self.assertFalse(a.fresh)
        rejected = M.project_step(p, a, "model.confirm", 2)
        self.assertEqual(M.formal(rejected), M.formal(a))
        self.assertFalse(rejected.handle)

    def test_history_restores_snapshot_and_never_rewinds_same_process_allocator(self):
        s = walk("r03-proposed", ["preview.start", "preview.ok", "confirm.start", "confirm.ok"])
        undone = M.transport_step(P["r03-proposed"], s, "history.undo", 2)
        self.assertEqual(M.snapshot(undone), (0, 0))
        self.assertEqual(undone.serial, s.serial)
        redone = M.transport_step(P["r03-proposed"], undone, "history.redo", 2)
        self.assertEqual(M.snapshot(redone), M.snapshot(s))
        self.assertEqual(redone.undo, s.undo)
        self.assertEqual(redone.redo, ())

    def test_judge_detects_named_faults_independently_of_transition_rules(self):
        # Each bad endpoint is constructed independently of the transition
        # generator.  A disabled transition is not counted as a detected fault.
        p = P["r03-proposed"]
        ready = walk(p.name, ["preview.start", "preview.ok"])
        committed = walk(p.name, ["preview.start", "preview.ok", "confirm.start", "confirm.ok"])
        undone = M.transport_step(p, committed, "history.undo", 2)
        unknown = dataclasses.replace(ready, phase="unknown", receipt="preview")
        cases = [
            (ready, "cancel.ok", dataclasses.replace(ready, world=1), "Z3_ZERO_WRITE_TRANSITION"),
            (ready, "cancel.ok", dataclasses.replace(ready, dirty=True), "Z3_ZERO_WRITE_DIRTY"),
            (ready, "confirm.preflight_rejected", dataclasses.replace(ready, lease=False, handle=False), "Z3_PENDING_NATIVE_RETAINS_LEASE"),
            (ready, "context.retire", dataclasses.replace(ready, visible=False, retired=True, phase="stale"), "Z3_CANCEL_REACHABLE"),
            (unknown, "confirm.start", dataclasses.replace(unknown, phase="confirming"), "Z3_UNKNOWN_NOT_RETRANSMITTED"),
            (dataclasses.replace(ready, fresh=False), "confirm.ok", committed, "Z3_CONFIRM_FRESH_CANDIDATE"),
            (ready, "confirm.ok", dataclasses.replace(committed, undo=()), "Z3_CONFIRM_ONE_HISTORY"),
            (ready, "confirm.ok", dataclasses.replace(committed, world=ready.world), "Z3_CONFIRM_COMPLETE_EFFECT"),
            (ready, "confirm.ok", dataclasses.replace(committed, serial=2), "Z3_COMMIT_ALLOCATOR_ONCE"),
            (committed, "history.undo", dataclasses.replace(undone, serial=0), "Z3_HISTORY_DOES_NOT_REWIND_ALLOCATOR"),
            (committed, "history.undo", dataclasses.replace(undone, world=1), "Z3_UNDO_FULL_SNAPSHOT"),
            (undone, "history.redo", dataclasses.replace(committed, project=1), "Z3_REDO_FULL_SNAPSHOT"),
            (committed, "save_as", dataclasses.replace(committed, undo=()), "Z3_SAVE_NO_FORMAL_WRITE"),
            (committed, "save_as", dataclasses.replace(committed, saved=(0, 0), dirty=False), "Z3_SAVE_CURRENT_FORMAL_SNAPSHOT"),
            (committed, "open_project", dataclasses.replace(committed, handle=True, frame=99), "Z3_OPEN_RESTORES_NO_EXECUTION_AUTHORITY"),
        ]
        for before, event, after, code in cases:
            with self.subTest(assertion=code):
                self.assertIn(code, M.violations(p, before, event, after))

    def test_draft_and_project_judges_reject_injected_authority_or_partial_history(self):
        p = P["r09b-source-reassociation"]
        s = M.DraftState(candidate=(0, 0))
        self.assertIn("Z3_DRAFT_HAS_NO_COMMIT_AUTHORITY",
                      M.violations(p, s, "candidate.validate", dataclasses.replace(s, committed=True)))
        self.assertIn("Z3_DRAFT_REPLAY_CONSISTENCY",
                      M.violations(p, s, "candidate.validate", dataclasses.replace(s, source=1, validated=True)))
        p = P["r13-reconstruction-model"]
        s = walk(p.name, ["model.prepare_start", "model.prepare_ok"])
        cases = [
            ("model.cancel", dataclasses.replace(s, project=1), "Z3_PROJECT_CANDIDATE_ZERO_WRITE"),
            ("model.cancel", dataclasses.replace(s, dirty=True), "Z3_ZERO_WRITE_DIRTY"),
            ("model.confirm", dataclasses.replace(s, world=1), "Z3_PROJECT_ONLY_DOES_NOT_EDIT_WORLD"),
            ("model.confirm", dataclasses.replace(s, project=1, dirty=True), "Z3_PROJECT_ONE_HISTORY"),
            ("record.edit", dataclasses.replace(s, serial=1), "Z3_PROJECT_PRESERVES_ALLOCATOR"),
        ]
        for event, after, code in cases:
            with self.subTest(assertion=code):
                self.assertIn(code, M.violations(p, s, event, after))

    def test_bfs_checks_deduplicated_edges_and_shortest_witness(self):
        @dataclasses.dataclass(frozen=True)
        class Node:
            value: int = 0
        def step(s, e):
            if e == "direct" and s.value == 0:
                return Node(1)
            if e == "detour" and s.value == 0:
                return Node(2)
            if e == "finish" and s.value == 2:
                return Node(1)
            if e == "same-state":
                return s
        def judge(before, event, after):
            return ("TARGET",) if after.value == 1 else ("SELF_EDGE",) if event == "same-state" else ()
        report = M.bfs(Node(), ("direct", "detour", "finish", "same-state"), step, judge,
                       depth=3, state_limit=10, deadline=time.monotonic()+2)
        self.assertEqual({x["assertion"]: x["events"] for x in report["counterexamples"]},
                         {"TARGET": ["direct"], "SELF_EDGE": ["same-state"]})

    def test_model_bound_or_timeout_is_an_error_not_a_successful_partial_report(self):
        with self.assertRaises(M.BoundExceeded):
            M.explore(P["r03-main"], depth=4, state_limit=1)
        with self.assertRaises(M.BoundExceeded):
            M.bfs(M.State(), (), lambda *_: None, lambda *_: (), depth=4,
                  state_limit=10, deadline=time.monotonic()-1)
        with self.assertRaises(ValueError):
            M.explore(P["r03-main"], history_bound=0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
