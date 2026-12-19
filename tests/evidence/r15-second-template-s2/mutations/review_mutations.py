"""Independent R15 review: ordinary oracle failures from compiled P mutations.

Each phase uses a fresh isolated copy and the unchanged checked-in test method.
Source/command/stdout/stderr evidence is retained; compile errors and crashes
are explicitly refused as a semantic kill.
"""
from datetime import datetime, timezone
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path('/tmp/r15-second-template-s2-20261209')
OUT = Path('/tmp/r15-research/mutations')
PROVIDER = 'geometry-templates/suspended_ceiling/native.c'
TEST = 'tests/test_r15_suspended_ceiling_native.py'
FILES = (
    'geometry-core/kernel/types.h', 'geometry-core/kernel/geometry.h',
    'geometry-core/kernel/geometry.c', 'geometry-core/kernel/grid.h',
    'geometry-core/kernel/grid.c', 'geometry-templates/suspended_ceiling/native.h',
    PROVIDER, 'tests/r15_suspended_ceiling_native_harness.c',
    TEST, 'tests/fixtures/r15_suspended_ceiling_native.json',
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    sources = {name: (ROOT/name).read_bytes() for name in FILES}
    source = sources[PROVIDER].decode('utf-8')
    token = 'across[i].index%(int64_t)rules->main_every'
    assert source.count(token) == 3, 'mutation exact-three modulo precondition'
    world_token = '    member->local=local; member->world=(GeoSegment3){wa,wb}; member->span=span;'
    assert source.count(world_token) == 1, 'mutation exact-one world assignment'
    commit_token = '    *out=candidate;'
    assert source.count(commit_token) == 1, 'mutation exact-one candidate publish'
    mutations = (
        ('main-every-fixed-two', source.replace(token, 'across[i].index%2'),
         'test_rectangle_1200_all_members_and_bom'),
        ('world-x-plus-one', source.replace(world_token, '    wa.x+=1; wb.x+=1;\n'+world_token),
         'test_translated_face_and_rotated_world_frame'),
        ('bom-total-plus-one', source.replace(commit_token, '    candidate.bom[0].total_span+=1;\n'+commit_token),
         'test_square_600_all_members_and_bom'),
    )
    summary = {'schema': 'r15-independent-semantic-mutations/1',
               'utc': datetime.now(timezone.utc).isoformat(),
               'head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
               'sources': {name: sha(raw) for name, raw in sources.items()},
               'mutations': []}
    (OUT/'source-manifest.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
    for label, changed, method in mutations:
        directory = OUT/label
        directory.mkdir(parents=True, exist_ok=True)
        (directory/'mutation.diff').write_text(''.join(difflib.unified_diff(
            source.splitlines(True), changed.splitlines(True),
            fromfile='a/'+PROVIDER, tofile='b/'+PROVIDER)), encoding='utf-8')
        record = {'label': label, 'test': 'SuspendedCeilingNative.'+method,
                  'originalSha256': sha(sources[PROVIDER]),
                  'mutantSha256': sha(changed.encode()), 'phases': []}
        for phase, text, expected in (('baseline', source, 0), ('mutant', changed, 1), ('restored', source, 0)):
            stage = directory/phase
            installation = stage/'source'
            for relative, raw in sources.items():
                target = installation/relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(text.encode() if relative == PROVIDER else raw)
            env = dict(os.environ, GEO_R15_NATIVE_EVIDENCE=str(stage/'native-commands.json'))
            command = [sys.executable, '-B', str(installation/TEST), record['test']]
            child = subprocess.run(command, cwd=installation, env=env, text=True,
                                   capture_output=True, timeout=60)
            (stage/'stdout.txt').write_text(child.stdout, encoding='utf-8')
            (stage/'stderr.txt').write_text(child.stderr, encoding='utf-8')
            result = {'phase': phase, 'command': command, 'cwd': str(installation),
                      'returncode': child.returncode, 'expected': expected,
                      'providerSha256': sha((installation/PROVIDER).read_bytes()),
                      'testSha256': sha((installation/TEST).read_bytes())}
            (stage/'result.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
            assert child.returncode == expected, (label, phase, child.returncode, child.stdout, child.stderr)
            commands = json.loads((stage/'native-commands.json').read_text())
            assert len(commands['commands']) >= 6, (label, phase, commands)
            assert all(item['returncode'] == 0 for item in commands['commands']), (
                'compile/link/client failure is not a semantic kill', label, phase, commands)
            assert all(item['stderr'] == '' for item in commands['commands']), (
                'unexpected compiler/client diagnostic', label, phase, commands)
            if expected:
                assert 'R15_NATIVE_FULL_ORACLE: coordinates, roles, provenance, supports and BOM' in child.stderr
                assert 'FAILED (failures=1)' in child.stderr
                assert 'ERROR:' not in child.stderr and 'errors=' not in child.stderr
            else:
                assert '\nOK\n' in child.stderr
            result['allCompileLinkClientCommandsSucceeded'] = True
            result['ordinaryOracleFailure'] = expected == 1
            record['phases'].append(result)
            print(json.dumps({'mutation': label, **result}, sort_keys=True), flush=True)
        assert record['phases'][0]['providerSha256'] == record['phases'][2]['providerSha256']
        record['sequence'] = [item['returncode'] for item in record['phases']]
        summary['mutations'].append(record)
    assert all((ROOT/name).read_bytes() == raw for name, raw in sources.items()), 'workspace sources changed during independent review'
    (OUT/'summary.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
    print('R15_INDEPENDENT_MUTATIONS_OK count=3 sequences=0/1/0,0/1/0,0/1/0', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
