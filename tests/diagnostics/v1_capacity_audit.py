#!/usr/bin/env python3
"""Lexical inventory of capacity declarations and risky bounded operations.

This tool reports review candidates, not proof of safety/completeness. It does
not infer overflow behavior or turn every uppercase constant into a resource
capacity. Review the locations and callers recorded in its JSON output.
"""
import argparse
import ast
from collections import Counter
import hashlib
import json
import operator
from pathlib import Path
import re
import subprocess

ROOTS = ("geometry-core/", "geometry-app/", "geometry-templates/", "geometry-web/")
EXTENSIONS = {".c", ".h", ".inc", ".js", ".mjs", ".py"}
EXCLUDED_SEGMENTS = {"evidence", ".github", "docs", "vendor", "third_party",
                     "third-party", "node_modules", "prototypes", "tests", "test",
                     "oracle", "core-probe", "work-manager", "__pycache__"}
EXCLUDED_NAMES = re.compile(r"(?:^|_)(?:test|cdp|benchmark|mutation|mutate|probe)(?:_|\.)|(?:_check|_tests)\.")
EXCLUDED_PREFIXES = ("test_", "generate_", "make_", "run_", "measure_", "benchmark_", "mutat", "probe_", "trace_")
CAPACITY_NAME = re.compile(r"(?:MAX|MIN|LIMIT|CAPACITY|BYTES|BUFFER|BOUND|DEPTH|NODES|LINES|MEMBERS|RECORDS|FIELDS_PER_CARD)")
DEFINE = re.compile(r"^[ \t]*#[ \t]*define[ \t]+([A-Z][A-Z0-9_]*)[ \t]+((?:\\\r?\n|[^\n])+)", re.M)
ASSIGN = re.compile(r"\b([A-Z][A-Z0-9_]*)\s*=(?!=)\s*([^,;\n]+)")
LIMIT_OBJECT = re.compile(r"\b((?:[A-Z][A-Z0-9_]*_)?LIMITS)\s*=\s*(?:Object\.freeze\s*\(\s*)?\{([^{}]*)\}")
OBJECT_FIELD = re.compile(r"\b([A-Za-z_]\w*)\s*:\s*([^,\n]+)")
ARRAY = re.compile(r"\b([A-Za-z_]\w*)\s*((?:\[[^]\n]+\]\s*)+)")
SUBSCRIPT = re.compile(r"\[([^]\n]+)\]")
BOUND = re.compile(r"(?:\b(?:if|while|for)\b|\.length\b|\blen\s*\().*(?:[<>]=?|==)\s*(?:[1-9][0-9]*|[A-Z][A-Z0-9_]*)")
BOUNDED_OPERATION = re.compile(r"\b(?:snprintf|vsnprintf|strncpy|strncat|memcpy|memmove|fgets)\s*\(|\.(?:slice|subarray)\s*\(|\bread\s*\([^)]*[A-Z][A-Z0-9_]*")
INTEGER_EXPR = re.compile(r"^[A-Z0-9_\s()+*/%<>&|~^.-]+$")
TYPE_PREFIX = re.compile(r"(?:^|[;{}(])\s*(?:(?:static|const|volatile|unsigned|signed|struct|enum|long|short)\s+)*(?:[A-Za-z_]\w*)\s+[*\s]*(?:[A-Za-z_]\w*\s*,\s*)*$")


