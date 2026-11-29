#!/usr/bin/env python3
"""Issue #233: PF23 must separate the pure R43 oracle from a legal D7 scene."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "geometry-core" / "panel-fill" / "amendment-r2.1-R43.md"


class PF23AcceptanceDocument(unittest.TestCase):
    def test_oracle_and_legal_scene_are_not_conflated(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn(
            "PF23 原始 oracle（非 D7 場景）",
            text,
            "PF23_ACCEPTANCE_SPLIT_REQUIRED",
        )
        self.assertIn(
            "E1-legal D7 場景",
            text,
            "PF23_LEGAL_D7_SCENE_REQUIRED",
        )
        self.assertIn(
            "role `primary`",
            text,
            "PF23_LEGAL_PRIMARY_ROLE_REQUIRED",
        )
        self.assertIn(
            "[90,120]×[27,273]",
            text,
            "PF23_LEGAL_D7_FOOTPRINTS_REQUIRED",
        )
        self.assertNotIn(
            "G_角材層 = F（足跡合法連續）",
            text,
            "PF23_ILLEGAL_D7_CLAIM_FORBIDDEN",
        )
        self.assertIn(
            "原始單足跡 3／1／1",
            text,
            "PF23_ORIGINAL_ORACLE_RESULTS_RETAINED",
        )
        self.assertIn(
            "不再主張原始足跡可由 D7 建立",
            text,
            "PF23_HISTORICAL_CLAIM_CORRECTED",
        )


if __name__ == "__main__":
    unittest.main()
