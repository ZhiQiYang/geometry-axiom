#!/usr/bin/env python3
"""Read-only R15 inventory. Inputs are read; reports are emitted to stdout.

Formal K/M/W/H assignments, historical analysis, and new review proposals are
separate facts. Only CRLF -> LF is normalized. Offsets count Unicode codepoints
within the complete normalized clause, including its trailing separators.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys


CID = r"[DIR](?:[0-9]+[a-z]?|⟨[A-Za-z][A-Za-z0-9_]*⟩)"
ID_RE = re.compile(r"^" + CID + r"$")
HEADER = re.compile(r"^(?:\*\*(" + CID + r")(?=\s|\*\*|：|:)"
                    r"|([IR][0-9]+[a-z]?)(?= )|([DIR]⟨[A-Za-z][A-Za-z0-9_]*⟩)(?= ))")
SCOPE_ROW = re.compile(r"^- \*\*([A-Z]) [^*\n]+\*\*：([^\n]+)。$")
IDS = re.compile(CID)
REFERENCE = re.compile(r"(?<![A-Za-z0-9_])(" + CID + r")(?![A-Za-z0-9_])")
MARKER = re.compile(r"^(?:\*\*)?(核心契約（K）|固定木工模板契約（W）|宿主及相容契約（H）)(?:\*\*)?：")
CLASSES = {"核心", "宿主", "木工", "混合"}
ANALYSIS_COLUMNS = ["條號", "分類", "公理自標", "理由", "程式落點", "不一致"]


def sha256(value):
    if isinstance(value, str):
        value = value.encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def visible_lines(text):
    """Expose line structure without treating fenced examples/comments as syntax."""
    fence, comment, offset = None, False, 0
    for number, line in enumerate(text.splitlines(keepends=True), 1):
        content = line.rstrip("\n")
        active = fence is None and not comment
        token = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", content)
        if fence is not None:
            active = False
            if token and token[1][0] == fence[0] and len(token[1]) >= fence[1] and not token[2].strip():
                fence = None
        elif token and not comment:
            active = False
            fence = (token[1][0], len(token[1]))
        elif comment:
            if "-->" in content:
                comment = False
        elif content.lstrip().startswith("<!--"):
            active = False
            comment = "-->" not in content
        yield number, offset, offset + len(line), content, active
        offset += len(line)


def extract_clauses(text):
    """Retain all original characters between a header and its next boundary."""
    starts, boundaries = [], []
    for number, start, _end, line, active in visible_lines(text):
        if not active:
            continue
        match = HEADER.match(line)
        if match:
            cid = next(value for value in match.groups() if value is not None)
            starts.append((cid, start, number))
            boundaries.append(start)
        if line.startswith("## "):
            boundaries.append(start)
    boundaries.append(len(text))
    result = []
    for cid, start, number in starts:
        end = min(value for value in boundaries if value > start)
        source = text[start:end]
        result.append({"id": cid, "start": start, "end": end, "line": number,
                       "source": source, "source_sha256_lf": sha256(source),
                       "formal_scope": None, "scope_evidence": [],
                       "analysis": {"historical": None, "proposed": None},
                       "mixed": None, "split_proposal": None, "semantic_review": None,
                       "reverse_references": []})
    return result


def _unique_json(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key: " + key)
            result[key] = value
        return result
    return json.loads(text, object_pairs_hook=unique)


def build_inventory(axiom_bytes, candidate_bytes=None, analysis_draft_bytes=None,
                    split_proposals_bytes=None, analysis_amendments_bytes=None,
                    semantic_reasons_bytes=None):
    report = {"schema": "geometry-r15-readonly-inventory/1", "structural_ok": True,
              "needs_review": False, "ok": False, "inputs": {}, "clauses": [],
              "diagnostics": [], "mixed_ids": [], "candidate_comparison": None,
              "analysis_comparison": None,
              "reference_policy": {"kind": "literal-clause-tokens", "range_expansion": False,
                                   "semantic_dependencies_complete": False},
              "normalization": "Only CRLF to LF; offsets are Unicode codepoints; trailing separators are retained.",
              "authority": "Formal SSOT scopes, historical analysis and unadopted proposals remain separate. No wording-frequency classification."}

    def diagnostic(code, detail, cid=None, structural=True):
        row = {"code": code, "detail": detail, "structural": structural}
        if cid is not None:
            row["id"] = cid
        report["diagnostics"].append(row)
        if structural:
            report["structural_ok"] = False
        report["needs_review"] = True

    def read(raw, name, json_input=False):
        if raw is None:
            return None
        if not isinstance(raw, bytes):
            diagnostic("INPUT_TYPE", name + " must be bytes")
            return None
        normalized = raw.replace(b"\r\n", b"\n")
        report["inputs"][name] = {"bytes": len(raw), "sha256_raw": sha256(raw), "sha256_lf": sha256(normalized)}
        try:
            text = normalized.decode("utf-8")
            if "\r" in text:
                diagnostic("INPUT_BARE_CR", name + " contains a bare carriage return")
            return _unique_json(text) if json_input else text
        except (UnicodeError, ValueError) as error:
            diagnostic("INPUT_DECODE", name + ": " + str(error))
            return None

    source = read(axiom_bytes, "axiom")
    if source is None:
        return report
    clauses = extract_clauses(source)
    report["clauses"] = clauses
    if not clauses:
        diagnostic("CLAUSE_NONE", "No formal clause headers found")
        return report
    counts = Counter(row["id"] for row in clauses)
    for cid, count in counts.items():
        if count != 1:
            diagnostic("CLAUSE_DUPLICATE", "Formal clause header occurs " + str(count) + " times", cid)
    by_id = {row["id"]: row for row in clauses}
    assignments = {}

    def assign(cid, scope, number, text):
        if scope not in {"K", "M", "W", "H"}:
            diagnostic("SCOPE_UNKNOWN", "Unknown formal scope " + scope, cid)
            return
        if cid in assignments:  # B1812_SCOPE_DUPLICATE_GUARD
            diagnostic("SCOPE_DUPLICATE", "Repeated formal scope assignment", cid)
            return
        assignments[cid] = (scope, {"line": number, "text": text})

    scope_labels = []
    for number, _start, _end, line, active in visible_lines(source[:clauses[0]["start"]]):
        if not active:
            continue
        match = SCOPE_ROW.match(line)
        if match:
            scope, payload = match.groups()
            scope_labels.append(scope)
            ids = IDS.findall(payload)
            if not ids or "、".join(ids) != payload:
                diagnostic("SCOPE_LIST_SYNTAX", "Scope list must contain only explicit clause IDs at line " + str(number))
            for cid in ids:
                assign(cid, scope, number, line)
        elif line.startswith("GEO-198 ") and "作用域：" in line:
            explicit = re.findall(r"(" + CID + r"(?:、" + CID + r")*) 屬 ([A-Z])", line)
            if not explicit:
                diagnostic("SCOPE_SUPPLEMENT", "The explicit GEO-198 assignment is unreadable")
            for ids, scope in explicit:
                for cid in ids.split("、"):
                    assign(cid, scope, number, line)
    if Counter(scope_labels) != Counter({"K": 1, "M": 1, "W": 1, "H": 1}):
        diagnostic("SCOPE_TABLE", "Exactly one K/M/W/H formal table row is required")
    for cid, (scope, evidence) in assignments.items():
        if cid not in by_id:
            diagnostic("SCOPE_UNKNOWN_ID", "Formal scope refers to an absent clause", cid)
        else:
            by_id[cid]["formal_scope"] = scope
            by_id[cid]["scope_evidence"].append(evidence)
    for row in clauses:
        if row["formal_scope"] is None:
            diagnostic("SCOPE_UNASSIGNED", "未確認：目前正式來源沒有明列此條作用域；未用歷史候選或詞頻補值。", row["id"], False)

    # Text references are an explicit weak index, not semantic dependency proof.
    for origin in clauses:
        references = set()
        for _n, _s, _e, line, active in visible_lines(origin["source"]):
            if active:
                references.update(REFERENCE.findall(line))
        for cid in references - {origin["id"]}:
            if cid in by_id and origin["id"] not in by_id[cid]["reverse_references"]:
                by_id[cid]["reverse_references"].append(origin["id"])

    candidate = read(candidate_bytes, "candidate", True)
    if candidate is not None:
        comparison = {"role": "historical-comparison-only", "count": 0, "missing_in_candidate": [],
                      "not_in_ssot": [], "scope_changed": [], "text_changed": [], "separator_only": []}
        report["candidate_comparison"] = comparison
        if not isinstance(candidate, dict) or candidate.get("schema") != "geo261-clause-proposal/1" or not isinstance(candidate.get("clauses"), list):
            diagnostic("CANDIDATE_SCHEMA", "Expected historical geo261-clause-proposal/1")
        else:
            seen = set()
            for old in candidate["clauses"]:
                if not isinstance(old, dict) or not isinstance(old.get("id"), str) or not ID_RE.fullmatch(old["id"]) or old.get("scope") not in {"K", "M", "W", "H"} or not isinstance(old.get("after"), str):
                    diagnostic("CANDIDATE_ROW", "Invalid historical candidate row")
                    continue
                cid = old["id"]
                if cid in seen:
                    diagnostic("CANDIDATE_DUPLICATE", "Repeated historical candidate row", cid)
                    continue
                seen.add(cid)
                if cid not in by_id:
                    comparison["not_in_ssot"].append(cid)
                    continue
                current = by_id[cid]
                if current["formal_scope"] is not None and current["formal_scope"] != old["scope"]:
                    comparison["scope_changed"].append(cid)
                old_text = old["after"].replace("\r\n", "\n")
                if current["source"].rstrip("\n") != old_text.rstrip("\n"):
                    comparison["text_changed"].append(cid)
                elif current["source"] != old_text:
                    comparison["separator_only"].append(cid)
            comparison["count"] = len(seen)
            comparison["missing_in_candidate"] = [row["id"] for row in clauses if row["id"] not in seen]
            if any(comparison[key] for key in ("missing_in_candidate", "not_in_ssot", "scope_changed", "text_changed")):
                report["needs_review"] = True

    draft = read(analysis_draft_bytes, "analysis_draft")
    if draft is not None:
        old_analysis, in_table = {}, False
        for line in draft.splitlines():
            if not line.startswith("|"):
                if in_table:
                    in_table = False
                continue
            cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]]
            if cells == ANALYSIS_COLUMNS:
                in_table = True
                continue
            if not in_table or all(re.fullmatch(r":?-+:?", cell or " ") for cell in cells):
                continue
            if len(cells) != 6 or not ID_RE.fullmatch(cells[0]) or cells[1] not in CLASSES:
                diagnostic("ANALYSIS_ROW", "Invalid six-column historical analysis row")
                continue
            cid, classification, declared_scope, reason, locations, mismatch = cells
            if cid in old_analysis:
                diagnostic("ANALYSIS_DUPLICATE", "Repeated historical analysis row", cid)
                continue
            old_analysis[cid] = {"classification": classification, "declared_scope": declared_scope,
                                "reason": reason, "locations": locations, "mismatch": mismatch,
                                "status": "historical-analysis", "original_row": line}
        if not old_analysis:
            diagnostic("ANALYSIS_TABLE_MISSING", "The historical six-column classification table was not found")
        for cid, value in old_analysis.items():
            if cid in by_id:
                by_id[cid]["analysis"]["historical"] = value
        report["analysis_comparison"] = {"historical_count": len(old_analysis),
            "not_in_ssot": [cid for cid in old_analysis if cid not in by_id],
            "not_in_historical_analysis": [row["id"] for row in clauses if row["id"] not in old_analysis],
            "formal_scopes_are_not_analysis_classes": True}
        if report["analysis_comparison"]["not_in_ssot"] or report["analysis_comparison"]["not_in_historical_analysis"]:
            report["needs_review"] = True

    amendments = read(analysis_amendments_bytes, "analysis_amendments", True)
    if amendments is not None:
        if not isinstance(amendments, dict) or amendments.get("schema") != "geometry-r15-analysis-amendments/1" or not isinstance(amendments.get("entries"), list):
            diagnostic("ANALYSIS_AMENDMENT_SCHEMA", "Invalid current-analysis proposal envelope")
        elif amendments.get("axiom_sha256_lf") != sha256(source):  # B1812_AMENDMENT_SOURCE_GUARD
            diagnostic("ANALYSIS_AMENDMENT_SOURCE_SHA", "Current-analysis proposal belongs to another full source")
        else:
            seen = set()
            for entry in amendments["entries"]:
                if not isinstance(entry, dict) or entry.get("id") not in by_id or entry.get("classification") not in CLASSES or not isinstance(entry.get("reason"), str) or not entry["reason"].strip() or entry.get("status") != "proposed-current-analysis":
                    diagnostic("ANALYSIS_AMENDMENT_ROW", "Invalid current-analysis proposal row")
                    continue
                cid = entry["id"]
                if cid in seen:
                    diagnostic("ANALYSIS_AMENDMENT_DUPLICATE", "Repeated current-analysis proposal", cid)
                    continue
                seen.add(cid)
                if entry.get("source_sha256_lf") != by_id[cid]["source_sha256_lf"]:
                    diagnostic("ANALYSIS_AMENDMENT_SOURCE_SHA", "Current-analysis proposal belongs to another clause", cid)
                    continue
                by_id[cid]["analysis"]["proposed"] = dict(entry)
                report["needs_review"] = True

    for row in clauses:
        effective_analysis = row["analysis"]["proposed"] or row["analysis"]["historical"]
        is_mixed = row["formal_scope"] == "M" or bool(effective_analysis and effective_analysis["classification"] == "混合")
        if not is_mixed:
            continue
        report["mixed_ids"].append(row["id"])
        if row["formal_scope"] != "M":
            row["mixed"] = {"status": "needs-semantic-review", "parts": []}
            report["needs_review"] = True
            continue
        markers = []
        for _n, start, _end, line, active in visible_lines(row["source"]):
            match = MARKER.match(line) if active else None
            if match:
                markers.append((start, re.search(r"（([KWH])）", match[1])[1]))
        if len(markers) < 2 or markers[0][1] != "K" or sum(role == "K" for _, role in markers) != 1 or any(role not in {"W", "H"} for _, role in markers[1:]):
            diagnostic("M_BOUNDARY", "Formal M requires one explicit K block followed by explicit W/H blocks", row["id"])
            row["mixed"] = {"status": "missing-explicit-boundary", "parts": []}
            continue
        boundaries = [(0, "prefix")] + markers + [(len(row["source"]), None)]
        parts = [{"role": role, "start": start, "end": boundaries[index + 1][0],
                  "text": row["source"][start:boundaries[index + 1][0]]}
                 for index, (start, role) in enumerate(boundaries[:-1])]
        row["mixed"] = {"status": "split-explicit", "parts": parts}

    splits = read(split_proposals_bytes, "split_proposals", True)
    if splits is not None:
        if not isinstance(splits, dict) or splits.get("schema") != "geometry-r15-splits/1" or not isinstance(splits.get("clauses"), list):
            diagnostic("SPLIT_SCHEMA", "Invalid review-segment envelope")
        elif splits.get("axiom_sha256_lf") != sha256(source):
            diagnostic("SPLIT_SOURCE_SHA", "Review segments belong to another complete source")
        else:
            seen = set()
            for item in splits["clauses"]:
                if not isinstance(item, dict) or item.get("id") not in by_id or not isinstance(item.get("segments"), list):
                    diagnostic("SPLIT_ROW", "Invalid review-segment row")
                    continue
                cid = item["id"]
                if cid in seen:
                    diagnostic("SPLIT_DUPLICATE", "Repeated review-segment row", cid)
                    continue
                seen.add(cid)
                row = by_id[cid]
                if item.get("source_sha256_lf") != row["source_sha256_lf"]:  # B1812_SPLIT_SOURCE_GUARD
                    diagnostic("SPLIT_SOURCE_SHA", "Review segments belong to another clause", cid)
                    continue
                cursor, segments, valid = 0, [], True
                for segment in item["segments"]:
                    if not isinstance(segment, dict) or type(segment.get("start")) is not int or type(segment.get("end")) is not int or not isinstance(segment.get("bucket"), str) or not segment["bucket"].strip() or not isinstance(segment.get("reason"), str):
                        valid = False
                        break
                    start, end = segment["start"], segment["end"]
                    if start != cursor or not start < end <= len(row["source"]):  # B1812_SEGMENT_ORDER_GUARD
                        valid = False
                        break
                    value = dict(segment, text=row["source"][start:end])
                    segments.append(value)
                    cursor = end
                if not valid or cursor != len(row["source"]):  # B1812_SEGMENT_COVERAGE_GUARD
                    diagnostic("SPLIT_COVERAGE", "Review segments must cover every codepoint exactly once in order", cid)
                    continue
                row["split_proposal"] = {"status": "proposed-not-adopted", "segments": segments}
                report["needs_review"] = True

    semantic = read(semantic_reasons_bytes, "semantic_reasons", True)
    if semantic is not None:
        if not isinstance(semantic, dict) or semantic.get("schema") != "geometry-r15-semantic-review/1" or not isinstance(semantic.get("clauses"), list):
            diagnostic("SEMANTIC_SCHEMA", "Invalid semantic review envelope")
        elif semantic.get("axiom_sha256_lf") != sha256(source):  # B1812_SEMANTIC_SOURCE_GUARD
            diagnostic("SEMANTIC_SOURCE_SHA", "Semantic review belongs to another complete source")
        else:
            seen = set()
            for item in semantic["clauses"]:
                if not isinstance(item, dict) or item.get("id") not in by_id:
                    diagnostic("SEMANTIC_ROW", "Semantic review refers to an absent clause")
                    continue
                cid = item["id"]
                if cid in seen:
                    diagnostic("SEMANTIC_DUPLICATE", "Repeated semantic review row", cid)
                    continue
                seen.add(cid)
                row = by_id[cid]
                if item.get("source_sha256_lf") != row["source_sha256_lf"]:
                    diagnostic("SEMANTIC_SOURCE_SHA", "Semantic review belongs to another clause", cid)
                    continue
                if any(not isinstance(item.get(key), str) or not item[key].strip() for key in ("reason", "risk", "verbatim_anchor", "cross_segment_rule")) or item["verbatim_anchor"] not in row["source"]:
                    diagnostic("SEMANTIC_ANCHOR", "Semantic review needs reasons, risks and an exact source anchor", cid)
                    continue
                row["semantic_review"] = dict(item, status="proposed-not-adopted")
                report["needs_review"] = True
            missing = [cid for cid in report["mixed_ids"] if cid not in seen]
            for cid in missing:
                diagnostic("SEMANTIC_MISSING", "Mixed-clause semantic review is absent", cid)

    report["counts"] = {"clauses": len(clauses), "unique_clauses": len(by_id),
        "formal_scopes": dict(Counter(row["formal_scope"] or "unassigned" for row in clauses)),
        "mixed_union": len(report["mixed_ids"]),
        "historical_analysis": dict(Counter(row["analysis"]["historical"]["classification"] for row in clauses if row["analysis"]["historical"])),
        "current_analysis": dict(Counter((row["analysis"]["proposed"] or row["analysis"]["historical"])["classification"] for row in clauses if row["analysis"]["proposed"] or row["analysis"]["historical"]))}
    report["ok"] = report["structural_ok"] and not report["needs_review"]
    return report


def _cell(value):
    return str(value).replace("\\", "\\\\").replace("|", "\\|").replace("\n", "<br>")


def _fenced(text):
    longest = max((len(value) for value in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return fence + "text\n" + text + ("" if text.endswith("\n") else "\n") + fence + "\n"


def render_markdown(report):
    lines = ["# R15 唯讀逐條盤點", "", "正式作用域、歷史分析分類與新呈閱推論分欄；所有選段均未改寫或採納公理。", "",
             "結構有效：" + str(report["structural_ok"]).lower() + "；需審閱：" + str(report["needs_review"]).lower() + "。", "",
             "反向引用只索引條文內明寫的條號，包含中文緊鄰及斜線連寫；範圍只記端點，不展開中間條號，也不等於完整語意依賴。", "",
             "## 輸入來源", "", "| 輸入 | 原始 SHA-256 | LF SHA-256 |", "| --- | --- | --- |"]
    for name, item in report["inputs"].items():
        lines.append("| " + name + " | " + item["sha256_raw"] + " | " + item["sha256_lf"] + " |")
    lines += ["", "## 完整條文分類表", "", "| 條號 | 正式作用域 | 歷史分析 | 當下分析提案 | 理由 |",
              "| --- | --- | --- | --- | --- |"]
    for row in report["clauses"]:
        historical, proposed = row["analysis"]["historical"], row["analysis"]["proposed"]
        reasons = []
        if historical:
            reasons.append("歷史：" + historical["reason"])
        if proposed:
            reasons.append("呈閱：" + proposed["reason"])
        lines.append("| " + " | ".join(_cell(value) for value in (row["id"], row["formal_scope"] or "未確認",
            historical["classification"] if historical else "未列", proposed["classification"] + "（推論，未採納）" if proposed else "—",
            "\n".join(reasons) or "正式作用域見 SSOT；無另行分析分類。")) + " |")
    lines += ["", "## 差異與待確認", ""]
    for diagnostic in report["diagnostics"]:
        lines.append("- " + diagnostic["code"] + " " + diagnostic.get("id", "") + "：" + diagnostic["detail"])
    for name in ("candidate_comparison", "analysis_comparison"):
        if report[name] is not None:
            lines += ["", "### " + name, "", _fenced(json.dumps(report[name], ensure_ascii=False, indent=2))]
    lines += ["", "## 混合條文完整呈閱附錄", "",
              "聯集包含正式 M 與有效當下分析的混合條文；有新提案時使用新提案分類，否則沿用歷史分析分類，歷史欄仍完整保留。沒有 K/W 明示分界的條文保留原作用域，另列待語意審閱。", ""]
    for row in report["clauses"]:
        if row["id"] not in report["mixed_ids"]:
            continue
        lines += ["<details>", "<summary>" + row["id"] + "：正式 " + (row["formal_scope"] or "未確認") + "</summary>", "",
                  "條文 LF SHA-256：`" + row["source_sha256_lf"] + "`。", "",
                  "反向文字引用（" + row["id"] + "）：" + ("、".join(row["reverse_references"]) or "無") + "。", "",
                  "### 完整來源前文", "", _fenced(row["source"]), "### 既有明示分段", ""]
        if row["mixed"]["parts"]:
            for part in row["mixed"]["parts"]:
                lines += ["#### " + part["role"] + "", "", _fenced(part["text"])]
        else:
            lines += ["needs-semantic-review：來源未提供可機械搬移的 K/W/H 分界；未自行補造。", ""]
        if row["semantic_review"]:
            semantic = row["semantic_review"]
            lines += ["### 拆分理由與未採納語意風險", "", "理由：" + semantic["reason"], "",
                      "風險：" + semantic["risk"], "", "跨段約束：" + semantic["cross_segment_rule"], "",
                      "原文錨點：", "", _fenced(semantic["verbatim_anchor"])]
        if row["split_proposal"] and row["formal_scope"] != "M":
            lines += ["### 呈閱選段提案（未採納）", ""]
            indexed = list(enumerate(row["split_proposal"]["segments"], 1))
            shared = [(index, part) for index, part in indexed if part["bucket"] == "shared"]
            if shared:
                lines += ["#### 標頭與共用前文", ""]
                for index, part in shared:
                    lines += ["原段序 " + str(index) + "；來源範圍 [" + str(part["start"]) + ", " + str(part["end"]) + ")。", "",
                              part["reason"], "", _fenced(part["text"])]
            buckets = list(dict.fromkeys(part["bucket"] for _, part in indexed if part["bucket"] != "shared"))
            for bucket in buckets:
                lines += ["#### 閱讀區：" + bucket, ""]
                for index, part in indexed:
                    if part["bucket"] == bucket:
                        lines += ["原段序 " + str(index) + "；來源範圍 [" + str(part["start"]) + ", " + str(part["end"]) + ")。", "",
                                  part["reason"], "", _fenced(part["text"])]
        lines += ["</details>", ""]
    return "\n".join(lines) + "\n"


def validate_rendered_markdown(report, text):
    diagnostics, found = [], {}
    pattern = re.compile(r"^反向文字引用（(" + CID + r")）：(.*)。$")
    for _n, _s, _e, line, active in visible_lines(text):
        match = pattern.match(line) if active else None
        if match:
            found.setdefault(match[1], []).append(match[2])
    by_id = {row["id"]: row for row in report["clauses"]}
    for cid in report["mixed_ids"]:
        lines = found.get(cid, [])
        if len(lines) != 1:  # B1812_REVERSE_PRESENCE_GUARD
            diagnostics.append({"code": "REVERSE_REFERENCE_MISSING", "id": cid, "detail": "Every mixed clause needs exactly one complete reverse-reference line"})
            continue
        actual = [] if lines[0] == "無" else lines[0].split("、")
        expected = by_id[cid]["reverse_references"]
        if len(actual) != len(set(actual)) or set(actual) != set(expected):  # B1812_REVERSE_SET_GUARD
            diagnostics.append({"code": "REVERSE_REFERENCE_SET", "id": cid, "detail": "Reverse-reference set differs from all explicit source tokens"})
    for cid in found:
        if cid not in report["mixed_ids"]:
            diagnostics.append({"code": "REVERSE_REFERENCE_UNEXPECTED", "id": cid, "detail": "Unexpected reverse-reference line"})
    return {"ok": not diagnostics, "diagnostics": diagnostics}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--axiom", type=Path, required=True)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--analysis-draft", type=Path)
    parser.add_argument("--analysis-amendments", type=Path)
    parser.add_argument("--split-proposals", type=Path)
    parser.add_argument("--semantic-reasons", type=Path)
    parser.add_argument("--check-markdown", type=Path)
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args(argv)
    try:
        optional = {name + "_bytes": getattr(args, name).read_bytes() if getattr(args, name) else None
                    for name in ("candidate", "analysis_draft", "split_proposals", "analysis_amendments", "semantic_reasons")}
        report = build_inventory(args.axiom.read_bytes(), **optional)
        if args.check_markdown:
            checked = validate_rendered_markdown(report, args.check_markdown.read_bytes().decode("utf-8"))
            report["render_check"] = checked
            if not checked["ok"]:
                report["structural_ok"] = report["ok"] = False
                report["needs_review"] = True
                report["diagnostics"].extend(checked["diagnostics"])
        output = json.dumps(report, ensure_ascii=False, indent=2) + "\n" if args.format == "json" else render_markdown(report)
        sys.stdout.write(output)
        return 0 if report["ok"] else 1
    except (OSError, UnicodeError) as error:
        sys.stderr.write("R15_INPUT_READ: " + str(error) + "\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
