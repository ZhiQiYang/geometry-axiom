"""Reproduce the main matrix's eight omitted D/I/R clauses without editing it."""
import collections
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.dont_write_bytecode = True
source = (ROOT / "公理層.md").read_bytes().replace(b"\r\n", b"\n")
text = source.decode("utf-8")
spec = importlib.util.spec_from_file_location("axiom_matrix", ROOT / "geometry-guide/axiom_matrix.py")
matrix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(matrix)
observed = matrix.parse_clauses(text)
# D headings are bold. Numeric I/R headings can be bold or plain; prose lines
# beginning with D31, D62 etc. are deliberately not treated as new clauses.
heading = re.compile(r"^(?:\*\*(D\d+[a-z]?)\s|(?:\*\*)?([IR]\d+[a-z]?)\s|([DIR]⟨[^⟩]+⟩)\s)")
complete = []
for line_number, line in enumerate(text.splitlines(), 1):
    match = heading.match(line)
    if match:
        complete.append({"id": next(value for value in match.groups() if value),
                         "line_lf": line_number, "heading": line})
ids = [row["id"] for row in complete]
assert len(ids) == len(set(ids)), "duplicate clause heading"
actual_ids = {row[0] for row in observed}
missing = [row for row in complete if row["id"] not in actual_ids]
result = {"source_sha256_lf": hashlib.sha256(source).hexdigest(),
          "main_matrix_count": len(observed), "complete_count": len(complete),
          "families": dict(collections.Counter(cid[0] for cid in ids)),
          "main_matrix_missing": missing,
          "pr490_numeric_count": sum("⟨" not in cid for cid in ids),
          "named_clauses_omitted_by_numeric_only_parser": [cid for cid in ids if "⟨" in cid]}
print(json.dumps(result, ensure_ascii=False, indent=2))
assert len(observed) == 220 and len(complete) == 228 and len(missing) == 8
