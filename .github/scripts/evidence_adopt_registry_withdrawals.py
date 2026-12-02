"""L2 canvas／staging 具名撤回；只改私有複本，不碰工作區。"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
CASES = [
  {
    "id": "L2_CANVAS_SAFE_DESTINATION",
    "path": "geometry-web/canvas_registry.js",
    "before": "      if(info)requireThat(!info.isSymbolicLink()&&(index===parts.length-1?info.isFile():info.isDirectory()),",
    "after": "      if(false)requireThat(!info.isSymbolicLink()&&(index===parts.length-1?info.isFile():info.isDirectory()),",
    "marker": "L2_CANVAS_WRITE_CANNOT_FOLLOW_SYMLINK",
    "command": [
      "node",
      "--test",
      "--test-name-pattern",
      "^L2_CANVAS_NEW_IMPORT_DESTINATION_REJECTS_SYMLINKS$",
      ".github/scripts/test_l2_canvas_import.cjs"
    ]
  },
  {
    "id": "L2_CANVAS_FINAL_FULL_LOAD",
    "path": "geometry-web/canvas_registry.js",
    "before": "  return writeImport(root,writes,()=>{load(root);requireThat(gitHead(root)===head,'L2_CANVAS_BATCH_HEAD');return results;});",
    "after": "  return writeImport(root,writes,()=>{requireThat(gitHead(root)===head,'L2_CANVAS_BATCH_HEAD');return results;});",
    "marker": "L2_CANVAS_INCOMPLETE_BATCH_REJECTED",
    "command": [
      "node",
      "--test",
      "--test-name-pattern",
      "^L2_CANVAS_FINAL_VALIDATION_ROLLS_BACK_ALL_IMPORTS$",
      ".github/scripts/test_l2_canvas_import.cjs"
    ]
  },
  {
    "id": "L2_CANVAS_ATOMIC_ROLLBACK",
    "path": "geometry-web/canvas_registry.js",
    "before": "  return writeImport(root,writes,()=>{load(root);requireThat(gitHead(root)===head,'L2_CANVAS_BATCH_HEAD');return results;});",
    "after": "  for(const [relative,raw]of writes){const file=path.join(root,relative);fs.mkdirSync(path.dirname(file),{recursive:true});fs.writeFileSync(file,raw);}load(root);return results;",
    "marker": "L2_CANVAS_FINAL_FAILURE_ROLLBACK",
    "command": [
      "node",
      "--test",
      "--test-name-pattern",
      "^L2_CANVAS_FINAL_VALIDATION_ROLLS_BACK_ALL_IMPORTS$",
      ".github/scripts/test_l2_canvas_import.cjs"
    ]
  },
  {
    "id": "L2_CANVAS_REAL_HEAD",
    "path": "geometry-web/canvas_registry.js",
    "before": "    requireThat(prepared.result.executionSha===head&&prepared.result.headSha===head,'L2_CANVAS_BATCH_HEAD',request.id);",
    "after": "    /* named withdrawal: omit actual checkout binding */",
    "marker": "L2_CANVAS_UNMEASURED_HEAD_REJECTED",
    "command": [
      "node",
      "--test",
      "--test-name-pattern",
      "^L2_CANVAS_EXECUTION_MUST_MATCH_REAL_CHECKOUT$",
      ".github/scripts/test_l2_canvas_import.cjs"
    ]
  },
  {
    "id": "L2_CANVAS_EXPLICIT_STALE_READ",
    "path": "geometry-web/canvas_registry.js",
    "before": "  return load(root,{allowCandidates:true,measurementIds:ids});",
    "after": "  return load(root,{allowCandidates:true});",
    "marker": "L2_CANVAS_NAMED_STALE_SOURCE_CAN_BE_REMEASURED",
    "command": [
      "node",
      "--test",
      "--test-name-pattern",
      "^L2_CANVAS_STALE_SOURCE_ONLY_EXPLICIT_MEASUREMENT$",
      ".github/scripts/test_l2_canvas_import.cjs"
    ]
  },
  {
    "id": "L2_STAGE_ARCHITECTURE_FINAL_GATE",
    "path": ".github/scripts/evidence_adopt_stage.py",
    "before": "checks = [_registry_check(core, context, trusted, logs), mutation_check, architecture_check, head_check]",
    "after": "checks = [_registry_check(core, context, trusted, logs), mutation_check, head_check]",
    "marker": "P536L2_ORIGINAL_ARCHITECTURE_REQUIRED",
    "command": [
      "<python>",
      "-B",
      ".github/scripts/test_evidence_adopt_stage.py"
    ]
  },
  {
    "id": "L2_CANVAS_WRITER_DERIVED_BYTES",
    "path": ".github/scripts/evidence_adopt_canvas_payload.py",
    "before": "core.require(row.get('mode') == '100644' and row.get('content') == expected[row['path']],",
    "after": "core.require(row.get('mode') == '100644',",
    "marker": "P536L2_WRITER_COST_FROM_ORIGINAL_ONLY",
    "command": [
      "<python>",
      "-B",
      ".github/scripts/test_evidence_adopt_canvas_payload.py"
    ]
  },
  {
    "id": "L2_CANVAS_WRITER_SOURCE_HEAD",
    "path": ".github/scripts/evidence_adopt_canvas_payload.py",
    "before": "R.moduleSourceHash(p.sourceRoot,p.before.execution.module)",
    "after": "manifest.module_sha256",
    "marker": "P536L2_WRITER_SOURCE_HEAD_CLOSURE_REQUIRED",
    "command": [
      "<python>",
      "-B",
      ".github/scripts/test_evidence_adopt_canvas_payload.py"
    ]
  }
]

FILES = (
    '.github/scripts/evidence_adopt.py',
    '.github/scripts/evidence_adopt_actions.py',
    '.github/scripts/evidence_adopt_stage.py',
    '.github/scripts/evidence_adopt_canvas_payload.py',
    '.github/scripts/test_evidence_adopt_stage.py',
    '.github/scripts/test_evidence_adopt_sources_hardening.py',
    '.github/scripts/test_evidence_adopt_canvas_payload.py',
    '.github/scripts/test_l2_canvas_import.cjs',
    'geometry-web/canvas_registry.js', 'geometry-web/cdp_floor.js',
    'tests/architecture_contract.py',
)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    results = []
    with tempfile.TemporaryDirectory(prefix='l2-registry-withdrawals-') as temporary:
        root = Path(temporary)
        for name in FILES:
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        for case in CASES:
            path = root / case['path']
            original = path.read_bytes()
            before, after = case['before'].encode(), case['after'].encode()
            if original.count(before) != 1:
                raise ValueError('撤回片段必須唯一：' + case['id'])
            codes, logs = [], []
            try:
                for phase in ('before', 'removed', 'restored'):
                    path.write_bytes(original.replace(before, after) if phase == 'removed' else original)
                    argv = [sys.executable if part == '<python>' else part for part in case['command']]
                    if argv[0] == 'node':
                        argv.insert(2, '--test-reporter=tap')
                    completed = subprocess.run(argv, cwd=root, capture_output=True, timeout=120)
                    log = completed.stdout + completed.stderr
                    stem = case['id'] + '-' + phase
                    (out / (stem + '.stdout')).write_bytes(completed.stdout)
                    (out / (stem + '.stderr')).write_bytes(completed.stderr)
                    codes.append(completed.returncode)
                    logs.append({'phase': phase, 'exit_code': completed.returncode,
                                 'stdout_sha256': hashlib.sha256(completed.stdout).hexdigest(),
                                 'stderr_sha256': hashlib.sha256(completed.stderr).hexdigest()})
                    if phase == 'removed':
                        text = log.decode('utf-8', 'replace')
                        failed = ('AssertionError' in text and 'not ok' in text) if argv[0] == 'node' else ('FAIL:' in text and 'AssertionError' in text and 'ERROR:' not in text)
                        if not failed or case['marker'] not in text or any(x in text for x in ('SyntaxError', 'MODULE_NOT_FOUND')):
                            raise AssertionError('未紅在指定具名斷言：' + case['id'])
                if codes != [0, 1, 0]:
                    raise AssertionError((case['id'], codes))
            finally:
                path.write_bytes(original)
            results.append({**case, 'source_sha256': hashlib.sha256(original).hexdigest(),
                            'exit_codes': codes, 'logs': logs})
            print(case['id'] + ' 0/1/0 ' + case['marker'], flush=True)
    (out / 'results.json').write_text(json.dumps({'schema':'geometry-l2-local-registry-withdrawals/1',
                                                'synthetic_only': True, 'cases': results}, ensure_ascii=False, indent=2) + '\n')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
