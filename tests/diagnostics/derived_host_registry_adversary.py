"""A fabricated new/ cost is an adversary, never a timing receipt."""
from copy import deepcopy
from pathlib import Path
import sys
from unittest import mock
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests'))
import test_unittest_runner as checks
names={'py:test_derived_host_read_model','node:derived_host_presentation'}
rows=checks.native_registry.load_registry(ROOT,allow_pending=True)
added_rows=[deepcopy(row) for row in rows if row['name'] in names]
assert {row['name'] for row in added_rows}==names,'R205D_ADVERSARY_FIXTURE_ROWS'
old_rows=[row for row in rows if row['name'] not in names]
with mock.patch.object(checks.native_registry,'load_registry',return_value=old_rows):
    costs=checks.native_shards.added_suite_costs()
for row in added_rows:
    row['expected']={'mode':'count','count':10,'unit':'test' if row['name'].startswith('py:') else 'node test'}
    costs[row['name']]=12345
with mock.patch.object(checks.native_registry,'load_registry',return_value=old_rows+added_rows):
    with mock.patch.object(checks.native_shards,'added_suite_costs',return_value=costs):
        checks.NativeShardCoverage('test_workspace_historical_budget').test_workspace_historical_budget()
print('UNSAFE fabricated new/ rows accepted without a CI cost receipt')
