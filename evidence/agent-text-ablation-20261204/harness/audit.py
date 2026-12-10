#!/usr/bin/env python3
"""Leak / usage audit of one run's stream-json transcript. usage: audit.py <run_dir> -> JSON."""
import json, re, sys
from pathlib import Path
run = Path(sys.argv[1]); repo = str(run / "repo") + "/"
WATCH = ["AGENTS.md", "CLAUDE.md", "tests/WINDOWS.md", "tests/CI-AND-MERGE.md", "geometry-web/docs/APP-RUNBOOK.md",
         "geometry-guide/READER-BUILD.md", "geometry-guide/PRODUCT-VISION.md", "需求帳.md", "決策佇列.md", "BACKLOG.md",
         "公理層.md", "tests/README.md", "ARCHITECTURE.md", "RISKS.md", "tests/test_agent_text_contract.py",
         "geometry-guide/sync_axiom_reader.py", "tests/INTEGRATION-GATES.md", "tests/MUTATION-EVIDENCE.md"]
init = {}; opened = {}; tools = {}; bash = []; result = {}
def note(path, how):
    path = path.replace(repo, "").lstrip("./")
    opened.setdefault(path, set()).add(how)
for line in (run / "transcript.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
    try: e = json.loads(line)
    except ValueError: continue
    if e.get("type") == "system" and e.get("subtype") == "init":
        init = {"model": e.get("model"), "tools": e.get("tools"), "mcp": [m.get("name") for m in e.get("mcp_servers", [])],
                "permissionMode": e.get("permissionMode"), "skills_listed": len(e.get("skills") or [])}
    elif e.get("type") == "assistant":
        for b in e["message"].get("content", []):
            if b.get("type") != "tool_use": continue
            name = b["name"]; arg = b.get("input", {}); tools[name] = tools.get(name, 0) + 1
            if name == "Read": note(arg.get("file_path", ""), "Read")
            elif name in ("Edit", "Write"): note(arg.get("file_path", ""), name)
            elif name == "Grep" and arg.get("path"): note(arg["path"], "Grep")
            elif name == "Bash":
                cmd = arg.get("command", ""); bash.append(cmd)
                for w in WATCH:
                    if re.search(r"(?<![\w/.-])" + re.escape(w) + r"(?![\w-])", cmd): note(w, "Bash")
    elif e.get("type") == "result":
        result = {"cost_usd": e.get("total_cost_usd"), "turns": e.get("num_turns"), "duration_s": round((e.get("duration_ms") or 0) / 1000),
                  "denials": [d.get("tool_input", {}).get("command", d.get("tool_name")) for d in e.get("permission_denials", [])][:12],
                  "is_error": e.get("is_error"), "subtype": e.get("subtype")}
print(json.dumps({"init": init, "tool_counts": tools,
                  "watched_opened": {w: sorted(opened[w]) for w in WATCH if w in opened},
                  "all_read_paths": sorted(p for p, how in opened.items() if "Read" in how or "Grep" in how)[:60],
                  "bash_commands": len(bash), "result": result,
                  "root_instruction_sha256": (run / "root-instruction.sha256").read_text().strip(),
                  "root_instruction_bytes": (run / "root-instruction.txt").stat().st_size}, ensure_ascii=False, indent=1))
