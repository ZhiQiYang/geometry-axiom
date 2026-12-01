#!/usr/bin/env python3
"""Apply / freeze the approved J8 text (issue #508, items 2, 5, 6, 8 and 26).

Inputs are independent of the adopted file: the exact GitHub comment bodies of
issue #508 comments 7322825419 (J8 main list, appendices 1-7 and 9-26) and
7322817439 (appendix 8 continuation, A01-A60), plus the released R09b axiom
blob 3d30411c (main 43d7e01f).  The user approved items 2, 5, 6, 8 and 26 on
2026-12-02 by choosing option A for each (record: #508 comment 7324188112,
body SHA-256 pinned below).  Approved scope, byte for byte:

* item 8: the "after" text of A01-A59 replaces the listed main lines after the
  "before" text was checked to be identical; the "前：" / "後：" markers are not
  written.  A60 is not applied (item 2 uses the merged 2/8-C text instead);
* item 2: appendix 2, places 1, 2, 4, 6-9 replace the listed main lines; places
  3 (D⟨T1⟩) and 5 (I⟨T1⟩) follow D49 / I59 after two LFs (anchors of #47
  comment 6435627794); place 10 (§四) is the merged "2／8-C" text;
* items 5, 6 and 26: the fences of appendix 3-5 ("主項 5 的最新完整候選"),
  appendix 6 and "26A：完整新稿" follow R⟨FT1⟩ after two LFs, in that order.

Fence text is used byte for byte; nothing outside the fences is written.

    # write 公理層.md from the R09b blob
    python3 tests/make_j8_approved_delta.py --main-json <7322825419.json> --cont-json <7322817439.json> --write-axiom
    # freeze tests/fixtures/j8-approved-delta.json against the last clause commit
    python3 tests/make_j8_approved_delta.py --main-json ... --cont-json ... --approved-commit <sha>

The comment JSON is the GitHub REST response; only its ``body`` field is read.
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
OUT = ROOT / "tests/fixtures/j8-approved-delta.json"
MAIN_BODY_SHA256 = "3da317554221644767ee05f332055ffc9cf999a4aa4c353179abd96abf5041d8"
CONT_BODY_SHA256 = "a111782f02ba9bcf3afd94221aa69f936944a8805239deef5c57a01e53431df1"
APPROVAL_BODY_SHA256 = "f164921edae113e1fa8dd2bc6e910d55130e49704f6323950ff6a4b6596e2945"
BEFORE_COMMIT = "43d7e01f98515d894cbd3a539391efcb0cc51e7c"
BEFORE_BLOB = "3d30411cc29bd7d0b86a82bcb62d3639388f89bc"
BEFORE_SHA256 = "480708e9b2547b31bd29164bc0310cb69007d9112d6b3bc4376d5c9a7b1bcecd"
AFTER_SHA256 = "febfcbc25e1fa26645b8d67d637371b54ba1f70d15553ef4e14bd5a19ef81ece"
AFTER_BLOB = "bd9a14da888ce2d24665c6932002d7e10e49cf96"
FENCE = re.compile(r"^```text\n(.*?)\n```", re.M | re.S)
# Appendix 2 places: (place, main first line, main last line); None = new clause after `last`.
P2_PLACES = ((1, 956, 969), (2, 1066, 1067), (3, None, 969), (4, 1868, 1869), (5, None, 1884),
             (6, 1911, 1918), (7, 2672, 2682), (8, 2685, 2685), (9, 2700, 2708), (10, 2961, 2966))
FT1_LAST = 1040  # last line of R⟨FT1⟩


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def body(path, pin):
    text = json.loads(Path(path).read_bytes())["body"].replace("\r\n", "\n")
    if hashlib.sha256(text.encode()).hexdigest() != pin:
        sys.exit(f"comment body SHA-256 mismatch: {path}")
    return text


def fence_after(text, marker):
    return FENCE.search(text, text.index(marker)).group(1)


def plan(main, cont, lines):
    """Return edits (item, label, first, last, new_text) in base coordinates."""
    edits = []
    heads = list(re.finditer(r"^\*\*(A\d\d)[^\n]*?\*\*｜L(\d+)(?:–(\d+))?；", cont, re.M))
    assert [h.group(1) for h in heads] == [f"A{i:02d}" for i in range(1, 61)]
    for i, h in enumerate(heads):
        if h.group(1) == "A60":
            continue
        end = heads[i + 1].start() if i + 1 < len(heads) else len(cont)
        fence = FENCE.search(cont, h.start(), end).group(1)
        assert fence.startswith("前：\n") and fence.count("\n\n後：\n") == 1, h.group(1)
        before, after = fence[len("前：\n"):].split("\n\n後：\n")
        lo = int(h.group(2)); hi = int(h.group(3) or lo)
        if before != "\n".join(lines[lo - 1:hi]):
            sys.exit(f"{h.group(1)}: before text differs from main L{lo}-{hi}")
        edits.append((8, h.group(1), lo, hi, after))
    app2 = main[main.index("<summary>附錄2"):main.index("<summary>附錄3–5")]
    for place, lo, hi in P2_PLACES:
        if place == 10:
            text = fence_after(app2, "### 2／8-C")
        else:
            text = fence_after(app2, f"### {place}. ")
        if lo is None:
            edits.append((2, f"P2-{place}", hi + 1, hi, "\n" + text))
        else:
            edits.append((2, f"P2-{place}" + ("(2／8-C)" if place == 10 else ""), lo, hi, text))
    b5 = fence_after(main, "### 主項 5 的最新完整候選")
    b6 = fence_after(main, "<summary>附錄6")
    b26 = fence_after(main, "**26A：完整新稿**")
    assert b5.startswith("R⟨FT2⟩") and b6.startswith("「包樑") and b26.startswith("D⟨FTG1⟩")
    for item, label, text in ((26, "P26 D／I／R⟨FTG1⟩", b26), (6, "P6 包樑", b6), (5, "P5 R⟨FT2⟩", b5)):
        edits.append((item, label, FT1_LAST + 1, FT1_LAST, "\n" + text))
    return edits


def apply(lines, edits):
    out = list(lines)
    # bottom-up; insertions at one point are listed last-first so they end up 5, 6, 26
    for item, label, lo, hi, new in sorted(edits, key=lambda e: (e[2], e[3] >= e[2]), reverse=True):
        if lo <= hi:
            out[lo - 1:hi] = new.split("\n")
        else:
            out[hi:hi] = new.split("\n")
    return "\n".join(out) + "\n"


def delta_blocks(lines, edits, after_text):
    """Reversible blocks: the replaced lines (or anchor line for insertions) with their new text."""
    blocks = []
    ins = [e for e in edits if e[2] > e[3]]
    rep = [e for e in edits if e[2] <= e[3]]
    for item, label, lo, hi, new in rep:
        blocks.append({"item": item, "label": label, "op": "replace", "first": lo, "last": hi,
                       "old": "\n".join(lines[lo - 1:hi]), "new": new})
    groups = {}
    for e in ins:
        groups.setdefault(e[3], []).append(e)
    for anchor, group in groups.items():
        group = sorted(group, key=lambda e: {5: 0, 6: 1, 26: 2}.get(e[0], 0))
        old = lines[anchor - 1]
        new = old + "\n" + "\n".join(e[4] for e in group)
        blocks.append({"item": [e[0] for e in group] if len(group) > 1 else group[0][0],
                       "label": "／".join(e[1] for e in group), "op": "append", "first": anchor, "last": anchor,
                       "old": old, "new": new})
    blocks.sort(key=lambda b: b["first"])
    for b in blocks:
        if after_text.count(b["new"]) != 1:
            sys.exit(f"{b['label']}: new text is not unique in the result")
    return blocks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--main-json", required=True)
    ap.add_argument("--cont-json", required=True)
    ap.add_argument("--write-axiom", action="store_true")
    ap.add_argument("--approved-commit")
    args = ap.parse_args()
    main_body = body(args.main_json, MAIN_BODY_SHA256)
    cont_body = body(args.cont_json, CONT_BODY_SHA256)
    base = subprocess.run(["git", "cat-file", "blob", BEFORE_BLOB], cwd=ROOT, capture_output=True, check=True).stdout
    assert hashlib.sha256(base).hexdigest() == BEFORE_SHA256 and base.endswith(b"\n")
    lines = base.decode()[:-1].split("\n")
    edits = plan(main_body, cont_body, lines)
    after = apply(lines, edits).encode()
    if hashlib.sha256(after).hexdigest() != AFTER_SHA256 or blob(after) != AFTER_BLOB:
        sys.exit("result fingerprint differs from the pinned approved text")
    if args.write_axiom:
        AXIOM.write_bytes(after)
    if args.approved_commit:
        committed = subprocess.run(["git", "show", f"{args.approved_commit}:公理層.md"], cwd=ROOT,
                                   capture_output=True, check=True).stdout.replace(b"\r\n", b"\n")
        if committed != after:
            sys.exit("approved commit does not hold the approved bytes")
        blocks = delta_blocks(lines, edits, after.decode())
        text = after.decode()
        for b in reversed(blocks):
            text = text.replace(b["new"], b["old"], 1)
        if text.encode() != base:
            sys.exit("reverse application does not restore the R09b blob")
        delta = {
            "schema": "j8-approved-delta/1", "beforeCommit": BEFORE_COMMIT, "approvedCommit": args.approved_commit,
            "beforeBlob": BEFORE_BLOB, "approvedBlob": AFTER_BLOB, "beforeSha256": BEFORE_SHA256,
            "approvedSha256": AFTER_SHA256,
            "sourceComments": ["https://github.com/ZhiQiYang/geometry-axiom/issues/508#issuecomment-7322825419",
                               "https://github.com/ZhiQiYang/geometry-axiom/issues/508#issuecomment-7322817439"],
            "sourceCommentBodySha256": [MAIN_BODY_SHA256, CONT_BODY_SHA256],
            "approvalComment": "https://github.com/ZhiQiYang/geometry-axiom/issues/508#issuecomment-7324188112",
            "approvalCommentBodySha256": APPROVAL_BODY_SHA256,
            "approvedItems": [2, 5, 6, 8, 26],
            "blocks": blocks,
        }
        OUT.write_text(json.dumps(delta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"edits": len(edits), "afterSha256": AFTER_SHA256, "afterBlob": AFTER_BLOB}))


if __name__ == "__main__":
    main()
