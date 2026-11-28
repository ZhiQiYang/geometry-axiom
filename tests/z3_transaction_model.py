"""Z3: bounded, source-backed transition models; this is not a product emulator.

The two integer values below are abstract representatives, not geometry,
World memory, tokens, object IDs, or proof of byte equality.  History stores
the representatives; the identity allocator is deliberately *not* restored
with history (D60/D61).  No history entry is silently dropped: exploration stops
enabling further writes at the declared history bound.

The three state families reflect the actual implementations.  In particular,
R02 has a replaceable soft native preview, R03/PF6 have exclusive host leases,
R09b's two libraries are pure candidate builders without commit authority, and
R13 saves raw inputs as project edits before preparing a separate model/review.

Profiles are a reviewed abstraction with fixed source references, not an
automatic proof that the JavaScript/C/Python implementation refines the model.
The JSON report separates model witnesses from native/bridge replay evidence.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import time
from collections import deque
from dataclasses import dataclass, replace
from typing import Callable, Iterable

MAIN = "f9c911cb17028e1fac633f15a0823f839de00ede"
PF6 = "2b5a8d187265ad1e561e4cf4fffd2fbc6cb8e79d"
R09B = "559ec8036cde6ebe0d6975cd49e0578037319691"
R09B_CARRIERS = "92be74e4eae9ab18245463152e445bd311f13fec"
R13 = "f7f3f699655fbe53e0a4a90f07c7885bd14c3d15"


@dataclass(frozen=True)
class Profile:
    name: str
    sha: str
    family: str
    exclusive_preview: bool = False
    preview_receipt: bool = False
    retire_cleanup: bool = False
    retain_preflight: bool = True
    no_op: bool = False
    proposed: bool = False


PROFILES = (
    Profile("r02-finish-layout", MAIN, "transport", no_op=True),
    Profile("pf6-app", PF6, "transport", True, True, True, True),
    Profile("r03-main", MAIN, "transport", True, True, False, False),
    Profile("r03-proposed", MAIN, "transport", True, True, True, True,
            proposed=True),
    Profile("r03-main-peer", MAIN, "peer"),
    Profile("r03-proposed-peer", MAIN, "peer", proposed=True),
    Profile("r09b-source-reassociation", R09B, "draft"),
    Profile("r09b-model-carrier-edit", R09B_CARRIERS, "draft"),
    Profile("r13-reconstruction-model", R13, "project"),
)

# References name the original read, not a derived receipt or a mutable branch.
SOURCES = {
    "common": [
        [MAIN, "公理層.md", "D51:982-990; D60/D61:1142-1166; I8/I8a:1279-1335; I55:1815-1828; I76/I77:2107-2122; R56:2766-2787"],
        [MAIN, "geometry-web/reference-workspace.js", "68-109 (lease and confirmation owners)"],
    ],
    "r02-finish-layout": [
        [MAIN, "geometry-web/panel-fill-adapter.js", "191-205,211-300,316-331"],
        [MAIN, "geometry-web/engineering_bridge.inc", "190-256"],
    ],
    "pf6-app": [
        [PF6, "geometry-web/panel-fill-builder-session.js", "69-107,109-199"],
        [PF6, "geometry-web/panel-fill-builder-workspace.js", "114-172"],
    ],
    "r03-main": [
        [MAIN, "geometry-web/framing-template-session.js", "13-17,57-108"],
        [MAIN, "geometry-web/framing-template-workspace.js", "64-71,96-123"],
        [MAIN, "geometry-web/framing_template_bridge.inc", "298-348"],
        [MAIN, "geometry-web/app.js", "526-530,741-746,2040-2043,2916,2959-2960"],
    ],
    "r03-main-peer": [
        [MAIN, "geometry-web/framing_template_bridge.inc", "298-348"],
        [MAIN, "geometry-web/engineering_bridge.inc", "190-222"],
        [MAIN, "geometry-core/transactions.inc", "526-549"],
    ],
    "r09b-source-reassociation": [
        [R09B, "geometry-web/source_reassociation.py", "1-7,74-85,276-287,318-398"],
    ],
    "r09b-model-carrier-edit": [
        [R09B_CARRIERS, "geometry-web/model_carrier_edit.py", "1-7,69-79,90-141,194-290"],
    ],
    "r13-reconstruction-model": [
        [R13, "geometry-web/reconstruction-workspace.js", "155-181"],
        [R13, "geometry-web/reference-workspace.js", "545-552,902-943"],
        [R13, "geometry-web/space-workspace.js", "865-887,935-943,1065-1066"],
    ],
}

TRANSPORT_EVENTS = (
    "preview.start", "preview.ok", "preview.rejected", "preview.reply_lost",
    "input.edit", "confirm.start", "confirm.preflight_rejected", "confirm.token_rejected",
    "confirm.core_rejected", "confirm.ok", "confirm.no_change",
    "confirm.reply_lost", "cancel.start", "cancel.ok",
    "cancel.preflight_rejected", "cancel.reply_lost", "form.close",
    "workspace.switch", "context.retire", "form.open", "save_as", "open_project",
    "history.undo", "history.redo", "source.external_change",
    "service.restart", "receipt.recover", "network.still_unavailable",
)
PF6_EXTRA_EVENTS = ("suggest.start", "suggest.ok", "suggest.rejected",
                   "suggest.reply_lost", "selection.edit", "selection.empty", "preview.no_op")
PEER_EVENTS = ("preview.start", "preview.ok", "peer.engineering_preview",
               "cancel.start", "cancel.ok", "cancel.token_rejected", "peer.cancel")
DRAFT_EVENTS = (
    "source.inspect", "selection.edit", "candidate.prepare",
    "candidate.validate", "candidate.drop", "source.change",
    "source.restore", "candidate.validation_error",
)
PROJECT_EVENTS = (
    "record.edit", "model.prepare_start", "model.prepare_ok",
    "model.prepare_error", "model.cancel", "model.confirm",
    "model.core_rejected", "form.close", "workspace.switch", "form.open",
    "save_as", "open_project", "history.undo", "history.redo",
    "service.restart",
)


@dataclass(frozen=True)
class State:
    # Formal World/project snapshot names, their complete logical history, and
    # the process allocator.  The reduced world-changing case allocates one ID.
    world: int = 0
    project: int = 0
    undo: tuple[tuple[int, int], ...] = ()
    redo: tuple[tuple[int, int], ...] = ()
    serial: int = 0
    saved: tuple[int, int] = (0, 0)
    dirty: bool = False
    frame: int = 0
    epoch: int = 0
    phase: str = "idle"
    visible: bool = True
    retired: bool = False
    lease: bool = False
    native: bool = False
    handle: bool = False
    fresh: bool = True
    receipt: str = ""
    cleanup: bool = False
    unobserved_commit: bool = False
    suggestions: bool = False
    selected: bool = False


def snapshot(s: State) -> tuple[int, int]:
    return s.world, s.project


def formal(s: State) -> tuple:
    return snapshot(s), s.undo, s.redo, s.serial


def clear(s: State, phase: str) -> State:
    return replace(s, phase=phase, lease=False, native=False, handle=False,
                   receipt="", cleanup=False, unobserved_commit=False)


def commit(s: State, history_bound: int, *, project_only=False,
           observed=True) -> State | None:
    if len(s.undo) >= history_bound:
        return None
    return replace(s, world=s.world if project_only else 1-s.world,
                   project=1-s.project if project_only else s.project,
                   undo=s.undo+(snapshot(s),), redo=(),
                   serial=s.serial+(not project_only), frame=s.frame+1,
                   dirty=s.dirty or observed,
                   unobserved_commit=not observed)


def history_step(s: State, event: str) -> State | None:
    if event == "history.undo" and s.undo:
        w, p = s.undo[-1]
        return replace(s, world=w, project=p, undo=s.undo[:-1],
                       redo=s.redo+(snapshot(s),), frame=s.frame+1,
                       dirty=True, fresh=False)
    if event == "history.redo" and s.redo:
        w, p = s.redo[-1]
        return replace(s, world=w, project=p, redo=s.redo[:-1],
                       undo=s.undo+(snapshot(s),), frame=s.frame+1,
                       dirty=True, fresh=False)
    return None


def transport_step(p: Profile, s: State, e: str, cap: int) -> State | None:
    pf6 = p.name == "pf6-app"
    busy = s.phase in ("suggesting", "previewing", "confirming", "cancelling", "unknown")
    pending = s.lease or busy
    ready = s.phase in ("confirmable", "stale", "cleanup-required", "invalid")
    if pf6 and e.startswith("suggest."):
        if e == "suggest.start":
            if not s.visible or s.retired or busy or s.native:
                return None
            return replace(s, phase="suggesting", lease=True, fresh=True,
                           suggestions=False, selected=False, handle=False)
        if s.phase != "suggesting":
            return None
        if e == "suggest.rejected":
            return clear(s, "rejected")
        if e == "suggest.reply_lost":
            return replace(s, phase="unknown", receipt="suggest")
        if e == "suggest.ok":
            if s.retired or not s.fresh:
                return clear(s, "cancelled")
            return replace(s, phase="suggested", suggestions=True)
        return None
    if pf6 and e.startswith("selection."):
        if not s.visible or s.retired or busy or not s.suggestions:
            return None
        if s.handle:
            return replace(s, phase="cancelling", selected=e == "selection.edit", cleanup=True)
        return replace(s, phase="suggested", selected=e == "selection.edit")
    if e == "preview.start":
        blocked = busy if pf6 else pending
        if not s.visible or s.retired or blocked or (p.exclusive_preview and s.native):
            return None
        if pf6 and (not s.suggestions or not s.fresh):
            return None
        # A soft R02 preview replaces the one global native candidate; a lease
        # owner must instead finish its existing candidate before starting.
        return replace(s, phase="previewing", lease=p.exclusive_preview,
                       handle=False, native=False, fresh=True, receipt="", cleanup=False)
    if e == "preview.no_op":
        if not pf6 or s.phase != "previewing" or s.selected:
            return None
        if s.retired or not s.fresh:
            return clear(s, "cancelled")
        return replace(s, phase="suggested", native=False, handle=False)
    if e in ("preview.ok", "preview.reply_lost", "preview.rejected"):
        if s.phase != "previewing":
            return None
        if e == "preview.rejected":
            return clear(s, "rejected")
        if pf6 and not s.selected:
            return None
        if e == "preview.reply_lost":
            if p.preview_receipt:
                return replace(s, phase="unknown", native=True, handle=False,
                               receipt="preview", cleanup=False)
            # Raw fetch in R02 cannot recover the lost token.  It has no
            # exclusive lease, and batch_preview can replace this soft slot.
            return replace(s, phase="invalid", native=True, handle=False)
        if s.retired or not s.fresh:
            return replace(s, phase="cancelling", native=True, handle=True,
                           cleanup=True)
        return replace(s, phase="confirmable", native=True, handle=True)
    if e == "input.edit":
        if not s.visible or s.retired or s.phase in ("confirming", "unknown"):
            return None
        if p.exclusive_preview and pending and not pf6:
            return s  # Actual form rejects/ignores editing while its lease exists.
        if pf6 and busy:
            return None
        if s.handle:
            return replace(s, phase="cancelling", handle=pf6, cleanup=True,
                           suggestions=False, selected=False)
        return replace(clear(s, "idle"), fresh=False, suggestions=False, selected=False)
    if e == "confirm.start":
        if not s.visible or s.retired or not s.fresh or s.phase != "confirmable" or not s.handle:
            return None
        return replace(s, phase="confirming", lease=True)
    if e.startswith("confirm."):
        if s.phase != "confirming":
            return None
        if e in ("confirm.preflight_rejected", "confirm.token_rejected"):
            # A definite non-transport rejection; this does not model PF6's
            # transport:true,sent:false -> confirm-not-sent same-candidate retry.
            if p.exclusive_preview and not p.retain_preflight:
                # Native was not called.  Main R03 finishConfirmation nevertheless
                # clears the only UI handle and host lease (source-backed bug).
                return replace(s, phase="rejected", lease=False, handle=False)
            return replace(s, phase="cleanup-required" if p.exclusive_preview else "invalid", lease=p.exclusive_preview,
                           cleanup=s.retired and p.retire_cleanup)
        if e == "confirm.core_rejected":
            # R03 STALE/NATIVE_INVALID and PF6 EXPIRED/INVALID/CAPACITY consume
            # the matching candidate.  This is NOT the preflight rejection case.
            if not p.exclusive_preview:
                # R02 checked(reply) throws; the catch marks invalid but retains
                # the old handle even though the native slot was consumed.
                return replace(s, phase="invalid", lease=False, native=False)
            return clear(s, "rejected")
        if e == "confirm.no_change":
            return clear(s, "committed") if p.no_op and s.fresh else None
        if e not in ("confirm.ok", "confirm.reply_lost") or not s.fresh or not s.native:
            return None
        after = commit(s, cap, observed=e == "confirm.ok")
        if after is None:
            return None
        if e == "confirm.ok":
            return clear(after, "committed")
        return replace(after, phase="unknown", native=False, receipt="confirm")
    if e == "cancel.start":
        if pf6 and s.lease and s.phase in ("suggested", "rejected") and not s.native:
            return clear(s, "cancelled")
        if not ready or not s.handle or (not s.visible and not s.cleanup):
            return None
        return replace(s, phase="cancelling")
    if e.startswith("cancel."):
        if s.phase != "cancelling":
            return None
        if e == "cancel.preflight_rejected":
            return replace(s, phase="cleanup-required", cleanup=s.retired and p.retire_cleanup)
        if e == "cancel.reply_lost":
            if not p.exclusive_preview:
                return replace(s, phase="invalid", native=False, handle=False, cleanup=False)
            return replace(s, phase="unknown", native=False, receipt="cancel")
        if e == "cancel.ok":
            return clear(s, "cancelled")
        return None
    if e in ("form.close", "workspace.switch"):
        if not s.visible:
            return None
        if p.exclusive_preview and pending or s.phase in ("confirming", "unknown"):
            return s
        if s.handle:
            return replace(s, visible=False, retired=True, handle=False,
                           phase="cancelling", cleanup=True)
        return replace(s, visible=False, retired=True)
    if e == "context.retire":
        # The public lifecycle hook is a separate fault-injection surface.
        # Ordinary navigation calls close() first and is blocked while leased;
        # this witness does not prove a user-visible navigation path to retire.
        if not s.visible:
            return None
        after = replace(s, visible=False, retired=True)
        if pf6 and not busy and s.lease and not s.native:
            return clear(after, "cancelled")
        if s.handle and ready:
            if p.exclusive_preview:
                return replace(after, phase="stale", cleanup=p.retire_cleanup)
            return replace(after, phase="cancelling", handle=False, cleanup=True)
        return after
    if e == "form.open":
        if s.visible or s.lease or s.phase in ("suggesting", "previewing", "confirming", "unknown", "cancelling"):
            return None
        return replace(s, phase="idle", visible=True, retired=False, fresh=True)
    if e == "receipt.recover":
        if s.phase != "unknown" or not s.receipt or s.receipt == "unavailable":
            return None
        if s.receipt == "preview":
            return replace(s, phase="cancelling", handle=True, receipt="", cleanup=True)
        if s.receipt == "suggest":
            return clear(s, "cancelled")
        if s.receipt == "confirm":
            return clear(replace(s, dirty=True), "committed")
        return clear(s, "cancelled")
    if e == "network.still_unavailable":
        return s if s.phase == "unknown" else None
    if e == "service.restart":
        if s.epoch:
            return None
        # A lost old-process receipt cannot be manufactured after restart.
        # Preserve an ambiguity fence.  Liveness is conditional on a receipt,
        # not an unconditional requirement to cancel a dead process's token.
        return replace(s, epoch=1, serial=0, native=False, fresh=False,
                       phase="unknown" if pending or s.handle else "idle",
                       receipt="unavailable" if pending or s.handle else "")
    if e == "save_as":
        if pending:
            return s
        return replace(s, saved=snapshot(s), dirty=False)
    if e == "open_project":
        if pending or len(s.undo) >= cap:
            return s if pending else None
        w, q = s.saved
        return clear(replace(s, world=w, project=q, undo=s.undo+(snapshot(s),),
                             redo=(), frame=s.frame+1, visible=False, retired=True,
                             dirty=False, fresh=False), "idle")
    if e.startswith("history."):
        if pending:
            return s
        after = history_step(s, e)
        if after and after.handle:
            after = replace(after, phase="stale")
        return after
    if e == "source.external_change":
        # The bridge permits out-of-band definition changes; the host stamp
        # must reject stale confirmation even if an undo later restores bytes.
        after = commit(s, cap)
        if after is None:
            return None
        phase = "stale" if ready else s.phase
        return replace(after, phase=phase, fresh=False)
    return None


@dataclass(frozen=True)
class DraftState:
    source: int = 0
    selection: int = 0
    candidate: tuple[int, int] | None = None
    inspected: bool = False
    validated: bool = False
    # Explicitly always false in both advertised native library capabilities.
    committed: bool = False
    history: tuple = ()


@dataclass(frozen=True)
class PeerState:
    """One observed foreign preview, not a general concurrent-owner proof."""
    phase: str = "idle"
    lease: bool = False
    handle: bool = False
    slot_owner: str = "none"
    world: int = 0
    history: tuple = ()


def peer_step(p: Profile, s: PeerState, e: str, cap: int) -> PeerState | None:
    if e == "preview.start" and s.phase == "idle":
        return replace(s, phase="previewing", lease=True)
    if e == "preview.ok" and s.phase == "previewing":
        return replace(s, phase="confirmable", handle=True, slot_owner="r03")
    if e == "peer.engineering_preview" and s.slot_owner == "r03":
        # batch_preview accepts another family and reference_stage destroys the
        # previous transaction.  The first JS-only P does not change either path.
        return replace(s, slot_owner="engineering")
    if e == "cancel.start" and s.handle and s.phase == "confirmable":
        return replace(s, phase="cancelling")
    if e == "cancel.ok" and s.phase == "cancelling" and s.slot_owner == "r03":
        return replace(s, phase="cancelled", lease=False, handle=False, slot_owner="none")
    if e == "cancel.token_rejected" and s.phase == "cancelling" and s.slot_owner != "r03":
        return replace(s, phase="confirmable")
    if e == "peer.cancel" and s.slot_owner == "engineering":
        return replace(s, slot_owner="none")
    return None


def draft_step(p: Profile, s: DraftState, e: str, cap: int) -> DraftState | None:
    if e == "source.inspect":
        return replace(s, inspected=True)
    if e == "selection.edit":
        return replace(s, selection=1-s.selection, validated=False)
    if e == "candidate.prepare":
        return replace(s, candidate=(s.source, s.selection), validated=False)
    if e == "candidate.validate":
        if s.candidate is None:
            return None
        return replace(s, validated=s.candidate == (s.source, s.selection))
    if e == "candidate.drop":
        return replace(s, candidate=None, validated=False)
    if e in ("source.change", "source.restore"):
        return replace(s, source=1 if e == "source.change" else 0, validated=False)
    if e == "candidate.validation_error":
        return replace(s, validated=False)
    return None


def project_step(p: Profile, s: State, e: str, cap: int) -> State | None:
    if e == "record.edit":
        # Input is itself saved project data, not a transient preview edit.
        out = commit(s, cap, project_only=True)
        return replace(out, fresh=False) if out else None
    if e == "model.prepare_start":
        if not s.visible or s.retired or s.phase == "preparing":
            return None
        return replace(s, phase="preparing", handle=False, fresh=True)
    if e == "model.prepare_ok":
        if s.phase != "preparing":
            return None
        if not s.fresh or s.retired:
            return replace(s, phase="rejected", handle=False)
        return replace(s, phase="prepared", handle=True)
    if e == "model.prepare_error":
        return replace(s, phase="rejected", handle=False) if s.phase == "preparing" else None
    if e in ("model.cancel", "model.core_rejected"):
        return replace(s, phase="cancelled" if e.endswith("cancel") else "rejected", handle=False)
    if e == "model.confirm":
        if not s.handle:
            return s  # The WeakMap lookup rejects an absent/consumed handle.
        out = replace(s, handle=False)  # consume before final validation
        if not s.fresh or s.retired:
            return replace(out, phase="rejected")
        out = commit(out, cap, project_only=True)
        return replace(out, phase="committed") if out else None
    if e in ("form.close", "workspace.switch"):
        return replace(s, visible=False, retired=True, handle=False, fresh=False)
    if e == "form.open":
        return replace(s, visible=True, retired=False, phase="idle", handle=False)
    if e == "save_as":
        return replace(s, saved=snapshot(s), dirty=False)
    if e == "open_project":
        if len(s.undo) >= cap:
            return None
        w, q = s.saved
        return replace(s, world=w, project=q, undo=s.undo+(snapshot(s),), redo=(),
                       frame=s.frame+1, dirty=False, fresh=False, visible=False,
                       retired=True, handle=False)
    if e.startswith("history."):
        return history_step(s, e)
    if e == "service.restart":
        return replace(s, epoch=1, fresh=False) if not s.epoch else None
    return None


def violations(p: Profile, before, event: str, after) -> tuple[str, ...]:
    out = []
    if isinstance(after, PeerState):
        if event == "peer.engineering_preview" and before.lease and before.handle and after.slot_owner != "r03":
            out.append("Z3_PEER_REPLACED_EXACT_OWNER")
        if after.world != before.world or after.history != before.history:
            out.append("Z3_PEER_PREVIEW_ZERO_WRITE")
        return tuple(out)
    if isinstance(after, DraftState):
        if after.committed or after.history:
            out.append("Z3_DRAFT_HAS_NO_COMMIT_AUTHORITY")
        if after.validated and after.candidate != (after.source, after.selection):
            out.append("Z3_DRAFT_REPLAY_CONSISTENCY")
        return tuple(out)
    if p.family == "transport":
        if p.exclusive_preview and after.native and not after.lease:
            out.append("Z3_PENDING_NATIVE_RETAINS_LEASE")
        # This is reachability under eventual successful transport, not "the
        # cancel button is enabled during I/O".  Existing requests/receipts or
        # the retained cleanup owner provide the allowed path to cancellation.
        route = after.visible or after.cleanup or after.phase in (
            "suggesting", "previewing", "confirming", "cancelling", "unknown")
        if p.exclusive_preview and after.lease and not route:
            out.append("Z3_CANCEL_REACHABLE")
        if before.phase == "unknown" and event in ("confirm.start", "preview.start", "suggest.start"):
            out.append("Z3_UNKNOWN_NOT_RETRANSMITTED")
        zero = (event.startswith(("preview.", "cancel.", "suggest.", "selection.")) or event in (
            "input.edit", "form.close", "workspace.switch", "context.retire", "form.open",
            "confirm.start", "confirm.preflight_rejected", "confirm.token_rejected", "confirm.core_rejected",
            "confirm.no_change", "receipt.recover", "network.still_unavailable"))
        if zero and formal(before) != formal(after):
            out.append("Z3_ZERO_WRITE_TRANSITION")
        if zero and after.dirty != before.dirty and not (
                event == "receipt.recover" and before.receipt == "confirm" and before.unobserved_commit):
            out.append("Z3_ZERO_WRITE_DIRTY")
        if event in ("confirm.ok", "confirm.reply_lost") and not before.fresh:
            out.append("Z3_CONFIRM_FRESH_CANDIDATE")
        if event in ("confirm.ok", "confirm.reply_lost") and (
                len(after.undo) != len(before.undo)+1 or after.undo[-1] != snapshot(before)):
            out.append("Z3_CONFIRM_ONE_HISTORY")
        if event in ("confirm.ok", "confirm.reply_lost") and (
                snapshot(after) != (1-before.world, before.project) or after.redo):
            out.append("Z3_CONFIRM_COMPLETE_EFFECT")
        if event in ("confirm.ok", "confirm.reply_lost") and after.serial != before.serial+1:
            out.append("Z3_COMMIT_ALLOCATOR_ONCE")
    else:
        zero = event.startswith("model.") and event != "model.confirm"
        rejected_confirm = event == "model.confirm" and (not before.handle or not before.fresh or before.retired)
        if (zero or rejected_confirm) and formal(before) != formal(after):
            out.append("Z3_PROJECT_CANDIDATE_ZERO_WRITE")
        if (zero or rejected_confirm) and before.dirty != after.dirty:
            out.append("Z3_ZERO_WRITE_DIRTY")
        if after.world != before.world and event not in ("open_project", "history.undo", "history.redo"):
            out.append("Z3_PROJECT_ONLY_DOES_NOT_EDIT_WORLD")
        real_commit = event == "record.edit" or (event == "model.confirm" and
                      before.handle and before.fresh and not before.retired)
        if real_commit and (after.undo != before.undo+(snapshot(before),) or after.redo or
                            after.project != 1-before.project or not after.dirty):
            out.append("Z3_PROJECT_ONE_HISTORY")
        if event != "service.restart" and after.serial != before.serial:
            out.append("Z3_PROJECT_PRESERVES_ALLOCATOR")
    if event.startswith("history.") and after.serial != before.serial:
        out.append("Z3_HISTORY_DOES_NOT_REWIND_ALLOCATOR")
    if event == "history.undo" and before.undo and before != after:
        if (snapshot(after) != before.undo[-1] or after.undo != before.undo[:-1] or
                after.redo != before.redo+(snapshot(before),)):
            out.append("Z3_UNDO_FULL_SNAPSHOT")
    if event == "history.redo" and before.redo and before != after:
        if (snapshot(after) != before.redo[-1] or after.redo != before.redo[:-1] or
                after.undo != before.undo+(snapshot(before),)):
            out.append("Z3_REDO_FULL_SNAPSHOT")
    if event == "save_as":
        if formal(before) != formal(after):
            out.append("Z3_SAVE_NO_FORMAL_WRITE")
        if before != after and (after.saved != snapshot(before) or after.dirty):
            out.append("Z3_SAVE_CURRENT_FORMAL_SNAPSHOT")
    if event == "open_project" and before != after:
        if (snapshot(after) != before.saved or after.handle or after.native or
                after.serial != before.serial or after.undo != before.undo+(snapshot(before),) or after.redo):
            out.append("Z3_OPEN_RESTORES_NO_EXECUTION_AUTHORITY")
    return tuple(out)


class BoundExceeded(RuntimeError):
    pass


def bfs(initial, events: tuple[str, ...], step: Callable, judge: Callable,
        *, depth: int, state_limit: int, deadline: float) -> dict:
    """Breadth-first edges are checked before state deduplication.

    First occurrence of each named assertion is a shortest first-failure
    sequence: all proper prefixes satisfy every checked invariant.  A violating
    state is not expanded; other states continue so
    independent defects can be found.  'states' includes violating endpoints.
    Exhaustion/timeout raises, never produces a successful report.
    """
    queue = deque([(initial, ())])
    seen = {initial}
    findings = {}
    edges = 0
    layer_counts = [1]+[0]*depth
    event_counts = dict.fromkeys(events, 0)
    while queue:
        if time.monotonic() > deadline:
            raise BoundExceeded("Z3 model time limit exceeded; no completed result")
        state, trace = queue.popleft()
        if len(trace) == depth:
            continue
        for event in events:
            after = step(state, event)
            if after is None:
                continue
            edges += 1
            event_counts[event] += 1
            path = trace+(event,)
            faults = judge(state, event, after)
            for code in faults:
                findings.setdefault(code, {"assertion": code, "events": list(path),
                    "length": len(path), "before": dataclasses.asdict(state),
                    "after": dataclasses.asdict(after),
                    "evidenceKind": "bounded-model-counterexample",
                    "productReplay": "required-separate-evidence"})
            if after not in seen:
                seen.add(after)
                layer_counts[len(path)] += 1
                if len(seen) > state_limit:
                    raise BoundExceeded("Z3 model state limit exceeded; no completed result")
                if not faults:
                    queue.append((after, path))
    return {"states": len(seen), "enabledTransitions": edges,
            "firstVisitCountsByDepth": layer_counts, "eventCounts": event_counts,
            "counterexamples": list(findings.values()), "completed": True}


def explore(p: Profile, *, depth=6, history_bound=2,
            state_limit=200000, seconds=30.0) -> dict:
    if not 0 <= depth <= 12 or not 1 <= history_bound <= 4 or state_limit < 1 or seconds <= 0:
        raise ValueError("depth 0..12; history bound 1..4; positive state/time bounds required")
    events, initial, step = ((PEER_EVENTS, PeerState(), peer_step) if p.family == "peer"
                            else (DRAFT_EVENTS, DraftState(), draft_step) if p.family == "draft"
                            else (PROJECT_EVENTS, State(), project_step) if p.family == "project"
                            else (PF6_EXTRA_EVENTS+tuple(e for e in TRANSPORT_EVENTS if e != "confirm.no_change"), State(), transport_step) if p.name == "pf6-app"
                            else (tuple(e for e in TRANSPORT_EVENTS if p.no_op or e != "confirm.no_change"), State(), transport_step))
    result = bfs(initial, events, lambda s,e: step(p,s,e,history_bound),
                 lambda a,e,b: violations(p,a,e,b), depth=depth,
                 state_limit=state_limit, deadline=time.monotonic()+seconds)
    return {"feature": p.name, "sourceSha": p.sha, "proposed": p.proposed,
            "coverageKind": "reviewed-transition-abstraction", "family": p.family,
            "events": list(events), "depth": depth, "historyBound": history_bound,
            "sources": SOURCES.get("r03-main-peer" if p.family == "peer" else "r03-main" if p.proposed else p.name, []), **result}


def report(**bounds) -> dict:
    return {"schema": "z3-transaction-model/1", "main": MAIN,
            "abstraction": {
                "formalValueRepresentatives": [0, 1], "byteEqualityProof": False,
                "identityAllocation": "one new identity per modelled native commit; marks abstracted",
                "restartBound": 1, "restartAssumption": "same formal project restored; new process epoch and serial zero",
                "noSilentHistoryTruncation": True,
                "notModelled": ["geometry", "payload/schema exhaustiveness", "capacity 32 rollover",
                                "arbitrary multiple simultaneous owners beyond the one engineering peer witness", "browser rendering",
                                "permanent network recovery liveness", "full cross-feature dispatch arbitration",
                                "PF6 subset geometry or every repeated selection interleaving",
                                "PF6 transport.sent=false confirm-not-sent retry of the same candidate after owner recheck"],
                "networkLiveness": "conditional on original receipt remaining obtainable",
                "knownEpochCleanup": "restart abstraction conservatively fences all pending owners; proposed known-token no-send release is stronger and must be verified separately",
                "firstPatchResidual": "r03-proposed-peer remains a failing boundary profile; first JS patch does not arbitrate generic native preview owners",
                "retirementReachability": "public lifecycle hook; ordinary guarded UI navigation is separate; UI route unverified",
                "nativeReplay": "separate tests required for every reported product finding"},
            "profiles": [explore(p, **bounds) for p in PROFILES]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, default=6)
    parser.add_argument("--history-bound", type=int, default=2)
    parser.add_argument("--state-limit", type=int, default=200000)
    parser.add_argument("--seconds", type=float, default=30)
    parser.add_argument("--output")
    args = parser.parse_args()
    try:
        result = report(depth=args.depth, history_bound=args.history_bound,
                        state_limit=args.state_limit, seconds=args.seconds)
    except (BoundExceeded, ValueError) as exc:
        parser.exit(2, str(exc)+"\n")
    text = json.dumps(result, ensure_ascii=False, indent=2)+"\n"
    if args.output:
        from pathlib import Path
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return 0  # Completion is not 'no defects': inspect each counterexamples list.


if __name__ == "__main__":
    raise SystemExit(main())