def command(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def reason(path):
    if path != "current_geometry.c" and not path.startswith(ROOTS):
        return "outside product source roots"
    parts = Path(path).parts
    if any(part in EXCLUDED_SEGMENTS for part in parts):
        return "historical/evidence/vendor/test/oracle subtree"
    name = parts[-1]
    if Path(path).suffix not in EXTENSIONS:
        return "non-source extension"
    if name.startswith(EXCLUDED_PREFIXES) or EXCLUDED_NAMES.search(name):
        return "test or authoring/measurement tool filename"
    return None


def mask_comments(source, suffix):
    if suffix in {".c", ".h", ".inc", ".js", ".mjs"}:
        # Preserve offsets/line numbers. String-literal comment-like text may
        # still be a lexical false positive; no C/JS parser claim is made.
        source = re.sub(r"/\*.*?\*/|//[^\n]*", lambda m: re.sub(r"[^\n]", " ", m.group()), source, flags=re.S)
    return source


def clean_expression(raw):
    value = raw.strip().rstrip("}").strip()
    value = re.sub(r"\b(?:UINT|INT)(?:8|16|32|64)_C\s*\(([^()]*)\)", r"(\1)", value)
    value = re.sub(r"\b(0[xX][0-9a-fA-F]+|[0-9]+)[uUlL]+\b", r"\1", value)
    return value


def resolve(raw, local, all_values, seen=frozenset()):
    binary = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
              ast.FloorDiv: operator.floordiv, ast.Div: operator.floordiv,
              ast.Mod: operator.mod, ast.LShift: operator.lshift, ast.RShift: operator.rshift,
              ast.BitOr: operator.or_, ast.BitAnd: operator.and_, ast.BitXor: operator.xor}

    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return node.value
        if isinstance(node, ast.Name):
            if node.id in seen:
                raise ValueError("cyclic alias")
            expressions = local.get(node.id) or all_values.get(node.id, set())
            if len(expressions) != 1:
                raise ValueError("unknown or ambiguous alias")
            answer = resolve(next(iter(expressions)), local, all_values, seen | {node.id})
            if answer is None:
                raise ValueError("unresolved alias")
            return answer
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub, ast.Invert)):
            number = visit(node.operand)
            return number if isinstance(node.op, ast.UAdd) else -number if isinstance(node.op, ast.USub) else ~number
        if isinstance(node, ast.BinOp) and type(node.op) in binary:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, (ast.LShift, ast.RShift)) and not 0 <= right <= 63:
                raise ValueError("large shift")
            result = binary[type(node.op)](left, right)
            if abs(result) > 2 ** 63:
                raise ValueError("unbounded expression")
            return result
        raise ValueError("not a supported integer expression")
    try:
        return visit(ast.parse(clean_expression(raw), mode="eval").body)
    except (SyntaxError, ValueError, TypeError, ZeroDivisionError, OverflowError, RecursionError):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--ref", default="HEAD", help="Git ref; use WORKTREE for current tracked bytes")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    worktree = args.ref == "WORKTREE"
    ref = "WORKTREE" if worktree else command(args.repo, "rev-parse", "--verify", args.ref).decode().strip()
    listing = command(args.repo, "ls-files", "-z") if worktree else command(args.repo, "ls-tree", "-rz", "--name-only", ref)
    paths = [item.decode("utf-8") for item in listing.split(b"\0") if item]
    sources, excluded, documents, declarations, symbols = [], [], {}, [], {}
    excluded_counts = Counter()
    for path in sorted(paths):
        why = reason(path)
        if why:
            excluded_counts[why] += 1
            if path.startswith(ROOTS) and Path(path).suffix in EXTENSIONS:
                excluded.append({"path": path, "reason": why})
            continue
        raw = (args.repo / path).read_bytes() if worktree else command(args.repo, "show", f"{ref}:{path}")
        text = raw.decode("utf-8")
        masked = mask_comments(text, Path(path).suffix)
        documents[path] = (text, masked)
        sources.append({"path": path, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        for regex, form in ((DEFINE, "define"), (ASSIGN, "assignment")):
            for match in regex.finditer(masked):
                name, expression = match.groups()
                expression = re.sub(r"\\\r?\n", " ", expression).strip()
                symbols.setdefault(path, {}).setdefault(name, set()).add(expression)
                if CAPACITY_NAME.search(name):
                    declarations.append({"path": path, "line": masked.count("\n", 0, match.start()) + 1,
                                         "name": name, "expression": expression, "form": form})
        if Path(path).suffix in {".js", ".mjs"}:
            for container in LIMIT_OBJECT.finditer(masked):
                for field in OBJECT_FIELD.finditer(container.group(2)):
                    name, expression = field.groups()
                    offset = container.start(2) + field.start()
                    declarations.append({"path": path, "line": masked.count("\n", 0, offset) + 1,
                                         "name": container.group(1) + "." + name,
                                         "expression": expression.strip(), "form": "flat-limit-object-field"})
    all_values = {}
    for values in symbols.values():
        for name, expressions in values.items():
            all_values.setdefault(name, set()).update(expressions)
    for item in declarations:
        item["resolved_value"] = resolve(item["expression"], symbols.get(item["path"], {}), all_values)
    arrays, guards, operations = [], [], []
    for path, (source, masked) in documents.items():
        original_lines = source.splitlines()
        for number, line in enumerate(masked.splitlines(), 1):
            original = original_lines[number - 1].strip()
            if Path(path).suffix in {".c", ".h", ".inc"}:
                for match in ARRAY.finditer(line):
                    sizes = SUBSCRIPT.findall(match.group(2))
                    if not sizes or not all(INTEGER_EXPR.fullmatch(size) for size in sizes):
                        continue
                    prefix = line[:match.start()]
                    arrays.append({"path": path, "line": number, "name": match.group(1),
                                   "dimensions": sizes,
                                   "values": [resolve(size, symbols.get(path, {}), all_values) for size in sizes],
                                   "declaration_candidate": bool(TYPE_PREFIX.search(prefix)), "source": original})
            if BOUND.search(line):
                guards.append({"path": path, "line": number, "source": original})
            if BOUNDED_OPERATION.search(line):
                operations.append({"path": path, "line": number, "source": original})
    report = {
        "schema": "world-capacity-lexical-audit/2", "revision": ref,
        "scope": {"roots": ["current_geometry.c", *ROOTS], "extensions": sorted(EXTENSIONS),
                  "excluded_segments": sorted(EXCLUDED_SEGMENTS),
                  "excluded_name_pattern": EXCLUDED_NAMES.pattern, "excluded_prefixes": EXCLUDED_PREFIXES},
        "limitations": [
            "Lexical candidates only: unresolved_value=null is not unlimited, and a matched constant is not necessarily a resource capacity.",
            "No preprocessor evaluation, type layout, control-flow/alias analysis or proof that all fixed limits were discovered.",
            "Integer aliases resolve locally or only when the scanned source set has one unique expression; conditional definitions can be ambiguous.",
            "Array candidates retain constant-index accesses as declaration_candidate=false; inspect source before calling these storage.",
            "Input strings, multiline declarations and unnamed limits may require manual review; comment masking is not a full C/JS lexer.",
            "Overflow behavior and legal-input reachability must be verified separately with regression tests.",
        ],
        "sources": sources, "excluded_source_candidates": excluded,
        "excluded_counts_all_tracked_paths": dict(excluded_counts), "limits": declarations,
        "fixed_array_candidates": arrays, "bounded_guard_candidates": guards,
        "bounded_operation_candidates": operations,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "sources": len(sources), "limits": len(declarations),
                      "array_candidates": len(arrays),
                      "declaration_candidates": sum(item["declaration_candidate"] for item in arrays),
                      "bounded_guards": len(guards), "bounded_operations": len(operations)}))


if __name__ == "__main__":
    main()
