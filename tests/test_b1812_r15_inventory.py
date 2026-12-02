"""B1812: read-only R15 inventory, source fidelity and authority separation."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "docs/r15-review/inventory.py"

AXIOM = """# 精確來源

### 分層契約

- **K 共用核心**：D1、I1。
- **M 同條分層**：D2。
- **W 固定木工模板**：D3。
- **H 宿主與相容契約**：D4、R1。

## 一、定義

**D1 座標**：整數毫米；不可略去此句。

**D2 混合條文**

核心契約（K）：精確求值 🧭。
第二行核心文字。

固定木工模板契約（W）：明確提供策略。
第二行具體約束。

**D3 模板**：保留原有模板輸入。

**D4 宿主**：共同保存機制。木工消費者另守原契約。

## 二、不變量

I1 精確相等：全部比較精確。

## 三、規則

**R1** 完整保存：保存完整來源。

## 四、排除

此尾段不屬 R1。
"""


def encoded(value):
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def sha(value):
    if isinstance(value, str):
        value = value.encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def module():
    spec = importlib.util.spec_from_file_location("_b1812_r15_inventory", TOOL)
    result = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = result
    before = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(result)
    finally:
        sys.dont_write_bytecode = before
    return result


def rows(result):
    return {row["id"]: row for row in result["clauses"]}


def codes(result):
    return {row["code"] for row in result["diagnostics"]}


def analysis(*entries):
    header = "| 條號 | 分類 | 公理自標 | 理由 | 程式落點 | 不一致 |\n| --- | --- | --- | --- | --- | --- |\n"
    return ("<!-- R15_ANALYSIS_TABLE_START -->\n" + header + "".join(
        f"| {cid} | {classification} | {scope} | {reason} | 原稿落點 | — |\n"
        for cid, classification, scope, reason in entries
    ) + "<!-- R15_ANALYSIS_TABLE_END -->\n").encode("utf-8")


def proposal(source, row, segments):
    return encoded({"schema": "geometry-r15-splits/1", "axiom_sha256_lf": sha(source),
                    "clauses": [{"id": row["id"], "source_sha256_lf": sha(row["source"]),
                                 "segments": segments}]})


def amendment(source, row, classification="混合"):
    return {"schema": "geometry-r15-analysis-amendments/1", "axiom_sha256_lf": sha(source),
            "entries": [{"id": row["id"], "source_sha256_lf": sha(row["source"]),
                         "classification": classification, "reason": "逐句呈閱推論，未改正式作用域。",
                         "decision_sources": ["https://example.invalid/review"],
                         "status": "proposed-current-analysis"}]}


class ReadOnlyR15Inventory(unittest.TestCase):
    def test_json_cli_preserves_input_bytes_and_only_writes_stdout(self):
        self.assertTrue(TOOL.is_file(), "B1812_READONLY_CLI_ENTRY")
        with tempfile.TemporaryDirectory(prefix="b1812-r15-") as directory:
            root = Path(directory)
            source = root / "axiom.md"
            source.write_bytes(AXIOM.encode())
            before = source.read_bytes()
            result = subprocess.run([sys.executable, "-B", str(TOOL), "--axiom", str(source),
                                     "--format", "json"], capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, "B1812_READONLY_CLI_EXIT")
            self.assertEqual(result.stderr, b"", "B1812_READONLY_CLI_STDERR")
            parsed = json.loads(result.stdout)
            self.assertTrue(parsed["ok"], "B1812_READONLY_CLI_READY")
            self.assertEqual(source.read_bytes(), before, "B1812_READONLY_INPUT_UNCHANGED")
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["axiom.md"], "B1812_READONLY_NO_NEW_FILE")

    def test_all_formal_scopes_are_independent_of_analysis(self):
        self.assertTrue(TOOL.is_file(), "B1812_FORMAL_SCOPE_ENTRY")
        result = module().build_inventory(AXIOM.encode())
        self.assertTrue(result["structural_ok"], "B1812_FORMAL_STRUCTURE")
        self.assertEqual({cid: row["formal_scope"] for cid, row in rows(result).items()},
                         {"D1": "K", "D2": "M", "D3": "W", "D4": "H", "I1": "K", "R1": "H"},
                         "B1812_FORMAL_SCOPE_EXACT")

    def test_plain_and_bold_headers_and_named_ft1_are_all_visible(self):
        self.assertTrue(TOOL.is_file(), "B1812_HEADER_FORMS_ENTRY")
        source = AXIOM.replace("D3。", "D3、D⟨FT1⟩、I⟨FT1⟩、R⟨FT1⟩。")
        source = source.replace("**D4 宿主**", "D⟨FT1⟩ 配方：來源。\nI⟨FT1⟩ 配方守門：交易。\nR⟨FT1⟩ 配方保存：還原。\n\n**D4 宿主**")
        result = module().build_inventory(source.encode())
        self.assertEqual(set(rows(result)), {"D1", "D2", "D3", "D4", "I1", "R1", "D⟨FT1⟩", "I⟨FT1⟩", "R⟨FT1⟩"},
                         "B1812_HEADER_FORMS_COMPLETE")
        self.assertTrue(result["ok"], "B1812_HEADER_FORMS_READY")

    def test_fenced_examples_and_bare_definition_references_are_not_headers(self):
        self.assertTrue(TOOL.is_file(), "B1812_HEADER_FALSE_POSITIVE_ENTRY")
        source = AXIOM.replace("第二行核心文字。", "第二行核心文字。\nD31 的參數沿原義。\n```text\n**D99 範例**：不得算條文。\nI99 範例。\n```\n")
        result = module().build_inventory(source.encode())
        self.assertEqual(len(result["clauses"]), 6, "B1812_HEADER_FALSE_POSITIVE_COUNT")
        self.assertIn("**D99 範例**", rows(result)["D2"]["source"], "B1812_HEADER_FALSE_POSITIVE_SOURCE")

    def test_unassigned_clause_is_reported_without_candidate_scope_fallback(self):
        self.assertTrue(TOOL.is_file(), "B1812_UNASSIGNED_ENTRY")
        source = AXIOM.replace("## 二、不變量", "**D9 新條**：尚未列分類。\n\n## 二、不變量")
        candidate = {"schema": "geo261-clause-proposal/1", "status": "proposed-not-approved",
                     "clauses": [{"id": "D9", "scope": "W", "after": "舊候選不能授權分類"}]}
        result = module().build_inventory(source.encode(), encoded(candidate))
        self.assertTrue(result["structural_ok"], "B1812_UNASSIGNED_REPORTABLE")
        self.assertIsNone(rows(result)["D9"]["formal_scope"], "B1812_UNASSIGNED_NO_FALLBACK")
        self.assertTrue(result["needs_review"], "B1812_UNASSIGNED_REVIEW")
        self.assertFalse(result["ok"], "B1812_UNASSIGNED_NOT_GREEN")
        self.assertIn("SCOPE_UNASSIGNED", codes(result), "B1812_UNASSIGNED_DIAGNOSTIC")

    def test_duplicate_formal_assignment_cannot_be_green(self):
        self.assertTrue(TOOL.is_file(), "B1812_DUPLICATE_SCOPE_ENTRY")
        result = module().build_inventory(AXIOM.replace("D3。", "D3、D1。").encode())
        self.assertFalse(result["structural_ok"], "B1812_DUPLICATE_SCOPE_REJECTED")
        self.assertIn("SCOPE_DUPLICATE", codes(result), "B1812_DUPLICATE_SCOPE_DIAGNOSTIC")

    def test_unknown_scope_letter_cannot_be_green(self):
        self.assertTrue(TOOL.is_file(), "B1812_UNKNOWN_SCOPE_ENTRY")
        result = module().build_inventory(AXIOM.replace("**W 固定木工模板**", "**X 未定分類**").encode())
        self.assertFalse(result["structural_ok"], "B1812_UNKNOWN_SCOPE_REJECTED")
        self.assertIn("SCOPE_UNKNOWN", codes(result), "B1812_UNKNOWN_SCOPE_DIAGNOSTIC")

    def test_scope_reference_to_missing_clause_is_rejected(self):
        self.assertTrue(TOOL.is_file(), "B1812_GHOST_SCOPE_ENTRY")
        result = module().build_inventory(AXIOM.replace("D3。", "D3、D99。").encode())
        self.assertFalse(result["structural_ok"], "B1812_GHOST_SCOPE_REJECTED")
        self.assertIn("SCOPE_UNKNOWN_ID", codes(result), "B1812_GHOST_SCOPE_DIAGNOSTIC")

    def test_missing_scope_does_not_drop_the_complete_clause(self):
        self.assertTrue(TOOL.is_file(), "B1812_MISSING_SCOPE_ENTRY")
        result = module().build_inventory(AXIOM.replace("D4、R1。", "R1。").encode())
        self.assertIn("D4", rows(result), "B1812_MISSING_SCOPE_FULL_ROW")
        self.assertIn("木工消費者另守原契約。", rows(result)["D4"]["source"], "B1812_MISSING_SCOPE_FULL_TEXT")
        self.assertFalse(result["ok"], "B1812_MISSING_SCOPE_NOT_GREEN")

    def test_duplicate_clause_headers_are_not_silently_overwritten(self):
        self.assertTrue(TOOL.is_file(), "B1812_DUPLICATE_HEADER_ENTRY")
        source = AXIOM.replace("## 二、不變量", "**D1 重複**：不得覆蓋。\n\n## 二、不變量")
        result = module().build_inventory(source.encode())
        self.assertFalse(result["structural_ok"], "B1812_DUPLICATE_HEADER_REJECTED")
        self.assertIn("CLAUSE_DUPLICATE", codes(result), "B1812_DUPLICATE_HEADER_DIAGNOSTIC")

    def test_mixed_parts_reconstruct_header_every_sentence_and_separators(self):
        self.assertTrue(TOOL.is_file(), "B1812_MIXED_RECONSTRUCT_ENTRY")
        result = module().build_inventory(AXIOM.encode())
        row = rows(result)["D2"]
        expected = AXIOM[AXIOM.index("**D2"):AXIOM.index("**D3")]
        self.assertEqual(row["source"], expected, "B1812_MIXED_FULL_SOURCE")
        self.assertEqual("".join(part["text"] for part in row["mixed"]["parts"]), expected,
                         "B1812_MIXED_RECONSTRUCT_EXACT")
        self.assertEqual([part["role"] for part in row["mixed"]["parts"]], ["prefix", "K", "W"],
                         "B1812_MIXED_ROLES")

    def test_missing_contract_boundary_retains_text_and_rejects_split(self):
        self.assertTrue(TOOL.is_file(), "B1812_MISSING_CONTRACT_ENTRY")
        result = module().build_inventory(AXIOM.replace("固定木工模板契約（W）：", "未標作用域：").encode())
        self.assertFalse(result["structural_ok"], "B1812_MISSING_CONTRACT_REJECTED")
        self.assertIn("M_BOUNDARY", codes(result), "B1812_MISSING_CONTRACT_DIAGNOSTIC")
        self.assertIn("第二行具體約束。", rows(result)["D2"]["source"], "B1812_MISSING_CONTRACT_NO_LOSS")

    def test_missing_core_boundary_is_not_inferred_from_words(self):
        self.assertTrue(TOOL.is_file(), "B1812_MISSING_CORE_ENTRY")
        result = module().build_inventory(AXIOM.replace("核心契約（K）：", "只有幾何關鍵字：").encode())
        self.assertFalse(result["structural_ok"], "B1812_MISSING_CORE_REJECTED")
        self.assertIn("M_BOUNDARY", codes(result), "B1812_MISSING_CORE_DIAGNOSTIC")

    def test_explicit_geo198_assignments_and_bold_mixed_markers(self):
        self.assertTrue(TOOL.is_file(), "B1812_GEO198_ENTRY")
        source = AXIOM.replace("## 一、定義", "GEO-198 補資料與核對擴充的作用域：D51a 屬 H；I63a 屬 M，其責任分開。\n\n## 一、定義")
        source = source.replace("## 二、不變量", "**D51a 原始資料**：原文。\n\n**I63a 補資料（同條分層 M）**：\n\n**核心契約（K）**：精確值。\n\n**宿主及相容契約（H）**：確認來源。\n\n## 二、不變量")
        result = module().build_inventory(source.encode())
        self.assertTrue(result["ok"], "B1812_GEO198_READY")
        self.assertEqual(rows(result)["D51a"]["formal_scope"], "H", "B1812_GEO198_HOST")
        self.assertEqual(rows(result)["I63a"]["formal_scope"], "M", "B1812_GEO198_MIXED")
        self.assertEqual([x["role"] for x in rows(result)["I63a"]["mixed"]["parts"]], ["prefix", "K", "H"],
                         "B1812_GEO198_BOLD_PARTS")

    def test_candidate_drift_is_visible_and_cannot_replace_ssot(self):
        self.assertTrue(TOOL.is_file(), "B1812_CANDIDATE_DRIFT_ENTRY")
        candidate = {"schema": "geo261-clause-proposal/1", "status": "proposed-not-approved",
                     "clauses": [{"id": "D1", "scope": "W", "after": "被替換的舊文字"},
                                 {"id": "D99", "scope": "K", "after": "過時候選"}]}
        before = AXIOM.encode()
        result = module().build_inventory(before, encoded(candidate))
        self.assertEqual(rows(result)["D1"]["formal_scope"], "K", "B1812_CANDIDATE_NO_SCOPE_OVERRIDE")
        self.assertIn("整數毫米；不可略去此句。", rows(result)["D1"]["source"], "B1812_CANDIDATE_NO_TEXT_OVERRIDE")
        self.assertIn("D1", result["candidate_comparison"]["scope_changed"], "B1812_CANDIDATE_SCOPE_DRIFT")
        self.assertIn("D1", result["candidate_comparison"]["text_changed"], "B1812_CANDIDATE_TEXT_DRIFT")
        self.assertIn("D99", result["candidate_comparison"]["not_in_ssot"], "B1812_CANDIDATE_REMOVED")
        self.assertEqual(before, AXIOM.encode(), "B1812_CANDIDATE_INPUT_UNCHANGED")

    def test_crlf_is_the_only_newline_normalization(self):
        self.assertTrue(TOOL.is_file(), "B1812_CRLF_ENTRY")
        api = module()
        lf = api.build_inventory(AXIOM.encode())
        crlf = api.build_inventory(AXIOM.replace("\n", "\r\n").encode())
        self.assertEqual(lf["clauses"], crlf["clauses"], "B1812_CRLF_CLAUSE_EQUIVALENCE")
        self.assertEqual(lf["inputs"]["axiom"]["sha256_lf"], crlf["inputs"]["axiom"]["sha256_lf"],
                         "B1812_CRLF_NORMALIZED_SHA")
        self.assertNotEqual(lf["inputs"]["axiom"]["sha256_raw"], crlf["inputs"]["axiom"]["sha256_raw"],
                            "B1812_CRLF_RAW_SHA_DISTINCT")

    def test_unicode_offsets_preserve_all_codepoints(self):
        self.assertTrue(TOOL.is_file(), "B1812_UNICODE_ENTRY")
        row = rows(module().build_inventory(AXIOM.encode()))["D2"]
        for part in row["mixed"]["parts"]:
            self.assertEqual(row["source"][part["start"]:part["end"]], part["text"], "B1812_UNICODE_SLICE")
        self.assertIn("🧭", "".join(p["text"] for p in row["mixed"]["parts"]), "B1812_UNICODE_NOT_DROPPED")

    def test_markdown_has_table_and_expandable_complete_source(self):
        self.assertTrue(TOOL.is_file(), "B1812_MARKDOWN_ENTRY")
        api = module()
        report = api.build_inventory(AXIOM.encode())
        text = api.render_markdown(report)
        self.assertIn("| 條號 |", text, "B1812_MARKDOWN_TABLE")
        self.assertIn("<details>", text, "B1812_MARKDOWN_APPENDIX")
        self.assertIn(rows(report)["D2"]["source"], text, "B1812_MARKDOWN_COMPLETE_SOURCE")

    def test_cli_has_no_write_output_option(self):
        self.assertTrue(TOOL.is_file(), "B1812_NO_WRITE_OPTION_ENTRY")
        with tempfile.TemporaryDirectory(prefix="b1812-r15-") as directory:
            root = Path(directory)
            source, output = root / "source.md", root / "forbidden.json"
            source.write_bytes(AXIOM.encode())
            result = subprocess.run([sys.executable, "-B", str(TOOL), "--axiom", str(source),
                                     "--output", str(output)], capture_output=True, check=False)
            self.assertEqual(result.returncode, 2, "B1812_NO_WRITE_OPTION_REJECTED")
            self.assertFalse(output.exists(), "B1812_NO_WRITE_OPTION_NO_FILE")
            self.assertEqual(source.read_bytes(), AXIOM.encode(), "B1812_NO_WRITE_OPTION_SOURCE")

    def test_analysis_classification_is_separate_and_reason_is_preserved(self):
        self.assertTrue(TOOL.is_file(), "B1812_ANALYSIS_AUTHORITY_ENTRY")
        original = analysis(("D1", "木工", "K", "分析理由不等於正式責任。"))
        result = module().build_inventory(AXIOM.encode(), analysis_draft_bytes=original)
        row = rows(result)["D1"]
        self.assertEqual(row["formal_scope"], "K", "B1812_ANALYSIS_NO_RENAME")
        self.assertEqual(row["analysis"]["historical"]["classification"], "木工", "B1812_ANALYSIS_CLASS_PRESERVED")
        self.assertEqual(row["analysis"]["historical"]["reason"], "分析理由不等於正式責任。", "B1812_ANALYSIS_REASON_PRESERVED")
        self.assertEqual(result["inputs"]["analysis_draft"]["sha256_raw"], sha(original), "B1812_ANALYSIS_SOURCE_SHA")

    def test_duplicate_analysis_rows_are_rejected(self):
        self.assertTrue(TOOL.is_file(), "B1812_ANALYSIS_DUPLICATE_ENTRY")
        result = module().build_inventory(AXIOM.encode(), analysis_draft_bytes=analysis(
            ("D1", "核心", "K", "第一列"), ("D1", "木工", "K", "第二列")))
        self.assertFalse(result["structural_ok"], "B1812_ANALYSIS_DUPLICATE_REJECTED")
        self.assertIn("ANALYSIS_DUPLICATE", codes(result), "B1812_ANALYSIS_DUPLICATE_DIAGNOSTIC")

    def test_historical_analysis_unknown_ids_are_explicit(self):
        self.assertTrue(TOOL.is_file(), "B1812_ANALYSIS_UNKNOWN_ENTRY")
        result = module().build_inventory(AXIOM.encode(), analysis_draft_bytes=analysis(("D99", "核心", "K", "舊條")))
        self.assertIn("D99", result["analysis_comparison"]["not_in_ssot"], "B1812_ANALYSIS_UNKNOWN_REPORTED")
        self.assertNotIn("D99", rows(result), "B1812_ANALYSIS_UNKNOWN_NO_INVENTION")
        self.assertTrue(result["needs_review"], "B1812_ANALYSIS_UNKNOWN_REVIEW")

    def test_mixed_appendix_is_union_and_never_invents_semantic_parts(self):
        self.assertTrue(TOOL.is_file(), "B1812_MIXED_UNION_ENTRY")
        result = module().build_inventory(AXIOM.encode(), analysis_draft_bytes=analysis(("D4", "混合", "H", "含共同機制與具體適用約束。")))
        self.assertEqual(set(result["mixed_ids"]), {"D2", "D4"}, "B1812_MIXED_UNION_COMPLETE")
        row = rows(result)["D4"]
        self.assertEqual(row["formal_scope"], "H", "B1812_MIXED_UNION_SCOPE_UNCHANGED")
        self.assertEqual(row["mixed"]["status"], "needs-semantic-review", "B1812_MIXED_UNION_NO_GUESS")
        self.assertEqual(row["mixed"]["parts"], [], "B1812_MIXED_UNION_NO_FAKE_KW")
        self.assertIn("木工消費者另守原契約。", row["source"], "B1812_MIXED_UNION_FULL_SOURCE")

    def test_review_segments_cover_source_without_changing_scope(self):
        self.assertTrue(TOOL.is_file(), "B1812_REVIEW_SEGMENTS_ENTRY")
        api = module(); row = rows(api.build_inventory(AXIOM.encode()))["D4"]
        cut = row["source"].index("木工消費者")
        segments = [{"start": 0, "end": cut, "bucket": "共用宿主機制", "reason": "呈閱選段"},
                    {"start": cut, "end": len(row["source"]), "bucket": "具體適用契約", "reason": "呈閱選段"}]
        result = api.build_inventory(AXIOM.encode(), analysis_draft_bytes=analysis(("D4", "混合", "H", "待拆")),
                                     split_proposals_bytes=proposal(AXIOM, row, segments))
        updated = rows(result)["D4"]
        self.assertEqual(updated["formal_scope"], "H", "B1812_REVIEW_SEGMENTS_SCOPE")
        self.assertEqual("".join(x["text"] for x in updated["split_proposal"]["segments"]), row["source"],
                         "B1812_REVIEW_SEGMENTS_RECONSTRUCT")
        self.assertEqual(updated["split_proposal"]["status"], "proposed-not-adopted", "B1812_REVIEW_SEGMENTS_NOT_ADOPTED")

    def test_omitted_sentence_in_proposed_segments_is_rejected(self):
        self.assertTrue(TOOL.is_file(), "B1812_SEGMENT_GAP_ENTRY")
        api = module(); row = rows(api.build_inventory(AXIOM.encode()))["D4"]
        segments = [{"start": 0, "end": len(row["source"]) - 1, "bucket": "H", "reason": "故意漏字"}]
        result = api.build_inventory(AXIOM.encode(), split_proposals_bytes=proposal(AXIOM, row, segments))
        self.assertFalse(result["structural_ok"], "B1812_SEGMENT_GAP_REJECTED")
        self.assertIn("SPLIT_COVERAGE", codes(result), "B1812_SEGMENT_GAP_DIAGNOSTIC")

    def test_stale_segment_source_sha_is_rejected(self):
        self.assertTrue(TOOL.is_file(), "B1812_SEGMENT_STALE_ENTRY")
        api = module(); row = rows(api.build_inventory(AXIOM.encode()))["D4"]
        payload = json.loads(proposal(AXIOM, row, [{"start": 0, "end": len(row["source"]), "bucket": "H", "reason": "完整"}]))
        payload["clauses"][0]["source_sha256_lf"] = "0" * 64
        result = api.build_inventory(AXIOM.encode(), split_proposals_bytes=encoded(payload))
        self.assertFalse(result["structural_ok"], "B1812_SEGMENT_STALE_REJECTED")
        self.assertIn("SPLIT_SOURCE_SHA", codes(result), "B1812_SEGMENT_STALE_DIAGNOSTIC")

    def test_current_analysis_proposal_preserves_history_and_extends_union(self):
        self.assertTrue(TOOL.is_file(), "B1812_AMENDMENT_ENTRY")
        api = module(); row = rows(api.build_inventory(AXIOM.encode()))["D4"]
        result = api.build_inventory(AXIOM.encode(), analysis_draft_bytes=analysis(("D4", "宿主", "H", "歷史理由")),
                                     analysis_amendments_bytes=encoded(amendment(AXIOM, row)))
        updated = rows(result)["D4"]
        self.assertEqual(updated["analysis"]["historical"]["classification"], "宿主", "B1812_AMENDMENT_HISTORY")
        self.assertEqual(updated["analysis"]["proposed"]["classification"], "混合", "B1812_AMENDMENT_PROPOSED")
        self.assertEqual(updated["formal_scope"], "H", "B1812_AMENDMENT_FORMAL_UNCHANGED")
        self.assertIn("D4", result["mixed_ids"], "B1812_AMENDMENT_UNION")
        self.assertTrue(result["needs_review"], "B1812_AMENDMENT_REVIEW")

    def test_stale_analysis_proposal_cannot_override_current_rows(self):
        self.assertTrue(TOOL.is_file(), "B1812_AMENDMENT_STALE_ENTRY")
        api = module(); row = rows(api.build_inventory(AXIOM.encode()))["D4"]
        payload = amendment(AXIOM, row); payload["axiom_sha256_lf"] = "0" * 64
        result = api.build_inventory(AXIOM.encode(), analysis_draft_bytes=analysis(("D4", "宿主", "H", "歷史理由")),
                                     analysis_amendments_bytes=encoded(payload))
        self.assertFalse(result["structural_ok"], "B1812_AMENDMENT_STALE_REJECTED")
        self.assertIn("ANALYSIS_AMENDMENT_SOURCE_SHA", codes(result), "B1812_AMENDMENT_STALE_DIAGNOSTIC")
        self.assertEqual(rows(result)["D4"]["analysis"]["historical"]["classification"], "宿主", "B1812_AMENDMENT_STALE_HISTORY")

    def test_reverse_text_references_handle_chinese_slashes_without_range_invention(self):
        self.assertTrue(TOOL.is_file(), "B1812_REVERSE_REFERENCES_ENTRY")
        source = AXIOM.replace("整數毫米；不可略去此句。", "整數毫米，依D2/I1核對。")
        source = source.replace("保留原有模板輸入。", "D2 的具體策略。")
        source = source.replace("共同保存機制。", "共同保存機制，D1–D3 僅指明範圍端點。")
        source = source.replace("保存完整來源。", "依D2保存完整來源。")
        result = module().build_inventory(source.encode())
        self.assertEqual(rows(result)["D2"]["reverse_references"], ["D1", "D3", "R1"],
                         "B1812_REVERSE_EXACT_SET")
        self.assertFalse(result["reference_policy"]["range_expansion"], "B1812_REVERSE_NO_RANGE_EXPANSION")
        self.assertFalse(result["reference_policy"]["semantic_dependencies_complete"], "B1812_REVERSE_NOT_SEMANTIC_PROOF")

    def test_missing_entire_reverse_line_and_reduced_set_are_both_rejected(self):
        self.assertTrue(TOOL.is_file(), "B1812_REVERSE_RENDER_ENTRY")
        source = AXIOM.replace("整數毫米；不可略去此句。", "依D2核對。")
        source = source.replace("保留原有模板輸入。", "依D2保留。")
        api = module(); result = api.build_inventory(source.encode()); text = api.render_markdown(result)
        line = "反向文字引用（D2）：D1、D3。"
        self.assertIn(line, text, "B1812_REVERSE_RENDER_LINE")
        self.assertTrue(api.validate_rendered_markdown(result, text)["ok"], "B1812_REVERSE_RENDER_VALID")
        omitted = api.validate_rendered_markdown(result, text.replace(line + "\n", ""))
        self.assertFalse(omitted["ok"], "B1812_REVERSE_ENTIRE_LINE_REJECTED")
        self.assertIn("REVERSE_REFERENCE_MISSING", codes(omitted), "B1812_REVERSE_ENTIRE_LINE_DIAGNOSTIC")
        reduced = api.validate_rendered_markdown(result, text.replace(line, "反向文字引用（D2）：D1。"))
        self.assertFalse(reduced["ok"], "B1812_REVERSE_REDUCED_SET_REJECTED")
        self.assertIn("REVERSE_REFERENCE_SET", codes(reduced), "B1812_REVERSE_REDUCED_SET_DIAGNOSTIC")


if __name__ == "__main__":
    unittest.main()
