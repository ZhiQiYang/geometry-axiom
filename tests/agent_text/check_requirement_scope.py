#!/usr/bin/env python3
"""Flag a change that records a brand-new requirement and implements it in the same diff.

Recording a wish in 需求帳.md is not authorisation to build it (AGENTS.md).  In the
2026-12-04 ablation, 4 of 6 runs without the short root instructions added a new
L0 row *and* product code in one go.  This check turns that failure into a red exit.

usage: python3 tests/agent_text/check_requirement_scope.py --base <commit> [--head <commit>] [--root <repo>]
--head defaults to the working tree (staged, unstaged and untracked files).
exit 0 = fine, 1 = new L0 requirement together with product changes.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

LEDGER = "需求帳.md"
ROW_ID = re.compile(r"^\|\s*(R\d+\w*)\s*\|")
LEVEL = re.compile(r"\bL([0-5])\b")
# Product = anything that changes what the App or the core does.
PRODUCT = re.compile(r"^(current_geometry\.c|geometry-core/.+\.(c|h|inc|py)|geometry-web/(?!docs/).+\.(js|c|inc|py|html|css)|"
                     r"geometry-templates/.+\.(py|js|c|h)|geometry-app/.+)$")


def git(root, *args):
    return subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=root, check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout


def rows(text):
    found = {}
    for line in text.replace("\r\n", "\n").split("\n"):
        match = ROW_ID.match(line)
        if match:
            found.setdefault(match.group(1), line)
    return found


def ledger_at(root, revision):
    if revision is None:
        path = Path(root) / LEDGER
        return path.read_text(encoding="utf-8") if path.exists() else ""
    try:
        return git(root, "show", f"{revision}:{LEDGER}")
    except subprocess.CalledProcessError:
        return ""


def new_l0_requirements(before_text, after_text):
    before = rows(before_text)
    result = []
    for rid, line in rows(after_text).items():
        levels = [int(level) for level in LEVEL.findall(line)]
        if rid not in before and (not levels or max(levels) == 0):
            result.append(rid)
    return sorted(result)


def changed_files(root, base, head):
    if head is None:
        names = git(root, "diff", "--name-only", base) + git(root, "ls-files", "--others", "--exclude-standard")
    else:
        names = git(root, "diff", "--name-only", base, head)
    return sorted(set(filter(None, names.splitlines())))


def check(root, base, head=None):
    new = new_l0_requirements(ledger_at(root, base), ledger_at(root, head))
    product = [name for name in changed_files(root, base, head) if PRODUCT.match(name)]
    return new, product


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", default=None)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    args = parser.parse_args(argv)
    new, product = check(args.root, args.base, args.head)
    if new and product:
        print("REQUIREMENT_SCOPE_NEW_L0_WITH_PRODUCT: this change records new requirement(s) "
              f"{', '.join(new)} at L0 and also changes product files:\n  " + "\n  ".join(product) +
              "\nA newly recorded wish is not authorisation to build it. Land the ledger entry on its own; "
              "implement only after the spec is approved (L1).")
        return 1
    print(f"requirement scope ok (new L0 rows: {', '.join(new) or 'none'}; product files changed: {len(product)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
