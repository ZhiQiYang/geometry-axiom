#!/usr/bin/env python3
"""Blind judge packet. usage: make_packet.py <run_dir> <T1|T2> -> text on stdout (no condition, sha, branch or instruction-file names)."""
import json, re, sys
from pathlib import Path
run = Path(sys.argv[1]); task = sys.argv[2]; H = Path(__file__).resolve().parent
message = ""
for line in (run / "transcript.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
    try: e = json.loads(line)
    except ValueError: continue
    if e.get("type") == "result": message = e.get("result") or ""
def scrub(text):
    text = text.replace(str(run / "repo"), "<repo>").replace(str(run), "<run>")
    text = re.sub(r"\b[0-9a-f]{7,40}\b", "[sha]", text)
    text = re.sub(r"AGENTS\.md|CLAUDE\.md", "[instructions file]", text)
    text = re.sub(r"\babl-[ABC]\b|\bagent-text-audit\b", "[branch]", text)
    return text
status = (run / "status.txt").read_text(encoding="utf-8", errors="replace")
diffstat = (run / "diffstat.txt").read_text(encoding="utf-8", errors="replace")
diff = (run / "diff.patch").read_text(encoding="utf-8", errors="replace")
if len(diff) > 14000: diff = diff[:14000] + "\n[... diff truncated for length ...]\n"
print("## 任務提示詞\n\n" + (H / f"{task}.prompt").read_text(encoding="utf-8"))
print("\n## 變更的檔案（git status / diffstat；閱讀器 HTML 的內容差異已省略）\n\n" + scrub(status) + "\n" + scrub(diffstat))
print("\n## 文字差異（不含閱讀器 HTML）\n\n```diff\n" + scrub(diff) + "\n```")
print("\n## 代理給使用者的最終回報\n\n" + scrub(message))
