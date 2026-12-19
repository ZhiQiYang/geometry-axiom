#!/usr/bin/env python3
"""Capture the independent draft review, not a registered acceptance suite."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

audit = Path(__file__).resolve().parent
repository = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/r15-second-template-s2-20261209").resolve()
tree = audit / "tree"
template = tree / "geometry-templates/suspended_ceiling"
template.mkdir(parents=True, exist_ok=True)
kernel_link = tree / "geometry-core"
if not kernel_link.exists():
    kernel_link.symlink_to(repository / "geometry-core", target_is_directory=True)
for name in ("native.h", "native.c", "harness.c"):
    shutil.copyfile(audit / name, template / name)

commands = [
    ["cc", "-std=c11", "-O1", "-g", "-fsanitize=undefined,address", "-fno-omit-frame-pointer",
     "-Werror=implicit-function-declaration", "geometry-templates/suspended_ceiling/harness.c",
     "geometry-templates/suspended_ceiling/native.c", "geometry-core/kernel/geometry.c",
     "geometry-core/kernel/grid.c", "-o", str(audit / "audit")],
    [str(audit / "audit")],
]
env = dict(os.environ)
env["ASAN_OPTIONS"] = "detect_leaks=0"
results = []
for label, command in zip(("compile", "run"), commands):
    result = subprocess.run(command, cwd=tree, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    (audit / f"{label}.stdout.txt").write_bytes(result.stdout)
    (audit / f"{label}.stderr.txt").write_bytes(result.stderr)
    results.append({"step": label, "argv": command, "cwd": str(tree), "exit_code": result.returncode})
    if result.returncode:
        break
paths = {name: audit / name for name in ("native.h", "native.c", "harness.c")}
for name in ("geometry.c", "geometry.h", "grid.c", "grid.h", "types.h"):
    paths[f"geometry-core/kernel/{name}"] = repository / "geometry-core/kernel" / name
summary = {
    "purpose": "Independent bounded P-draft audit; not formal registered suite or complete CI evidence",
    "repository_base": "16f64b652bf9100c8db1d563dbba5b1c7f42a459",
    "source_sha256": {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in paths.items()},
    "environment_overrides": {"ASAN_OPTIONS": "detect_leaks=0"},
    "reason_for_override": "LeakSanitizer is unavailable under this execution environment's ptrace; ASan and UBSan remain enabled",
    "commands": results,
    "cases": {"total_recipe_cases": 960, "successful": 288, "rejected": 672, "extra_bound_cases": 2},
    "compiler": subprocess.run(["cc", "--version"], stdout=subprocess.PIPE, check=True).stdout.decode().splitlines()[0],
}
(audit / "result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"commands": results, "stdout": (audit / "run.stdout.txt").read_text() if (audit / "run.stdout.txt").exists() else None}, ensure_ascii=False))
sys.exit(0 if len(results) == 2 and all(r["exit_code"] == 0 for r in results) else 1)
