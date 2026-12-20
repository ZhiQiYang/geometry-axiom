#!/usr/bin/env python3
"""Apply / freeze the approved I8b text (exclusive-preview scheduling, 2026-12-20).

Input is independent of the adopted file: the exact bytes of the reviewed
clause draft "獨占預覽：條文候選稿（第 2 版）" (SHA-256 pinned below; it was
handed to the user as a file and is not under version control), plus the
released J8 axiom blob e3000bca (main 8e2af989, clause commit 3255c089).  The
user approved its §3 full text on 2026-12-20 with 「照建議核可」 (record:
決策佇列.md "### 2026-12-20 獨占預覽條文 I8b 全文核可（含 D16a、I8a 各改一行）🔒").
Approved scope, byte for byte:

* §3.1: the only fence after "### 3.1 " is the new clause I8b.  It follows the
  last line of I8a (the line before the blank line that precedes I9) after
  one blank line, so I8a / I8b / I9 keep the existing one-blank-line layout;
* §3.2: two whole-line replacements.  I8a's line keeps its four leading
  spaces ("行首 4 個空白照舊"); D16a's line has none.  Each "改前" line must
  occur exactly once in the J8 blob before it is replaced by its "改後" line.

Fence and quoted lines are used byte for byte; nothing else is written.  The
approved text itself is frozen into the fixture ("approvedText"), so the
adoption gate can re-derive every block without this draft.

    # write 公理層.md from the J8 blob
    python3 tests/make_i8b_approved_delta.py --draft <exclusive-preview-clause-draft.md> --write-axiom
    # freeze tests/fixtures/i8b-approved-delta.json against the clause commit
    python3 tests/make_i8b_approved_delta.py --draft ... --approved-commit <sha>
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AXIOM = ROOT / "公理層.md"
OUT = ROOT / "tests/fixtures/i8b-approved-delta.json"
DRAFT_SHA256 = "f1be63d931acb28af916aca5f901674b0ab6435d52d766385666008b4b5e1403"
BEFORE_COMMIT = "3255c089bbefbe92dc1545eca24e9ca4f5558967"
BEFORE_BLOB = "e3000bca4906b535c2a08dbc26333adc68ab8aac"
BEFORE_SHA256 = "1ad22e43f20db11e1305c95f376151129e6323ba859320ebb3602b49884b1594"
AFTER_SHA256 = "b81124125ac4559bad4bb4ea12746d206a2e3c3437a89ce9e81aba6e2f9834c7"
AFTER_BLOB = "38f6218c8f63c2f6eda6a1d842871620ac520b18"
APPROVAL_HEADING = "### 2026-12-20 獨占預覽條文 I8b 全文核可（含 D16a、I8a 各改一行）🔒"
APPROVAL_ANSWER = "- 使用者原話（2026-12-20）：「照建議核可」"
# §3.2 headings -> (clause, indentation kept in front of the quoted line).
EDIT_HEADS = (("**I8a L1402**（行首 4 個空白照舊）", "I8a", "    "),
              ("**D16a L2288**", "D16a", ""))


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def approved_text(draft):
    """The §3.1 fence and the §3.2 before / after lines, exactly as reviewed."""
    lines = draft.split("\n")
    start = lines.index("### 3.1 新增 I8b（接在 I8a 末行 L1423 之後、I9 L1425 之前）")
    end = lines.index("### 3.2 對現行條文的修改（整行改前／改後）")
    opens = [i for i in range(start, end) if lines[i] == "```"]
    assert len(opens) == 2 and all(not lines[i].strip() for i in range(start + 1, opens[0])), "one §3.1 fence"
    assert all(not lines[i].strip() for i in range(opens[1] + 1, end)), "nothing after the §3.1 fence"
    fence = "\n".join(lines[opens[0] + 1:opens[1]])
    assert fence.startswith("I8b ") and "```" not in fence
    edits = []
    for head, clause, indent in EDIT_HEADS:
        at = [i for i, line in enumerate(lines) if line == head]
        assert len(at) == 1 and at[0] > end, head
        i = at[0]
        assert lines[i + 1] == "" and lines[i + 4] == ""
        before, after = lines[i + 2], lines[i + 3]
        assert before.startswith("- 改前：`") and before.endswith("`"), head
        assert after.startswith("- 改後：`") and after.endswith("`"), head
        edits.append({"clause": clause, "indent": indent,
                      "before": before[len("- 改前：`"):-1], "after": after[len("- 改後：`"):-1]})
    return {"I8b": fence, "edits": edits}


def plan(lines, approved):
    """(label, first, last, old, new) blocks against the J8 lines (1-based)."""
    blocks = []
    nine = [i for i, line in enumerate(lines) if re.match(r"I9 ", line)]
    assert len(nine) == 1 and lines[nine[0] - 1] == "", "I9 heading"
    anchor = nine[0] - 2
    # Inside I8a, unindented paragraphs may begin with a D-reference ("D16a 的…", "D64 整卡…");
    # the owning invariant is the nearest preceding I-heading.
    heads = [i for i in range(anchor + 1) if re.match(r"I\d+[a-z]? ", lines[i])]
    assert lines[heads[-1]].startswith("I8a "), "I8b follows the last line of I8a"
    blocks.append({"item": "3.1", "label": "I8b", "op": "append", "first": anchor + 1, "last": anchor + 1,
                   "old": lines[anchor], "new": lines[anchor] + "\n\n" + approved["I8b"]})
    for edit in approved["edits"]:
        old = edit["indent"] + edit["before"]
        at = [i for i, line in enumerate(lines) if line == old]
        assert len(at) == 1, edit["clause"] + " before text must occur exactly once"
        blocks.append({"item": "3.2", "label": edit["clause"], "op": "replace", "first": at[0] + 1,
                       "last": at[0] + 1, "old": old, "new": edit["indent"] + edit["after"]})
    blocks.sort(key=lambda b: b["first"])
    return blocks


def apply(lines, blocks):
    out = list(lines)
    for b in sorted(blocks, key=lambda b: b["first"], reverse=True):
        assert out[b["first"] - 1] == b["old"]
        out[b["first"] - 1:b["last"]] = b["new"].split("\n")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", required=True)
    ap.add_argument("--write-axiom", action="store_true")
    ap.add_argument("--approved-commit")
    args = ap.parse_args()
    draft = Path(args.draft).read_bytes()
    if hashlib.sha256(draft).hexdigest() != DRAFT_SHA256:
        sys.exit("draft bytes differ from the reviewed draft")
    approved = approved_text(draft.decode("utf-8"))
    base = subprocess.run(["git", "cat-file", "blob", BEFORE_BLOB], cwd=ROOT, capture_output=True, check=True).stdout
    assert hashlib.sha256(base).hexdigest() == BEFORE_SHA256 and base.endswith(b"\n")
    lines = base.decode()[:-1].split("\n")
    blocks = plan(lines, approved)
    after = apply(lines, blocks).encode()
    if hashlib.sha256(after).hexdigest() != AFTER_SHA256 or blob(after) != AFTER_BLOB:
        sys.exit("result fingerprint differs from the pinned approved text")
    if args.write_axiom:
        AXIOM.write_bytes(after)
    if args.approved_commit:
        committed = subprocess.run(["git", "show", f"{args.approved_commit}:公理層.md"], cwd=ROOT,
                                   capture_output=True, check=True).stdout.replace(b"\r\n", b"\n")
        if committed != after:
            sys.exit("approved commit does not hold the approved bytes")
        text = after.decode()
        for b in blocks:
            if text.count(b["new"]) != 1 or base.decode().count(b["old"] + "\n") != 1:
                sys.exit(f"{b['label']}: block is not unique")
        for b in reversed(blocks):
            text = text.replace(b["new"], b["old"], 1)
        if text.encode() != base:
            sys.exit("reverse application does not restore the J8 blob")
        delta = {
            "schema": "i8b-approved-delta/1", "beforeCommit": BEFORE_COMMIT, "approvedCommit": args.approved_commit,
            "beforeBlob": BEFORE_BLOB, "approvedBlob": AFTER_BLOB, "beforeSha256": BEFORE_SHA256,
            "approvedSha256": AFTER_SHA256,
            "sourceDraft": "獨占預覽：條文候選稿（第 2 版）§3.1–§3.2（以檔案交使用者，未入版控）",
            "sourceDraftSha256": DRAFT_SHA256,
            "approvalRecord": ["決策佇列.md", APPROVAL_HEADING, APPROVAL_ANSWER],
            "approvedText": approved,
            "blocks": blocks,
        }
        OUT.write_text(json.dumps(delta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"blocks": len(blocks), "afterSha256": AFTER_SHA256, "afterBlob": AFTER_BLOB}))


if __name__ == "__main__":
    main()
