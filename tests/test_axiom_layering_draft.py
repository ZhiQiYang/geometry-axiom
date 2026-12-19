"""PR #331 regression: current SSOT coverage and strict analysis checks.

No product policy is adopted here.  New-suite census/cost remain pending until
the official CI importer supplies them.  Missing rescue files are assertion
failures, never import errors presented as a successful negative control.
"""
from pathlib import Path
import re
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / 'geometry-core/domain-decoupling'


class AxiomLayeringDraft(unittest.TestCase):
    def setUp(self):
        checker = DIRECTORY / 'check_axiom_layering.py.txt'
        draft = DIRECTORY / 'AXIOM-LAYERING-DRAFT.md'
        self.assertTrue(checker.is_file(), 'R331_CHECKER_PRESENT')
        self.assertTrue(draft.is_file(), 'R331_DRAFT_PRESENT')
        self.checker = runpy.run_path(str(checker))
        self.assertIn('check', self.checker, 'R331_CURRENT_CHECKER_API')
        self.axiom = (ROOT / '公理層.md').read_text(encoding='utf-8')
        self.draft = draft.read_text(encoding='utf-8')

    def check(self, draft=None, axiom=None):
        return self.checker['check'](self.axiom if axiom is None else axiom,
                                     self.draft if draft is None else draft)

    def test_current_document_matches_ssot(self):
        self.assertEqual([], self.check(), 'R331_CURRENT_TABLE_EXACT')

    def test_adopted_additions_remain_explicit(self):
        expected = {'D16a', 'D51a', 'D51b', 'D51c', 'I63a', 'I63b', 'I63c',
                    'R58a', 'R58b', 'D65', 'D66', 'D67', 'I75', 'I76', 'I77',
                    'R61', 'R62', 'R63', 'D⟨FT1⟩', 'I⟨FT1⟩', 'R⟨FT1⟩'}
        rows, problems = self.checker['table_rows'](self.draft)
        self.assertEqual([], problems)
        self.assertLessEqual(expected, {row[0] for row in rows}, 'R331_ALL_ADOPTED_ADDITIONS')
        self.assertLessEqual(expected, set(self.checker['parse_axiom'](self.axiom)),
                             'R331_ALL_ADOPTED_HEADERS')

    def test_bold_invariant_and_rule_headers(self):
        text = ('## 一、定義\n**D1 例**\n## 二、不變量\n'
                '**I63a 例**\n**I63b 例**\n**I63c 例**\n'
                '## 三、規則\n**R58a 例**\n**R58b 例**\n## 四、排除\n')
        self.assertEqual(['D1', 'I63a', 'I63b', 'I63c', 'R58a', 'R58b'],
                         self.checker['parse_axiom'](text), 'R331_BOLD_IR_HEADERS')

    def test_ft1_triplet_has_three_distinct_ids(self):
        text = ('## 一、定義\n**D51 專案**\nD⟨FT1⟩ 配方\n'
                'I⟨FT1⟩ 完整性\nR⟨FT1⟩ 保存\n## 四、排除\n')
        self.assertEqual(['D51', 'D⟨FT1⟩', 'I⟨FT1⟩', 'R⟨FT1⟩'],
                         self.checker['parse_axiom'](text), 'R331_FT1_TRIPLET')

    def test_paragraphs_and_exclusions_are_not_clause_headers(self):
        text = ('**D90 前言引用**\n## 一、定義\n**D1 例**\n'
                'D1 這是補充段，不是第二條。\nD62 只是正文引用。\n'
                '## 二、不變量\nI1 例\n## 三、規則\nR1 例\n'
                '## 四、排除\n**D91 預留條號**\nI91 預留\nR91 預留\n')
        self.assertEqual(['D1', 'I1', 'R1'], self.checker['parse_axiom'](text),
                         'R331_ONLY_NORMATIVE_HEADERS')

    def test_missing_duplicate_and_extra_rows_fail(self):
        line = next(row for row in self.draft.splitlines(keepends=True) if row.startswith('| D16a |'))
        for marker, mutated in (
            ('missing D16a', self.draft.replace(line, '', 1)),
            ('duplicate D16a', self.draft.replace(line, line + line, 1)),
            ('extra D999', self.draft.replace(line, line + line.replace('D16a', 'D999'), 1)),
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.check(mutated), 'R331_ROW_EXACT_SET')

    def test_duplicate_axiom_header_fails(self):
        line = next(row for row in self.axiom.splitlines(keepends=True) if row.startswith('**D16a '))
        self.assertIn('axiom duplicate D16a', self.check(axiom=self.axiom.replace(line, line + line, 1)),
                      'R331_DUPLICATE_SOURCE_HEADER')

    def test_false_summary_total_and_category_fail(self):
        summary = re.search(r'^分類 (\d+) 條。核心 (\d+)、宿主 (\d+)、木工 (\d+)、混合 (\d+)。$', self.draft, re.M)
        self.assertIsNotNone(summary, 'R331_SUMMARY_PRESENT')
        for index in (1, 2):
            start, end = summary.span(index)
            mutant = self.draft[:start] + str(int(summary.group(index)) + 1) + self.draft[end:]
            self.assertTrue(any(p.startswith('summary ') for p in self.check(mutant)),
                            'R331_FALSE_SUMMARY_REJECTED')

    def test_source_pin_rejects_stale_body(self):
        self.assertIn('source LF sha256 stale or missing',
                      self.check(axiom=self.axiom + '\n來源變動。\n'), 'R331_SOURCE_FRESHNESS')

    def test_deleted_whole_reverse_line_fails(self):
        mutant = self.checker['delete_reverse_line'](self.draft, 'D3')
        self.assertIsNotNone(mutant)
        self.assertIn('\n### D3\n', mutant)
        self.assertIn('reverse list missing D3', self.check(mutant), 'R331_REVERSE_LINE_REQUIRED')

    def test_reverse_missing_extra_and_duplicate_fail(self):
        wanted = self.checker['reverse_cites'](self.axiom).get('D3', set())
        self.assertTrue(wanted)
        cid = sorted(wanted)[0]
        start = self.draft.index('\n### D3\n')
        tail = self.draft[start:]
        line = next(row for row in tail.splitlines(keepends=True) if row.startswith('拆開後要跟著改的引用：'))
        remaining = sorted(wanted - {cid})
        missing = '拆開後要跟著改的引用：' + ('、'.join(remaining) + '。' if remaining else '沒有其他條文。') + '\n'
        cases = [('reverse miss D3:', missing),
                 ('reverse extra D3:', line.rstrip('\n。') + '、D999。\n'),
                 ('duplicate reverse cite D3', line.rstrip('\n。') + '、' + cid + '。\n')]
        for prefix, change in cases:
            mutant = self.draft[:start] + tail.replace(line, change, 1)
            self.assertTrue(any(p.startswith(prefix) for p in self.check(mutant)), 'R331_REVERSE_EXACT_SET')

    def test_reverse_chinese_slash_and_ft1(self):
        text = ('## 一、定義\n**D1 例**\n**D2 例**\n依D1/I1/R⟨FT1⟩。\n'
                'D⟨FT1⟩ 配方\n遵守I⟨FT1⟩。\nI⟨FT1⟩ 例\n'
                'R⟨FT1⟩ 保存\n依D1。\n## 二、不變量\nI1 例\n'
                '## 四、排除\n**D999 預留**\n依D1。\n')
        self.assertEqual({'D1': {'D2', 'R⟨FT1⟩'}, 'I1': {'D2'}, 'R⟨FT1⟩': {'D2'},
                          'I⟨FT1⟩': {'D⟨FT1⟩'}}, self.checker['reverse_cites'](text),
                         'R331_REVERSE_TOKEN_BOUNDARIES')

    def test_duplicate_reverse_list_and_missing_split_fail(self):
        start = self.draft.index('\n### D3\n')
        tail = self.draft[start:]
        line = next(row for row in tail.splitlines(keepends=True) if row.startswith('拆開後要跟著改的引用：'))
        mutant = self.draft[:start] + tail.replace(line, line + line, 1)
        self.assertIn('duplicate reverse list D3', self.check(mutant), 'R331_REVERSE_LIST_UNIQUE')
        self.assertIn('mixed without unique split D3',
                      self.check(self.draft.replace('\n### D3\n', '\n### 已移除\n', 1)),
                      'R331_MIXED_SECTION_REQUIRED')

    def test_host_reason_and_malformed_row_fail(self):
        line = next(row for row in self.draft.splitlines(keepends=True) if row.startswith('| D65 |'))
        mutant = self.draft.replace(line, line.replace('沒有木工政策的宿主機制', '未說明'), 1)
        self.assertIn('host reason missing D65', self.check(mutant), 'R331_HOST_REASON_REQUIRED')
        mutant = self.draft.replace(line, line.replace('| 宿主 |', '| 未知 |'), 1)
        self.assertTrue(any(p.startswith('malformed table row ') for p in self.check(mutant)),
                        'R331_UNKNOWN_CATEGORY_REJECTED')

    def test_refresh_is_idempotent_and_refuses_missing_rows(self):
        refresh = self.checker['refresh_derived']
        self.assertEqual(self.draft, refresh(self.axiom, self.draft), 'R331_DERIVED_FIELDS_REPRODUCIBLE')
        line = next(row for row in self.draft.splitlines(keepends=True) if row.startswith('| D16a |'))
        with self.assertRaisesRegex(ValueError, 'missing D16a', msg='R331_REFRESH_CANNOT_FILL_CLASSIFICATION'):
            refresh(self.axiom, self.draft.replace(line, '', 1))

    def test_historical_analysis_and_unadopted_options_are_labelled(self):
        for text in ('原有 207 列的理由、程式落點、逐條摘句和文末政策分析',
                     '歷史新方案（尚未採納，另案須完整逐條差異）',
                     '#350 S1', '不授權改條文或擴張產品'):
            self.assertIn(text, self.draft, 'R331_ANALYSIS_AUTHORITY_BOUNDARY')


if __name__ == '__main__':
    unittest.main(verbosity=2)
