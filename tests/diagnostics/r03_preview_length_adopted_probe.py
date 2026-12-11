"""Simulated P470-1 adoption for the R2054 native-history probe. NOT a receipt.

After the official census/cost import, node:r03_preview_length has a counted
declaration and a cost record. The R2054_NATIVE_HISTORY probe must then still
fail *at the guard* that test_workspace_historical_budget reaches through
historical_native_registry.classify (#560 194fd5225), and must pass once that
guard is withdrawn; otherwise the named test is vacuous after adoption.

Only in memory: the counted declaration and one ci-report cost record (whose
source hash deliberately names no receipt) are injected through mocks. Nothing
is written under the repository; the cost record lives in a temp directory.

    python -B tests/diagnostics/r03_preview_length_adopted_probe.py guard|withdrawn
"""
import inspect
import json
from pathlib import Path
import runpy
import sys
import tempfile
import textwrap
import traceback
from copy import deepcopy
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import historical_native_registry
import native_registry
import test_unittest_runner as runner

NAME = 'node:r03_preview_length'
GUARD = "verified = native_registry.timing_profile(root)['added']"
mode = sys.argv[1] if len(sys.argv) > 1 else ''
if mode not in ('guard', 'withdrawn'):
    raise SystemExit('usage: r03_preview_length_adopted_probe.py guard|withdrawn')

original_load = native_registry.load_registry
original_paths = native_registry._paths


def adopted_load(root, *, allow_pending=False):
    rows = deepcopy(original_load(root, allow_pending=True))
    matches = [row for row in rows if row['name'] == NAME]
    assert len(matches) == 1, 'R2054_ADOPTED_SIM_ROW'
    if matches[0]['expected'] == {'mode': 'pending-ci-census'}:
        matches[0]['expected'] = {'count': 18, 'mode': 'count', 'unit': 'node test'}
    return rows


if mode == 'withdrawn':
    method = historical_native_registry.classify
    source = textwrap.dedent(inspect.getsource(method))
    assert source.count(GUARD) == 1, 'R2054_ADOPTED_SIM_GUARD_SITE'
    namespace = dict(vars(historical_native_registry))
    exec(compile(source.replace(GUARD, 'verified = added', 1), '<withdrawn-R396-guard>', 'exec'), namespace)
    historical_native_registry.classify = namespace[method.__name__]

with tempfile.TemporaryDirectory(prefix='r2054-adopted-') as directory:
    cost = Path(directory) / (native_registry.key(NAME) + '.json')
    cost.write_text(json.dumps({'kind': 'ci-report', 'name': NAME, 'planning_upper_ms': 120000,
                                'schema': 'geometry-native-cost/1', 'source_sha256': '0' * 64},
                               indent=2, sort_keys=True) + '\n', encoding='utf-8', newline='\n')

    def adopted_paths(root, folder):
        result = original_paths(root, folder)
        if Path(folder) == native_registry.COSTS:
            # The real import may already have created this cost. Replace only
            # its entry in the mock view; never replace the real file or source.
            result = sorted([path for path in result if path.name != cost.name] + [cost])
        return result

    sys.argv = [str(ROOT / 'tests/diagnostics/r03_preview_length_registry_probe.py'), 'baseline']
    with mock.patch.object(native_registry, 'load_registry', adopted_load), \
            mock.patch.object(native_registry, '_paths', adopted_paths):
        try:
            runpy.run_path(sys.argv[0], run_name='__main__')
        except Exception:
            traceback.print_exc()
            sys.exit(1)
