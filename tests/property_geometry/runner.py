"""Replay and bounded reduction shared by the CI tests and manual search tool."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import time

from . import differential, scenarios
from .driver import Bridge, CheckFailure, InfrastructureError, signature

INCONCLUSIVE = "__Z5_INCONCLUSIVE__"

def run_case(executable, case, *, seconds=25, transcript=None):
    with tempfile.TemporaryDirectory(prefix="geometry-z5-") as directory:
        if case.get("schema") == "z5-scene-case/1":
            return scenarios.evaluate_case(executable, case, directory, seconds=seconds, transcript=transcript)
        if case.get("kind") not in ("grid", "panel", "framing"):
            raise ValueError("unknown Z5 case schema")
        with Bridge(executable, directory, seconds=seconds) as bridge:
            if transcript is not None:
                transcript["commands"] = bridge.receipts
            return differential.evaluate_case(bridge.command, case, Path(directory))


def candidates(case):
    if case.get("schema") == "z5-scene-case/1":
        return scenarios.shrink_candidates(case)
    return differential.shrink_candidates(case)


def is_semantic(code):
    """Domain/setup errors are never evidence for a numerical product defect."""
    return bool(code and "SETUP" not in code and code not in (
        "Z5_FRAMING_ORACLE_ADMISSION", "Z5_OBSERVATION", "Z5_CASE_SCHEMA"))


def minimize(case, reproduce, failure_code, *, seconds=30, max_attempts=80):
    """Return a locally minimal witness, or explicitly report exhausted budget.

    reproduce(candidate, remaining_seconds) returns a failure code or None.
    Only the original semantic code is accepted; setup, crash and timeout must
    not return that code. Every accepted reduction is replayed again at the end.
    This is finite-domain delta debugging, not a claim of a global minimum.
    """
    if not is_semantic(failure_code):
        raise ValueError("cannot minimize a setup/infrastructure failure as a product witness")
    best = deepcopy(case)
    deadline = time.monotonic() + seconds
    attempts = 0
    inconclusive = 0
    seen = {json.dumps(best, sort_keys=True)}
    exhausted = False
    while True:
        changed = False
        for smaller in candidates(best):
            key = json.dumps(smaller, sort_keys=True)
            if key in seen:
                continue
            if attempts >= max_attempts or time.monotonic() >= deadline:
                exhausted = True
                break
            seen.add(key)
            attempts += 1
            remaining = deadline - time.monotonic()
            outcome = reproduce(smaller, remaining)
            if outcome == INCONCLUSIVE:
                inconclusive += 1
            if outcome == failure_code:
                best, changed = deepcopy(smaller), True
                break
        if exhausted or not changed:
            break
    verified = False
    if time.monotonic() < deadline:
        verified = reproduce(best, deadline-time.monotonic()) == failure_code
    return {"case": best, "attempts": attempts, "budget_exhausted": exhausted,
            "inconclusive_attempts": inconclusive,
            "locally_minimal": not exhausted and not inconclusive and verified, "replay_verified": verified,
            "failure_code": failure_code}


def minimize_native(executable, case, failure_code, **limits):
    def reproduce(candidate, remaining):
        try:
            result = run_case(executable, candidate, seconds=min(25, remaining))
        except (InfrastructureError, OSError):
            return INCONCLUSIVE
        except (AssertionError, ValueError) as error:
            code = signature(error)
            return code if is_semantic(code) else None
        # A completed transport with an unchecked domain is still not a proof
        # that this smaller candidate passed the original predicate.
        return INCONCLUSIVE if result.get("domain_gaps") else None
    return minimize(case, reproduce, failure_code, **limits)
