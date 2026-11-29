"""Current-checkout diagnostic entrypoint regressions; no registration or cost data."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
DIAG = ROOT / 'tests/diagnostics'


class LiveDiagnosticEntrypoints(unittest.TestCase):
    def run_ok(self, args):
        proc = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return proc.stdout

    def test_R386_DIAGNOSTIC_R16_DRIVER_CURRENT_ADOPTED(self):
        row = json.loads((ROOT / 'geometry-web/cdp_sections.d/P1231.json').read_text())
        driver = json.loads((ROOT / 'geometry-web/cdp_sections.d/P2052.json').read_text())
        self.assertIsNotNone(row['cost'])
        self.assertIsNotNone(driver['cost'])
        cmd = ['node', str(DIAG / 'r16_driver_projection.cjs')]
        result = json.loads(self.run_ok([*cmd, '--phase', 'baseline']))
        self.assertEqual(result['p1231Count'], row['assertions'])
        self.assertIsNone(result['syntheticP1231'])
        self.assertEqual(result['driverP2052'], driver['assertions'])
        self.assertFalse(result['browserExecuted'])
        self.assertFalse(result['formalAcceptance'])
        proof = json.loads(self.run_ok([*cmd, '--withdraw-checks']))
        self.assertEqual([r['id'] for r in proof['results']], [
            'R16_WITHDRAW_DRIVER_PROJECTION', 'R16_WITHDRAW_DRIVER_FULL_UNION',
            'R16_R433_WITHDRAW_JOINT_ORDER'])
        for r in proof['results']:
            self.assertEqual([r[k]['exit'] for k in ('baseline','withdrawn','restored')], [0,1,0])

    def test_R386_DIAGNOSTIC_R16_BOUNDARY_CURRENT_ADOPTED(self):
        row = json.loads((ROOT / 'geometry-web/cdp_sections.d/P1231.json').read_text())
        self.assertIsNotNone(row['cost'])
        cmd = ['node', str(DIAG / 'r16_boundary_projection.cjs')]
        result = json.loads(self.run_ok([*cmd, '--phase', 'baseline']))
        self.assertEqual(result['actualP1231'], {'assertions':row['assertions'], 'cost':row['cost']})
        self.assertFalse(result['strictLoaderRejected'])
        self.assertFalse(result['browserExecuted'])
        proof = json.loads(self.run_ok([*cmd, '--withdraw-checks']))
        self.assertEqual([r['id'] for r in proof['results']], [
            'R335_WITHDRAW_CURRENT_LEGACY_PROJECTION','R335_WITHDRAW_FULL_REGISTRY_VALIDATION'])
        for r in proof['results']:
            self.assertEqual(r['baselineMutantRestoredExit'], [0,1,0])

    def test_R386_DIAGNOSTIC_R443_R396_WITHDRAWALS_CURRENT(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'proof'
            self.run_ok([sys.executable, '-B', str(ROOT / 'tests/native_sharding_mutation_check.py'),
                         '--r443-r396', '--output', str(output)])
            proof = json.loads((output / 'receipt.json').read_text())
            self.assertIs(proof['passed'], True)
            self.assertEqual(set(proof['timing_proofs']), {
                'R443F_R396_RESTORE_UNPROJECTED_SOURCE', 'R443F_R396_DROP_HISTORICAL_COST',
                'R443F_R396_DROP_HISTORICAL_SUITE', 'R443F_R396_ADMIT_UNKNOWN_HISTORICAL_COST'})
            for result in proof['timing_proofs'].values():
                self.assertEqual(result['baseline_mutant_restored_exit'], [0,1,0])


if __name__ == '__main__':
    unittest.main(verbosity=2)
