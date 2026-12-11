#!/usr/bin/env python3
"""Z4: reproducible refusal-site inventory; static evidence, never a runtime proof.

Python uses ast; C/JS use a comment/string aware lexer and balanced delimiters.
Known emitters, exception sites and literal failure responses are inventoried.
Unknown error-like calls, silent failure returns, catches and template expressions
remain explicit candidates. No call graph, UI reachability or transaction property
is inferred from a function's name. All output files are generated outside the repo.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import time

SCHEMA = "geometry-refusal-inventory/1"
SOURCE_EXTENSIONS = {".c", ".h", ".inc", ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".html"}
ROOTS = ("geometry-core/", "geometry-app/", "geometry-templates/", "geometry-web/", "geometry-guide/")
MANIFEST = "geometry-core/domain-decoupling/product-architecture.d/"
SELF = "tests/diagnostics/z4_refusal_inventory.py"
CLAUSE = re.compile(r"(?<![A-Za-z0-9_])(?:D|I|R)\d+[a-z]?(?![A-Za-z0-9_])")
CODE = re.compile(r"^(?:[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+|[DIR]\d+[a-z]?|[A-Z]{2,})$")
ERROR_NAME = re.compile(r"(?:^|_)(?:fail(?:ed|ure)?|errors?|reject(?:ed|ion)?|invalid|diagnostics?|issues?)(?:_|$)|(?:Error|Failure|Reject|Invalid|Diagnostic|Issue)$",re.I)
NOT_EMITTER = {"ferror", "scene_last_error", "get_error", "errorCode", "errorText", "friendlyError", "explainFailure", "error_codes", "parameter_exact_status", "invalidStore", "ringGeometryError", "foreignSessionError", "grid_rules_scene_integrity_error"}
# Parameter positions are observations of existing API signatures, not a claim
# that every call is user visible. Others remain candidates rather than guessed.
SINKS = {
    "scene_error": (None, 2), "set_revalidate_error": (None, 0),
    "eng_bridge_error": (0, 1), "pf_ui_error": (2, 3),
    "eng_fail": (None, 0), "parameter_fail": (None, 0),
    "boundary_pair_fail": (1, 3), "identity_fail": (None, 0),
    "geo_json_error": (None, 1), "send_error": (0, 1),
    "wood_eng_fail": (None, 1), "wood_fs_error": (None, 1),
    "wood_fs_capacity_error": (None, 1), "wood_flat_fail": (1, 2),
    "wood_r45_error": (None, 2), "pf6_fail": (None, 1),
    "geo_parameter_error": (1, None), "geo_enclosure_fail": (1, None),
    "grid_card_fail": (None, 0), "reference_issue": (1, 3),
}
VISIBLE = {"toast", "alert", "gdi_set_status"}
ERROR_DISPLAY = {"showError"}
STATUS = {"setStatus", "status", "warn", "console.error", "console.warn"}
CONTROL = {"if", "for", "while", "switch", "catch", "with", "sizeof", "typeof"}
LIMITATIONS = [
    "靜態出口是原始碼位置，不代表可從 App 到達；不可用本表宣稱所有動態拒絕路徑已測。",
    "零寫入、歷史位元組、確認結果與 UI 可恢復性全需實際觸發；本掃描器一律標未確認。",
    "C/JS 沒有執行前處理器、型別解析或完整語法樹；條件編譯兩邊、未呼叫函式也可能列入。",
    "C/JS 正規表示式採詞法啟發式；template 插值、巨集、函式指標與動態呼叫另列候選，未證明語意完備。",
    "Python AST 能定位 raise、明示 failure dict 與呼叫，無法解析動態生成程式或所有間接回傳。",
    "語法範圍為 C/header/include、Python、JS/TS 與 HTML 內的 JS；PowerShell/batch/shell 啟動腳本只列未解析檔，須另補操作路徑稽核。",
    "return false/0/NULL/-1/None、空 catch 與 error-like wrapper 是待分類候選，可能只是查詢未命中或狀態值。",
    "字面訊息是輸出來源而非最終 DOM；動態變數、中文轉譯與傳播關係須核對 consumer，不能由中文比例推定使用者實見。",
    "toast/alert/status 可能顯示成功；僅列候選。repair_hint_literal 只是文字關鍵詞，不證明修復指引完整或正確。",
    "同碼不同文字只列待核對群組；同碼可能有不同合法原因，不直接判為互相矛盾。",
    "codes 是符合編碼樣式的字面 token；code_expression 只在已讀簽名或明示 code 參數時對位，兩者都不是跨層求值後的碼全集。",
    "SSOT 關聯僅收錄出口原文中明示且確實存在的條號；不以 R386 開頭誤認公理 R386。",
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compact(text, size=480):
    value = " ".join(text.split())
    return value if len(value) <= size else value[:size] + "…"


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    start: int
    end: int
    line: int


def decode_string(raw):
    """Decode common source escapes without corrupting non-ASCII characters."""
    body = raw[1:-1]
    def subst(match):
        escape = match.group(0)
        simple = {r"\n": "\n", r"\r": "\r", r"\t": "\t", r"\b": "\b", r"\f": "\f", r"\v": "\v", r"\0": "\0"}
        if escape in simple:
            return simple[escape]
        if escape[1] in "xuU":
            try:
                return chr(int(escape[2:], 16))
            except (ValueError, OverflowError):
                return escape
        return escape[1:]
    return re.sub(r"\\(?:[xuU][0-9a-fA-F]{2,8}|\r?\n|.)", subst, body)


def lex(source, javascript=False):
    """Return tokens and explicit lexical gaps; comments never become calls."""
    tokens, gaps = [], []
    i, line, size = 0, 1, len(source)
    while i < size:
        ch = source[i]
        if ch.isspace():
            line += ch == "\n"
            i += 1
            continue
        start, start_line = i, line
        if source.startswith("//", i):
            end = source.find("\n", i + 2)
            i = size if end < 0 else end
            continue
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            if end < 0:
                gaps.append({"line": line, "kind": "unterminated-comment"})
                end = size - 2
            i = end + 2
            line += source[start:i].count("\n")
            continue
        if ch in "\"'`":
            quote = ch
            i += 1
            while i < size:
                if source[i] == "\\":
                    i += 2
                elif source[i] == quote:
                    i += 1
                    break
                else:
                    i += 1
            raw = source[start:i]
            line += raw.count("\n")
            if not raw.endswith(quote) or len(raw) == 1:
                gaps.append({"line": start_line, "kind": "unterminated-string"})
            kind = "template" if quote == "`" else "string"
            if quote == "`" and "${" in raw:
                gaps.append({"line": start_line, "kind": "template-interpolation", "source": compact(raw)})
            tokens.append(Token(kind, decode_string(raw), start, i, start_line))
            continue
        previous = tokens[-1].value if tokens else None
        if javascript and ch == "/" and previous in {None, "(", "=", ":", ",", "return", "!", "&&", "||", "[", "=>", "?"}:
            i += 1
            in_class = False
            while i < size:
                if source[i] == "\\":
                    i += 2
                    continue
                if source[i] == "[":
                    in_class = True
                elif source[i] == "]":
                    in_class = False
                elif source[i] == "/" and not in_class:
                    i += 1
                    while i < size and source[i].isalpha():
                        i += 1
                    break
                elif source[i] == "\n":
                    gaps.append({"line": start_line, "kind": "ambiguous-regex"})
                    break
                i += 1
            tokens.append(Token("regex", source[start:i], start, i, start_line))
            continue
        match = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*|\d+(?:\.\d+)?").match(source, i)
        if match:
            value = match.group(0)
            i += len(value)
            tokens.append(Token("name" if not value[0].isdigit() else "number", value, start, i, line))
            continue
        value = next((v for v in ("===", "!==", "=>", "->", "&&", "||", "==", "!=", "<=", ">=", "++", "--", "+=", "-=") if source.startswith(v, i)), ch)
        i += len(value)
        tokens.append(Token("punct", value, start, i, line))
    return tokens, gaps


def balance(tokens):
    pairs, stack, gaps = {}, [], []
    close = {")": "(", "]": "[", "}": "{"}
    for i, token in enumerate(tokens):
        if token.kind != "punct":
            continue
        if token.value in "([{":
            stack.append(i)
        elif token.value in close:
            if stack and tokens[stack[-1]].value == close[token.value]:
                start = stack.pop()
                pairs[start] = i
                pairs[i] = start
            else:
                gaps.append({"line": token.line, "kind": "unbalanced-delimiter", "token": token.value})
    for i in stack:
        gaps.append({"line": tokens[i].line, "kind": "unclosed-delimiter", "token": tokens[i].value})
    return pairs, gaps


def arguments(tokens, opening, closing, pairs):
    result, start, i = [], opening + 1, opening + 1
    while i < closing:
        if tokens[i].value in {"(", "[", "{"} and i in pairs:
            i = pairs[i] + 1
            continue
        if tokens[i].value == ",":
            result.append(tokens[start:i])
            start = i + 1
        i += 1
    if start < closing:
        result.append(tokens[start:closing])
    return result


def token_source(source, tokens):
    return source[tokens[0].start:tokens[-1].end] if tokens else ""


def functions(tokens, pairs):
    found, declarations = [], set()
    for i, t in enumerate(tokens[:-1]):
        if t.kind != "name" or t.value in CONTROL or tokens[i + 1].value != "(" or i + 1 not in pairs:
            continue
        end = pairs[i + 1]
        if end + 1 < len(tokens) and tokens[end + 1].value == "{" and end + 1 in pairs:
            # A call followed by a block is not legal C/JS, except control words
            # already excluded. This also recognizes JS object/class methods.
            found.append((tokens[end + 1].start, tokens[pairs[end + 1]].end, t.value))
            declarations.add(i)
        elif end + 2 < len(tokens) and tokens[end + 1].value == "=>" and tokens[end + 2].value == "{" and end + 2 in pairs:
            found.append((tokens[end + 2].start, tokens[pairs[end + 2]].end, t.value))
        elif end + 1 < len(tokens) and tokens[end + 1].value == ";":
            start = i - 1
            while start >= 0 and tokens[start].value not in {";", "{", "}"}:
                start -= 1
            prefix = tokens[start+1:i]
            # C forward declarations are not calls. Require an explicit type
            # lead, and reject expressions/assignments rather than guessing.
            if prefix and prefix[0].value in {"static","extern","inline","bool","void","int","char","unsigned","const","size_t"} and not any(x.value in {"=","return","(",")",","} for x in prefix):
                declarations.add(i)
    # const fn = (...) => {...}, or const fn = arg => {...}
    for i in range(2, len(tokens) - 1):
        if tokens[i].value != "=>" or tokens[i + 1].value != "{" or i + 1 not in pairs:
            continue
        left = pairs.get(i - 1, i - 1)
        if left >= 2 and tokens[left - 1].value == "=" and tokens[left - 2].kind == "name":
            found.append((tokens[i + 1].start, tokens[pairs[i + 1]].end, tokens[left - 2].value))
    return found, declarations


def containing_function(ranges, pos):
    covered = [(end - start, name) for start, end, name in ranges if start <= pos < end]
    return min(covered)[1] if covered else "<module>"


def literal_values(tokens):
    values, joined, active = [], "", False
    for token in tokens:
        if token.kind in {"string", "template"}:
            joined += token.value
            active = True
        elif active:
            values.append(joined)
            joined, active = "", False
    if active:
        values.append(joined)
    return values


@lru_cache(maxsize=4)
def source_lines(source):
    return source.splitlines()


def raw_context(source, line):
    lines = source_lines(source)
    first, last = max(1, line - 2), min(len(lines), line + 1)
    return {"first_line": first, "last_line": last, "source": "\n".join(lines[first-1:last])[:1600], "semantic_guard": "未確認；僅為出口附近原文"}


def base_row(path, line, function, emitter, kind, snippet, literals, code_expression="", message_expression="", clauses=None):
    codes = []
    for value in literals:
        if CODE.fullmatch(value):
            codes.append(value)
        codes.extend(re.findall(r'["\']code["\']\s*:\s*["\']([A-Z][A-Z0-9_]+)["\']', value))
    # Only actual literal references are linked; surrounding comments/guards do
    # not automatically establish a normative relationship.
    explicit = sorted(set(CLAUSE.findall("\n".join(literals))))
    return {
        "path": path, "line": line, "function": function, "emitter": emitter,
        "kind": kind, "source": compact(snippet, 900),
        "codes": sorted(set(codes)), "code_expression": compact(code_expression) or "未確認／動態或未定義獨立碼",
        "message_literals": literals, "message_expression": compact(message_expression) or "未確認／動態或無字面訊息",
        "ssot": [{"clause": c, "status": "原始碼明示；語意對應仍待核對" if clauses is None or c in clauses else "原始碼有此條號；現行 SSOT 查無同名條目"} for c in explicit],
        "visibility": "未確認；須追 consumer 與實際 App 路徑",
        "user_visible_text": "未確認；message_literals 僅是原始碼文字",
        "zero_write": "未確認；須逐案比較正式場景、修訂號、配號與歷史",
        "recoverability": "未確認；須實際拒絕後繼續操作或取消",
        "runtime_test": "未確認；靜態盤點不等於逐出口觸發",
    }


def scan_c_like(path, source, clauses=None):
    javascript = PurePosixPath(path).suffix in {".js", ".mjs", ".cjs", ".ts", ".tsx", ".html"}
    tokens, gaps = lex(source, javascript)
    pairs, more = balance(tokens)
    gaps.extend(more)
    ranges, declarations = functions(tokens, pairs)
    throwing_wrappers={name for start,end,name in ranges if ERROR_NAME.search(name) and any(t.value=="throw" and t.kind=="name" and start<t.start<end for t in tokens)} if javascript else set()
    wrapper_code_arguments={}
    for i in declarations:
        if tokens[i].value not in throwing_wrappers or i+1 not in pairs:
            continue
        params=arguments(tokens,i+1,pairs[i+1],pairs)
        indexes=[k for k,param in enumerate(params) if len(param)==1 and param[0].value=="code"]
        if indexes:
            wrapper_code_arguments[tokens[i].value]=indexes[0]
    rows, candidates, covered = [], [], set()
    for i, token in enumerate(tokens):
        if token.value == "throw" and token.kind == "name":
            end = i + 1
            while end < len(tokens) and tokens[end].value not in {";", "}"}:
                if tokens[end].value in {"(", "[", "{"} and end in pairs:
                    end = pairs[end] + 1
                else:
                    end += 1
            group = tokens[i:end]
            covered.update(range(i, end))
            rows.append(base_row(path, token.line, containing_function(ranges, token.start), "throw", "exception", token_source(source, group), literal_values(group), message_expression=token_source(source, group[1:]), clauses=clauses))
            continue
        if token.kind != "name" or i + 1 >= len(tokens) or tokens[i+1].value != "(" or i+1 not in pairs or i in declarations or i in covered:
            continue
        end, name = pairs[i+1], token.value
        if name in CONTROL:
            continue
        args = arguments(tokens, i+1, end, pairs)
        values = literal_values(tokens[i+2:end])
        snippet = source[token.start:tokens[end].end]
        kind, certainty = None, "candidate"
        if name in SINKS:
            kind, certainty = "named-emitter", "site"
        elif name in throwing_wrappers:
            kind, certainty = "local-throwing-wrapper", "site"
        elif name in ERROR_DISPLAY:
            kind, certainty = "visible-message-call", "site"
        elif name in VISIBLE:
            kind = "ui-message-needs-classification"
        elif name in STATUS:
            kind = "status-or-log-call"
        elif name in {"assert","abort","exit","_Exit"}:
            kind = "process-termination-or-assertion"
        elif name in {"printf", "fprintf", "fputs", "puts", "snprintf", "sprintf", "js_string"}:
            text = " ".join(values)
            arg_text = " ".join(token_source(source, a) for a in args[:2])
            if re.search(r'"ok"\s*:\s*false', text):
                kind, certainty = "failure-response-fragment", "site"
            elif re.search(r'"error"\s*:|"code"\s*:',text):
                kind = "diagnostic-json-fragment"
            elif re.search(r"\b(?:error|err|reason|diagnostic|g_\w*error)\b", arg_text, re.I):
                kind = "error-buffer-or-dynamic-output"
        elif ERROR_NAME.search(name) and name not in NOT_EMITTER:
            # Names alone are insufficient evidence: leave unknown wrappers in
            # the candidate table, including Error constructors not thrown here.
            kind = "unreviewed-error-wrapper"
        if not kind:
            continue
        code_expr, message_expr = "", ""
        if name in SINKS:
            code_i, message_i = SINKS[name]
            if code_i is not None and code_i < len(args):
                code_expr = token_source(source, args[code_i])
            if message_i is not None and message_i < len(args):
                message_expr = token_source(source, args[message_i])
        if not code_expr and name in wrapper_code_arguments:
            code_index=wrapper_code_arguments[name]
            if code_index<len(args):
                code_expr=token_source(source,args[code_index])
        row = base_row(path, token.line, containing_function(ranges, token.start), name, kind, snippet, values, code_expr, message_expr, clauses)
        row["trigger_context"] = raw_context(source, token.line)
        (rows if certainty == "site" else candidates).append(row)
    # Objects, flags and silent returns are explicitly not counted as proven
    # user-facing rejections. They are nevertheless never silently omitted.
    for i, token in enumerate(tokens):
        if token.kind != "name":
            continue
        kind, end = None, i + 1
        if token.value == "return" and end < len(tokens):
            if tokens[end].value in {"false", "False", "0", "NULL", "null", "undefined", "-"}:
                kind = "silent-result-or-propagation"
            elif tokens[end].kind=="name" and CODE.fullmatch(tokens[end].value):
                kind = "symbolic-status-return"
            elif tokens[end].value=="{" and end in pairs:
                object_end=pairs[end]
                group=tokens[i:object_end+1]
                text=token_source(source,group)
                if re.search(r"\b(?:ok|success|valid)\s*:\s*false\b|\b(?:status|error|errors|diagnostics)\s*:",text):
                    row=base_row(path,token.line,containing_function(ranges,token.start),"return","failure-object-or-diagnostic",text,literal_values(group),clauses=clauses)
                    row["trigger_context"]=raw_context(source,token.line)
                    candidates.append(row)
        elif token.value == "catch":
            kind = "catch-recovery-or-swallow"
        elif token.value in {"ok", "success", "valid"} and i + 2 < len(tokens) and tokens[i+1].value in {":", "="} and tokens[i+2].value in {"false", "0"}:
            kind = "failure-flag-or-object"
        if kind:
            end = min(len(tokens), i + 18)
            stop = next((j+1 for j in range(i+1,end) if tokens[j].value == ";"),end)
            group = tokens[i:stop]
            row = base_row(path, token.line, containing_function(ranges, token.start), token.value, kind, token_source(source, group), literal_values(group), clauses=clauses)
            row["trigger_context"] = raw_context(source, token.line)
            candidates.append(row)
    for row in rows:
        row.setdefault("trigger_context", raw_context(source, row["line"]))
    return rows, candidates, gaps


def py_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return py_name(node.value) + "." + node.attr
    return "<dynamic>"


def scan_python(path, source, clauses=None):
    try:
        tree = ast.parse(source, filename=path)
    except SyntaxError as error:
        return [], [], [{"kind": "python-parse-failure", "line": error.lineno, "message": str(error)}]
    rows, candidates = [], []
    raising_wrappers={node.name for node in ast.walk(tree) if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and ERROR_NAME.search(node.name) and any(isinstance(child,ast.Raise) for child in ast.walk(node))}
    class Visitor(ast.NodeVisitor):
        def __init__(self):
            self.function = []
            self.guards = []
            self.parents = []

        def visit(self, node):
            self.parents.append(node)
            super().visit(node)
            self.parents.pop()

        def visit_FunctionDef(self, node):
            self.function.append(node.name)
            self.generic_visit(node)
            self.function.pop()

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_If(self, node):
            self.guards.append(ast.get_source_segment(source,node.test) or ast.unparse(node.test))
            for item in node.body:
                self.visit(item)
            self.guards.pop()
            self.guards.append("not ("+(ast.get_source_segment(source,node.test) or ast.unparse(node.test))+")")
            for item in node.orelse:
                self.visit(item)
            self.guards.pop()
            self.visit(node.test)

        def row(self, node, emitter, kind, target):
            segment = ast.get_source_segment(source, node) or ast.unparse(node)
            literals = [x.value for x in ast.walk(node) if isinstance(x, ast.Constant) and isinstance(x.value, str)]
            row = base_row(path, node.lineno, ".".join(self.function) or "<module>", emitter, kind, segment, literals, message_expression=segment, clauses=clauses)
            row["trigger_context"] = {**raw_context(source,node.lineno),"guards": list(self.guards), "semantic_guard": "AST enclosing if branches only; try/loop/call preconditions remain unconfirmed"}
            target.append(row)

        def visit_Raise(self, node):
            self.row(node, py_name(node.exc.func) if isinstance(node.exc,ast.Call) else "raise", "exception", rows)
            # The exception constructor is part of this same exit, not a second.
            if isinstance(node.exc,ast.Call):
                for argument in node.exc.args:
                    self.visit(argument)

        def visit_Call(self, node):
            name = py_name(node.func)
            short = name.rsplit(".",1)[-1]
            if short in SINKS or short in ERROR_DISPLAY:
                self.row(node,name,"named-emitter",rows)
            elif short in VISIBLE:
                self.row(node,name,"ui-message-needs-classification",candidates)
            elif short in raising_wrappers:
                self.row(node,name,"local-raising-wrapper",rows)
            elif ERROR_NAME.search(short) and short not in NOT_EMITTER:
                self.row(node,name,"unreviewed-error-wrapper",candidates)
            self.generic_visit(node)

        def visit_Return(self,node):
            value=node.value
            if isinstance(value,ast.Dict) and any(isinstance(k,ast.Constant) and k.value in {"ok","success","valid"} and isinstance(v,ast.Constant) and v.value is False for k,v in zip(value.keys,value.values)):
                self.row(node,"return","failure-response",rows)
            elif value is None or isinstance(value,ast.Constant) and (value.value is None or value.value is False or value.value == 0):
                self.row(node,"return","silent-result-or-propagation",candidates)
            elif isinstance(value,ast.Name) and CODE.fullmatch(value.id) or isinstance(value,ast.UnaryOp) and isinstance(value.op,ast.USub) and isinstance(value.operand,ast.Constant) and value.operand.value==1:
                self.row(node,"return","symbolic-status-return",candidates)
            self.generic_visit(node)

        def visit_Dict(self,node):
            parent=self.parents[-2] if len(self.parents)>1 else None
            if not isinstance(parent,ast.Return) and any(isinstance(k,ast.Constant) and (k.value in {"error","errors","diagnostics"} or k.value in {"ok","success","valid"} and isinstance(v,ast.Constant) and v.value is False or k.value=="status" and isinstance(v,ast.Constant) and v.value in {"INVALID","UNSUPPORTED","ERROR","FAILED"}) for k,v in zip(node.keys,node.values)):
                self.row(node,"dict","failure-object-or-diagnostic",candidates)
            self.generic_visit(node)

        def visit_Assert(self,node):
            self.row(node,"assert","assertion",rows)
            self.generic_visit(node)

        def visit_ExceptHandler(self,node):
            self.row(node,"except","catch-recovery-or-swallow",candidates)
            self.generic_visit(node)

    Visitor().visit(tree)
    return rows,candidates,[]


def scan_html(path,source,clauses=None):
    """Scan executable inline script/handlers; JSON and comments are data."""
    pieces=[]
    class InlineScripts(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=False)
            self.script=False

        def handle_starttag(self,tag,attrs):
            values=dict(attrs)
            if tag=="script":
                self.script=not values.get("src") and values.get("type","").lower() in {"","module","text/javascript","application/javascript"}
            for name,value in attrs:
                if name.lower().startswith("on") and value:
                    pieces.append((self.getpos()[0],value,"inline-event-handler"))

        def handle_endtag(self,tag):
            if tag=="script":
                self.script=False

        def handle_data(self,data):
            if self.script:
                pieces.append((self.getpos()[0],data,"inline-script"))

    parser=InlineScripts()
    parser.feed(source)
    rows,candidates,gaps=[],[],[]
    for start,code,kind in pieces:
        found,pending,blind=scan_c_like(path,"\n"*(start-1)+code,clauses)
        for row in found+pending:
            row["html_origin"]=kind
            row["trigger_context"]=raw_context(source,row["line"])
        rows.extend(found)
        candidates.extend(pending)
        gaps.extend(blind)
    return rows,candidates,gaps


def scan_text(path, source, clauses=None):
    scanner=scan_python if path.endswith(".py") else scan_html if path.endswith(".html") else scan_c_like
    rows,candidates,gaps=scanner(path,source,clauses)
    occurrence=Counter()
    for row in sorted(rows+candidates,key=lambda x:(x["line"],x["emitter"],x["kind"],x["source"])):
        # Message wording/line numbers deliberately do not participate: compare
        # main and the wording patch by the same function/emitter/code occurrence.
        key = [path,row["function"],row["emitter"],row["kind"],row["code_expression"],row["codes"]]
        packed=json.dumps(key,ensure_ascii=False,separators=(",",":"))
        occurrence[packed]+=1
        row["id"]="Z4-"+digest((packed+":"+str(occurrence[packed])).encode())[:20]
        texts=row["message_literals"]
        if not texts:
            language="dynamic-or-absent"
        elif any(re.search(r"[\u3400-\u9fff]",s) for s in texts):
            language="contains-chinese"
        elif row["codes"] and all(CODE.fullmatch(s) for s in texts):
            language="code-literals-only"
        else:
            language="no-chinese-literal"
        row["literal_language"]=language
        row["repair_hint_literal"]=any(re.search(r"請|先|改|重新|確認|檢查|重試|取消|選擇|\b(?:please|retry|restart|choose|select|remove|change|check|cancel)\b",s,re.I) for s in texts)
    return rows,candidates,gaps


class Sources:
    def __init__(self,root,ref,deadline):
        self.root=Path(root).resolve()
        self.ref=ref
        self.until=time.monotonic()+deadline
        self.env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"}
        self.head=self.git("rev-parse","HEAD").decode().strip()
        if ref:
            self.ref=self.git("rev-parse","--verify",ref+"^{commit}").decode().strip()
        self.entries={}
        tree=self.git("ls-tree","-r","-z",self.ref or "HEAD")
        for record in tree.split(b"\0"):
            if not record:
                continue
            meta,path=record.split(b"\t",1)
            mode,kind,oid=meta.decode().split()
            if kind=="blob":
                self.entries[path.decode()]={"mode":mode,"git_blob":oid}

    def git(self,*args):
        remaining=self.until-time.monotonic()
        if remaining<=0:
            raise TimeoutError("Z4_SCAN_DEADLINE: source scan exceeded its explicit deadline")
        completed=subprocess.run(["git","--no-pager",*args],cwd=self.root,env=self.env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=min(20,remaining),check=False)
        if completed.returncode:
            raise RuntimeError("Git source read failed: "+completed.stderr.decode("utf-8",errors="replace")[:500])
        return completed.stdout

    def read(self,path):
        if time.monotonic()>self.until:
            raise TimeoutError("Z4_SCAN_DEADLINE")
        if self.ref:
            return self.git("show",self.ref+":"+path)
        candidate=self.root/path
        if candidate.is_symlink() or not candidate.resolve().is_relative_to(self.root):
            raise ValueError("Z4_UNSAFE_SOURCE: "+path)
        return candidate.read_bytes()


def developer_tool(path):
    name=PurePosixPath(path).name
    if path.startswith(".github/scripts/"):
        return True
    if path in {"geometry-web/canvas_registry.js","geometry-core/domain-decoupling/product_architecture.py"}:
        return True
    return path.startswith("tests/") and path.count("/")==1 and not name.startswith("test_") and not name.endswith("_test.js")


def inventory(root,ref=None,deadline=180):
    sources=Sources(root,ref,deadline)
    manifest_sources,exclusions={},{}
    inputs=[]
    for path in sorted(sources.entries):
        if not path.startswith(MANIFEST) or not path.endswith(".json"):
            continue
        raw=sources.read(path)
        data=json.loads(raw)
        entry=data.get("entry",{})
        if data.get("collection") not in {"sources","exclusions"}:
            continue
        inputs.append({"path":path,"sha256":digest(raw)})
        target=manifest_sources if data["collection"]=="sources" else exclusions
        target[entry["path"]]={**entry,"manifest":path}
    axiom=sources.read("公理層.md").replace(b"\r\n",b"\n")
    clauses=set(re.findall(r"^###\s+([DIR]\d+[a-z]?)\b",axiom.decode(),re.M))
    # The current SSOT uses several heading styles; anchor the code at a line
    # start/bold label, never treat every prose mention as a defined clause.
    clauses.update(re.findall(r"^(?:\*\*)?([DIR]\d+[a-z]?)(?:[.．、 :：]|\*\*)",axiom.decode(),re.M))
    files,skipped,rows,candidates=[],[],[],[]
    unsupported=[]
    for path,meta in sorted(sources.entries.items()):
        if path.startswith(ROOTS) and PurePosixPath(path).suffix in {".ps1",".bat",".cmd",".sh"} and not any(part in {"evidence","prototypes","vendor"} for part in PurePosixPath(path).parts):
            unsupported.append({"path":path,"reason":"未解析的啟動／平台腳本；不能宣稱其錯誤出口已涵蓋",**meta})
        if PurePosixPath(path).suffix not in SOURCE_EXTENSIONS:
            continue
        in_roots=path=="current_geometry.c" or path.startswith(ROOTS)
        if not in_roots and not path.startswith(("tests/",".github/scripts/")):
            continue
        reason=None
        if path==SELF or path=="tests/test_refusal_inventory.py":
            reason="掃描器及其 parser fixture 不屬產品拒絕出口"
        elif any(part in {"evidence","release-evidence","node_modules","vendor","prototypes","fixtures","canvas-registry"} for part in PurePosixPath(path).parts):
            reason="歷史證據、vendor、prototype 或測試 fixture；不視為現行產品來源"
        elif path in manifest_sources and manifest_sources[path].get("layer")=="vendor":
            reason="架構 manifest 明示 vendor"
        elif developer_tool(path):
            pass
        elif path in exclusions:
            reason="架構 manifest 排除："+exclusions[path].get("reason","")
        elif path.startswith("tests/") or PurePosixPath(path).name.startswith("test_") or PurePosixPath(path).name.endswith("_test.js"):
            reason="測試裁判/fixture，不把故意壞輸入算為產品出口"
        if reason:
            skipped.append({"path":path,"reason":reason,**meta})
            continue
        role="developer-tool" if developer_tool(path) else "product" if path in manifest_sources else "unclassified-source"
        declared=manifest_sources.get(path,{})
        suffix=PurePosixPath(path).suffix
        runtime_layer="developer-tool" if role=="developer-tool" else "bridge" if path.startswith("geometry-web/") and suffix in {".c",".h",".inc"} else "native" if suffix in {".c",".h",".inc"} else "frontend" if suffix in {".js",".mjs",".cjs",".ts",".tsx",".html"} else "host-python"
        entry={"path":path,"role":role,"runtime_layer":runtime_layer,"architecture_layer":declared.get("layer","未確認"),"architecture_manifest":declared.get("manifest"),**meta}
        if meta["mode"]=="120000":
            entry.update({"status":"not-scanned","gaps":[{"kind":"symlink-source"}]})
            files.append(entry)
            continue
        try:
            raw=sources.read(path)
            text=raw.decode("utf-8-sig")
        except (UnicodeError,OSError,RuntimeError) as error:
            entry.update({"status":"not-scanned","gaps":[{"kind":"source-read-error","message":str(error)}]})
            files.append(entry)
            continue
        entry.update({"bytes":len(raw),"sha256":digest(raw),"lf_sha256":digest(raw.replace(b"\r\n",b"\n")),"status":"scanned"})
        found,pending,gaps=scan_text(path,text,clauses)
        for row in found+pending:
            row["role"]=role
            row["runtime_layer"]=runtime_layer
            row["architecture_layer"]=entry["architecture_layer"]
            row["source_sha256"]=entry["sha256"]
        entry.update({"sites":len(found),"candidates":len(pending),"gaps":gaps})
        if any(x["kind"]=="python-parse-failure" for x in gaps):
            entry["status"]="parse-failed"
        rows.extend(found)
        candidates.extend(pending)
        files.append(entry)
    groups=defaultdict(list)
    for row in rows+candidates:
        for code in row["codes"]:
            groups[code].append(row)
    wording=[]
    for code,items in sorted(groups.items()):
        variants=defaultdict(list)
        for row in items:
            message=" | ".join(row["message_literals"])
            variants[message].append(row["id"])
        if len(variants)>1:
            wording.append({"code":code,"status":"待核對；同碼不必然同因", "variants":[{"literal":value,"sites":ids} for value,ids in sorted(variants.items())]})
    source_set=[{"path":x["path"],"sha256":x.get("sha256"),"status":x["status"]} for x in files]
    return {
        "schema":SCHEMA,"head":sources.head,"source_ref":sources.ref,"source_mode":"git-ref" if sources.ref else "working-tree-tracked-files",
        "ssot_lf_sha256":digest(axiom),"ssot_defined_clauses":sorted(clauses),
        "scanner_sha256":digest(Path(__file__).read_bytes()),"source_set_sha256":digest(json.dumps(source_set,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()),
        "manifest_inputs":inputs,"limitations":LIMITATIONS,
        "summary":{"files":len(files),"scanned_files":sum(x["status"]=="scanned" for x in files),"excluded_files":len(skipped),"unsupported_platform_files":len(unsupported),"sites":len(rows),"candidates":len(candidates),"files_with_lexical_gaps":sum(bool(x["gaps"]) for x in files),"roles":dict(Counter(x["role"] for x in files)),"site_roles":dict(Counter(x["role"] for x in rows)),"site_runtime_layers":dict(Counter(x["runtime_layer"] for x in rows)),"site_literal_languages":dict(Counter(x["literal_language"] for x in rows)),"site_kinds":dict(Counter(x["kind"] for x in rows)),"distinct_literal_codes":len(groups),"same_code_wording_groups":len(wording),"runtime_verified_sites":0},
        "files":files,"excluded":skipped,"unsupported_platform_files":unsupported,"sites":rows,"candidates":candidates,"same_code_wording":wording,
    }


def markdown(report):
    def escape(value):
        return str(value).replace("|","\\|").replace("\n","<br>")
    lines=["# Z4 拒絕出口靜態盤點", "", "基底：`"+str(report["source_ref"] or report["head"])+"`", "", "來源模式：`"+report["source_mode"]+"`；來源集合 SHA-256：`"+report["source_set_sha256"]+"`。", "", "## 範圍與證據邊界", ""]
    lines += ["- "+x for x in report["limitations"]]
    lines += ["", "## 統計", "", "```json", json.dumps(report["summary"],ensure_ascii=False,indent=2), "```", "", "## 正式出口與明示輸出呼叫", "", "每列的零寫入、UI 可恢復性與實際顯示內容仍為未確認；詳見 JSON 的逐列欄位。", "", "| ID | 來源／函式 | 類型 | 字面代碼 | 原始訊息／動態表達式 | 明示條號 |", "|---|---|---|---|---|---|"]
    for row in report["sites"]:
        message=" / ".join(row["message_literals"]) or row["message_expression"]
        values=[row["id"],row["path"]+":"+str(row["line"])+" · "+row["function"],row["role"]+" / "+row["kind"],", ".join(row["codes"]) or "未確認／動態",compact(message,400),", ".join(x["clause"] for x in row["ssot"]) or "未確認"]
        lines.append("| "+" | ".join(escape(v) for v in values)+" |")
    lines += ["", "## 待分類候選", "", "含 silent return、未知 error wrapper、failure flag、catch 與動態 error buffer；它們可能不是拒絕。JSON 保留完整逐筆原文與位置。", "", "| ID | 來源／函式 | 候選類型 | 原文 |", "|---|---|---|---|"]
    for row in report["candidates"]:
        values=[row["id"],row["path"]+":"+str(row["line"])+" · "+row["function"],row["kind"],compact(row["source"],260)]
        lines.append("| "+" | ".join(escape(v) for v in values)+" |")
    return "\n".join(lines)+"\n"


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[2])
    parser.add_argument("--ref",help="read this exact Git commit rather than tracked working tree bytes")
    parser.add_argument("--json",type=Path,required=True)
    parser.add_argument("--markdown",type=Path)
    parser.add_argument("--deadline",type=int,default=180)
    args=parser.parse_args(argv)
    if not 1<=args.deadline<=600:
        parser.error("deadline must be 1..600 seconds")
    root=args.root.resolve()
    for destination in [args.json,args.markdown]:
        if destination is not None and destination.resolve().is_relative_to(root):
            parser.error("generated audit reports must be outside the repository")
    try:
        report=inventory(root,args.ref,args.deadline)
    except (OSError,ValueError,RuntimeError,TimeoutError,subprocess.TimeoutExpired) as error:
        print("Z4_INVENTORY_BLOCKED: "+str(error),file=sys.stderr)
        return 2
    for destination,body in [(args.json,json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n"),(args.markdown,markdown(report) if args.markdown else "")]:
        if destination is not None:
            destination.parent.mkdir(parents=True,exist_ok=True)
            destination.write_text(body,encoding="utf-8",newline="\n")
    print(json.dumps({"schema":SCHEMA,"head":report["head"],"source_ref":report["source_ref"],"source_set_sha256":report["source_set_sha256"],"summary":report["summary"]},ensure_ascii=False,sort_keys=True,indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
