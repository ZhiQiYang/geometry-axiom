"""H5: real historical judge, explicit diagnostic view, no synthetic receipts."""
import contextlib
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest import mock
sys.path.insert(0,str(Path(__file__).parent))
import test_unittest_runner as runner

@contextlib.contextmanager
def diagnostic_view():
    # Counted peers and their original receipts remain strict. Only declared
    # pending candidates are isolated from this diagnostic history replay.
    rows=runner.native_registry.load_registry(runner.run_all.ROOT,allow_pending=True)
    counted=[r for r in rows if not (r['order'].startswith('new/') and r['expected']=={'mode':'pending-ci-census'})]
    with mock.patch.object(runner.native_registry,'load_registry',return_value=counted):
        profile=runner.native_registry.timing_profile(runner.run_all.ROOT)
        yield counted,profile,runner.run_all.build_suites()

def replay():
    runner.NativeShardCoverage('test_workspace_historical_budget').test_workspace_historical_budget()

@contextlib.contextmanager
def seam(rows,profile,suites,costs=None):
    with mock.patch.object(runner.native_registry,'load_registry',return_value=rows),\
         mock.patch.object(runner.native_registry,'timing_profile',return_value=profile),\
         mock.patch.object(runner.native_shards,'measured_profiles',return_value=profile['profiles']),\
         mock.patch.object(runner.native_shards,'added_suite_costs',return_value=profile['added'] if costs is None else costs),\
         mock.patch.object(runner.run_all,'build_suites',return_value=suites):
        yield

class H5NativeHistory(unittest.TestCase):
    def test_H5_NATIVE_VERIFIED_FUTURE_FRAGMENT(self):
        with diagnostic_view() as (rows,profile,suites):
            extra='node:h5_future_diagnostic_only'
            peer=deepcopy(next(r for r in rows if r['order'].startswith('new/')))
            peer.update(name=extra,order='new/node__h5_future_diagnostic_only')
            measured=deepcopy(profile);measured['added'][extra]=17
            for p in measured['profiles']:p[extra]=17
            # In-memory structural fixture, not a cost or census declaration.
            with seam([*rows,peer],measured,suites):replay()

    def test_H5_NATIVE_OLD_REDS_MISSING_ROW_ORDER_COST(self):
        with diagnostic_view() as (rows,profile,suites):
            for label,change,marker in [
                ('row',lambda rs,cs:rs.__setitem__(slice(None),[r for r in rs if r['name']!='node:face_length_overlay']),'R443_NEW_SUITES_REGISTERED_ONCE'),
                ('order',lambda rs,cs:next(r for r in rs if r['name']=='node:face_length_overlay').update(order='new/node__wrong'),'R443_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT'),
                ('cost',lambda rs,cs:cs.pop('py:test_panel_fill_builder'),'R396_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS'),
                ('unknown-cost',lambda rs,cs:cs.update({'node:h5_undeclared':17}),'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
            ]:
                changed=deepcopy(rows);costs=dict(profile['added']);change(changed,costs)
                with self.subTest(label=label),seam(changed,profile,suites,costs):
                    with self.assertRaisesRegex(AssertionError,marker):replay()

    def test_H5_NATIVE_UNVERIFIED_ROW_WITH_MATCHING_COST(self):
        with diagnostic_view() as (rows,profile,suites):
            peer=deepcopy(next(r for r in rows if r['order'].startswith('new/')))
            peer.update(name='node:h5_fabricated',order='new/node__h5_fabricated')
            with seam([*rows,peer],profile,suites,{**profile['added'],peer['name']:17}):
                with self.assertRaisesRegex(AssertionError,'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'):replay()

    def test_H5_NATIVE_REAL_LOADER_REJECTS_FABRICATED_RECEIPT(self):
        with diagnostic_view() as (rows,profile,suites):
            peer=deepcopy(next(r for r in rows if r['order'].startswith('new/')))
            peer.update(name='node:h5_without_receipt',order='new/node__h5_without_receipt')
            with mock.patch.object(runner.native_registry,'load_registry',return_value=[*rows,peer]):
                with self.assertRaisesRegex(ValueError,'R386_NATIVE_EXACT_COST_COVERAGE'):
                    runner.native_registry.timing_profile(runner.run_all.ROOT)

    def test_H5_NATIVE_COST_VALUE_DRIFT_STILL_REJECTS(self):
        with diagnostic_view() as (rows,profile,suites):
            costs=dict(profile['added']);costs['node:workspace_view_state']+=1
            with mock.patch.object(runner.native_shards,'added_suite_costs',return_value=costs):
                # #560 194fd5225: classify() rejects the drift before the later equality.
                with self.assertRaisesRegex(AssertionError,'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS: L4_NATIVE_COSTS_MATCH_VERIFIED_REGISTRY$'):replay()

if __name__=='__main__':unittest.main()
