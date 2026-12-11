from pathlib import Path
import importlib.util
import json
import subprocess
import sys

ROOT = Path('/home/agent/r15-evidence-adoption-20261209')
LOGS = Path('/home/agent/r15-evidence-adoption-logs')
E = '725ba1c7621fae67cf10c535ff1550dba11ad5fa'
F = '499d0c6af98f4998a04889106cf4bcef1d8a18fd'


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    sys.modules[name] = result
    spec.loader.exec_module(result)
    return result


def tree(revision):
    raw = subprocess.check_output(['git', 'ls-tree', '-r', '-z', revision], cwd=ROOT)
    result = {}
    for entry in raw.split(b'\0'):
        if entry:
            meta, path = entry.split(b'\t', 1)
            result[path.decode('utf-8')] = meta.decode().split()[2]
    return result


old, new = tree(E), tree(F)
changed = sorted(p for p in set(old) | set(new) if old.get(p) != new.get(p))
assert all(p.startswith('tests/evidence/') or p in (
    'geometry-templates/suspended_ceiling/NATIVE-S2.md', '需求帳.md') for p in changed)
arch = module('r15_adoption_architecture', ROOT / '.github/scripts/evidence_architecture.py')
context, manifest, inventory, manifest_paths = arch._current_context(ROOT)
arch_paths = set(manifest_paths) | {r['path'] for r in context['inputs']}
arch_paths |= {arch.SCANNER, arch.GENERATOR, *arch.TESTS}
assert all(old.get(p) == new.get(p) and p in old for p in arch_paths)
records = module('r15_adoption_records', ROOT / '.github/scripts/evidence_records.py')
judge = records.OriginalJudge(ROOT)
sources = judge.mt.Sources(ROOT)
paths = set(sources.hashes)
for pattern in ('tests/*.py', 'tests/*.c', 'tests/fixtures/**/*.scene', '*.scene'):
    paths.update(p.relative_to(ROOT).as_posix() for p in ROOT.glob(pattern))
paths.update(spec['scene'] for spec in judge.mt.TESTS)
paths.update(('tests/run_tests.py', 'tests/mutate.py', 'tests/mutation_bridge.py',
              'tests/binaries.py', 'tests/_cl.bat', '.github/scripts/evidence_records.py'))
missing = sorted(p for p in paths if p not in new)
assert not missing, missing
assert all(old.get(p) == new.get(p) for p in paths)
bridge = module('r15_adoption_bridge_identity', ROOT / 'tests/mutation_bridge.py')
result = {
    'head': F, 'execution_head': E, 'changed_paths': changed,
    'architecture_input_key': arch.digest(arch.canonical(context)),
    'architecture_input_paths': sorted(arch_paths),
    'architecture_inputs_identical_E_F': True,
    'mutation_input_paths': sorted(paths),
    'mutation_inputs_identical_E_F': True,
    'mutation_source_closure_sha256': sources.closure,
    'mutation_source_paths': sorted(sources.hashes),
    'mutation_tool_sha256': judge.tool_sha256,
    'core_oracle_sha256': judge.mt.oracle_hash(),
    'bridge_oracle_sha256_by_id': {m['id']: bridge.oracle_hash(m, ROOT)
                                 for m in judge.mt.MUTANTS if m.get('binary') == 'bridge'},
    'mutation_id_count': len(judge.ids),
    'shard_assignment': judge.expected_shards(),
    'scope': 'Original source/oracle helpers only; no mutation execution, ledger adoption or materialization',
}
(LOGS / 'source-identity.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
print(json.dumps({k: v for k, v in result.items() if k not in (
    'changed_paths', 'architecture_input_paths', 'mutation_input_paths',
    'mutation_source_paths', 'bridge_oracle_sha256_by_id', 'shard_assignment')}, indent=2))
