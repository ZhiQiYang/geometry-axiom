"""Reuse R447's probe after the real receipt validator's completed checkpoint.

The original probe now fails earlier at R386 when it injects a row without a
cost file. For the R396 ownership-layer negative control only, capture the real
validated timing profile first, then supply a consistent added-cost fixture to
the existing R447 row/cost injection. No receipt or repository file is changed.
"""
from copy import deepcopy
from pathlib import Path
import sys
from unittest import mock

ROOT = Path('/tmp/r15-second-template-s2-20261209')
sys.path.insert(0, str(ROOT / 'tests/diagnostics'))
import r447_pf6_historical_budget as original

phase = sys.argv[1]
if phase == 'baseline':
    original.probe('baseline')
elif phase == 'unknown-third':
    validated = original.runner.native_registry.timing_profile(ROOT)
    fixture = deepcopy(validated)
    extra = 'py:test_r447_unknown_control'
    assert extra not in fixture['added']
    fixture['added'][extra] = 1000
    with mock.patch.object(original.runner.native_registry, 'timing_profile',
                           return_value=fixture):
        original.probe('R447_UNKNOWN_NEW_WITH_MATCHING_COST')
else:
    raise ValueError('unknown phase: ' + phase)
