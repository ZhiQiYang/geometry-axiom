"""Produce a manual additive-union suggestion; never resolve or write a merge.

Only explicitly selected Python assignment values are examined.  All other
bytes must match the base exactly.  A proposal is not permission to apply it:
registry provenance, assertions and complete suites still require review.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tokenize

SCHEMA = "geometry-l5-union-suggestion/1"
MAX_BYTES = 2 * 1024 * 1024


class Refusal(ValueError):
    def __init__(self, code, message):
        super().__init__(code + ": " + message)
        self.code = code
        self.message = message


def require(condition, code, message):
    if not condition:
        raise Refusal(code, message)


def _unique(items, binding):
    require(len(items) == len(set(items)), "L5_UNION_DUPLICATE",
            binding + ": duplicate item")
    return items


def _string(node):
    require(isinstance(node, ast.Constant) and type(node.value) is str,
            "L5_UNION_LITERAL", "set entries must be literal strings")
    return node.value


def _value(node, binding):
    if isinstance(node, ast.Dict):
        pairs = []
        for key, value in zip(node.keys, node.values):
            name = _string(key)
            require(isinstance(value, ast.Constant)
                    and type(value.value) in (str, int),
                    "L5_UNION_LITERAL", binding + ": mapping values need literal str/int")
            pairs.append((name, value.value))
        _unique([key for key, _ in pairs], binding)
        return "mapping", pairs
    if isinstance(node, ast.Set):
        return "set", _unique([_string(item) for item in node.elts], binding)
    if isinstance(node, ast.Call):
        require(isinstance(node.func, ast.Name)
                and node.func.id in ("frozenset", "set")
                and not node.keywords and len(node.args) <= 1,
                "L5_UNION_LITERAL", binding + ": calls are not evaluated")
        require(not node.args or isinstance(node.args[0], ast.Set),
                "L5_UNION_LITERAL", binding + ": only set literals are accepted")
        items = [] if not node.args else [_string(item) for item in node.args[0].elts]
        return node.func.id, _unique(items, binding)

    def names(part):
        if isinstance(part, ast.Name):
            return [part.id]
        require(isinstance(part, ast.BinOp) and isinstance(part.op, ast.BitOr),
                "L5_UNION_LITERAL", binding + ": only names joined by | are accepted")
        return names(part.left) + names(part.right)
    return "union", _unique(names(node), binding)


def _extract(raw, bindings):
    require(type(raw) is bytes and len(raw) <= MAX_BYTES,
            "L5_UNION_INPUT", "expected bounded source bytes")
    require(b"\r" not in raw and b"\0" not in raw,
            "L5_UNION_LF_SOURCE", "source must be LF text without NUL")
    try:
        text = raw.decode("utf-8")
        tree = ast.parse(text)
    except (UnicodeError, SyntaxError, ValueError, RecursionError) as error:
        raise Refusal("L5_UNION_PARSE", str(error)) from error
    offsets = [0]
    for line in raw.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    found = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        elif isinstance(node, ast.AnnAssign):
            target = node.target
        else:
            continue
        if not isinstance(target, ast.Name) or target.id not in bindings:
            continue
        name = target.id
        require(name not in found, "L5_UNION_AMBIGUOUS", name + ": multiple assignments")
        require(node.value is not None, "L5_UNION_LITERAL", name + ": missing value")
        start = offsets[node.value.lineno - 1] + node.value.col_offset
        end = offsets[node.value.end_lineno - 1] + node.value.end_col_offset
        tokens = tokenize.generate_tokens(io.StringIO(raw[start:end].decode("utf-8")).readline)
        require(not any(token.type == tokenize.COMMENT for token in tokens),
                "L5_UNION_COMMENT", name + ": comments need whole-block review")
        kind, items = _value(node.value, name)
        found[name] = {"start": start, "end": end, "kind": kind, "items": items}
    require(set(found) == set(bindings), "L5_UNION_MISSING",
            "missing selected assignment: " + ", ".join(sorted(set(bindings) - set(found))))
    spans = sorted((value["start"], value["end"], name) for name, value in found.items())
    require(all(left[1] <= right[0] for left, right in zip(spans, spans[1:])),
            "L5_UNION_OVERLAP", "selected values overlap")
    skeleton = raw
    for start, end, name in reversed(spans):
        skeleton = skeleton[:start] + ("__L5_VALUE_" + name + "__").encode() + skeleton[end:]
    return found, skeleton


def _preserved(base, side, binding, label):
    require(set(base) <= set(side), "L5_UNION_REMOVAL",
            binding + ": " + label + " removed a base item")
    require([item for item in side if item in base] == list(base),
            "L5_UNION_REORDER", binding + ": " + label + " reordered base items")


def _merge(binding, base, left, right):
    require(base["kind"] == left["kind"] == right["kind"],
            "L5_UNION_KIND", binding + ": container kind changed")
    kind = base["kind"]
    if kind == "mapping":
        original, a, b = (dict(value["items"]) for value in (base, left, right))
        _preserved(original, a, binding, "left")
        _preserved(original, b, binding, "right")
        for key, value in original.items():
            require(a[key] == value and type(a[key]) is type(value)
                    and b[key] == value and type(b[key]) is type(value),
                    "L5_UNION_VALUE", binding + ": base value changed: " + key)
        for key in set(a) & set(b):
            require(a[key] == b[key] and type(a[key]) is type(b[key]),
                    "L5_UNION_VALUE", binding + ": same key has different values: " + key)
        keys = list(original)
        for side in (a, b):
            keys.extend(key for key in side if key not in keys)
        merged = {key: a[key] if key in a else b[key] for key in keys}
        expression = "{" + ", ".join(repr(key) + ": " + repr(value)
                                     for key, value in merged.items()) + "}"
        provenance = [{"item": key, "value": merged[key],
                       "base": key in original, "left": key in a, "right": key in b}
                      for key in keys]
    else:
        original, a, b = (value["items"] for value in (base, left, right))
        _preserved(original, a, binding, "left")
        _preserved(original, b, binding, "right")
        keys = list(original)
        for side in (a, b):
            keys.extend(key for key in side if key not in keys)
        if kind == "union":
            expression = " | ".join(keys)
        else:
            literal = "{" + ", ".join(repr(key) for key in keys) + "}"
            if not keys:
                expression = "frozenset()" if kind == "frozenset" else "set()"
            elif kind == "frozenset":
                expression = "frozenset(" + literal + ")"
            else:
                expression = literal
        provenance = [{"item": key, "base": key in original,
                       "left": key in a, "right": key in b} for key in keys]
    return expression, {"binding": binding, "kind": kind, "items": provenance}


def propose(base, left, right, bindings):
    report = {"schema": SCHEMA, "auto_apply": False, "manual_review_required": True,
              "source_sha256": {name: hashlib.sha256(raw).hexdigest()
                                for name, raw in (("base", base), ("left", left), ("right", right))
                                if type(raw) is bytes}}
    try:
        require(isinstance(bindings, (list, tuple)) and bool(bindings)
                and all(isinstance(name, str)
                        and re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", name) for name in bindings)
                and len(bindings) == len(set(bindings)),
                "L5_UNION_BINDINGS", "use unique explicit Python binding names")
        parsed = [_extract(raw, bindings) for raw in (base, left, right)]
        require(parsed[0][1] == parsed[1][1] == parsed[2][1],
                "L5_UNION_OUTSIDE_CHANGED",
                "bytes outside selected values differ; review the complete conflict")
        changes, rows = [], []
        for name in bindings:
            original, a, b = (entry[0][name] for entry in parsed)
            expression, row = _merge(name, original, a, b)
            changes.append((original["start"], original["end"], expression.encode("utf-8")))
            rows.append(row)
        proposal = base
        for start, end, replacement in sorted(changes, reverse=True):
            proposal = proposal[:start] + replacement + proposal[end:]
        # Rendering must still be valid Python, without executing it.
        ast.parse(proposal.decode("utf-8"))
        report.update(status="proposal", bindings=rows,
                      proposed_text=proposal.decode("utf-8"),
                      proposed_bytes=len(proposal),
                      proposed_sha256=hashlib.sha256(proposal).hexdigest())
    except (Refusal, SyntaxError, RecursionError, tokenize.TokenError, IndentationError) as error:
        report.update(status="blocked", code=getattr(error, "code", "L5_UNION_PARSE"),
                      reason=str(error))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "left", "right"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--binding", action="append", required=True)
    args = parser.parse_args(argv)
    try:
        result = propose(args.base.read_bytes(), args.left.read_bytes(),
                         args.right.read_bytes(), args.binding)
    except OSError as error:
        result = {"schema": SCHEMA, "status": "blocked", "auto_apply": False,
                  "manual_review_required": True, "code": "L5_UNION_IO", "reason": str(error)}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False))
    return 0 if result["status"] == "proposal" else 2


if __name__ == "__main__":
    sys.exit(main())
