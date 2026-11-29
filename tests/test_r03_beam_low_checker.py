from __future__ import annotations
import unittest
from tests.r03_beam_low.checker import check,scan

class BeamLowChecker(unittest.TestCase):
    def test_R03_BEAM_LOW_INDEPENDENT_ONE_MM_SCAN(self):
        self.assertEqual(check(),[],'R03_BEAM_LOW_INDEPENDENT_ONE_MM_SCAN')
        self.assertEqual(len(scan()),88)
if __name__=='__main__': unittest.main()
