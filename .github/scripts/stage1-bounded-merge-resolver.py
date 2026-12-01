import ast
import re
import subprocess
from pathlib import Path


def checked_text(path):
    data = path.read_bytes()
    assert b'\r' not in data, f'unexpected line endings in {path}'
    return data.decode('utf-8')


def resolve_file(path, handler):
    source = checked_text(path)
    markers = re.compile(r'^<<<<<<< HEAD\n(.+?)^=======\n(.+?)^>>>>>>> [0-9a-f]{40}\n',
                         re.MULTILINE | re.DOTALL)
    result, count = markers.subn(lambda m: handler(m.group(1), m.group(2)), source)
    assert count == 1 and not re.search(r'^(<<<<<<<|=======|>>>>>>>)', result, re.MULTILINE), path
    return result


def backlog(ours, theirs):
    assert ours.startswith('## 2026-11-28 Z7／X1-S1：R02 正式鋪排接 R03')
    assert theirs.startswith('## 2026-11-27 issue #461 R1：派生宿主 A1 v3 與 A2 交接')
    assert '## ' not in ours[3:] and '## ' not in theirs[3:]
    return theirs.rstrip('\n') + '\n\n' + ours


def runner(ours, theirs):
    expression = re.compile(r'^        fragment_additions = \((?P<terms>[A-Z0-9_ |\n]+)\)\n', re.MULTILINE)
    local, upstream = [expression.search(part) for part in (ours, theirs)]
    assert local and upstream and local.start() == 0 and upstream.end() == len(theirs)
    def names(match):
        terms = [n.strip() for n in match['terms'].split('|')]
        assert all(re.fullmatch(r'[A-Z0-9]+_ADDED_SUITES', n) for n in terms) and len(terms) == len(set(terms))
        return terms
    left, right = names(local), names(upstream)
    features = set(left) - set(right)
    assert features in ({'X1_ADDED_SUITES'}, {'U1_ADDED_SUITES'}), features
    assert set(right) - set(left) == {'A1V4_ADDED_SUITES'}
    assert "verified = native_registry.timing_profile(run_all.ROOT)['added']" in theirs[:upstream.start()]
    # Keep the target declaration and add the one independently measured PR group.
    declaration = upstream.group(0)[:-2] + ' | ' + next(iter(features)) + ')\n'
    return theirs[:upstream.start()] + declaration + ours[local.end():]


def assertions(text):
    tree = ast.parse(text)
    case = next(item for item in ast.walk(tree) if isinstance(item, ast.FunctionDef)
                and item.name == 'test_workspace_historical_budget')
    return {node.value for node in ast.walk(case) if isinstance(node, ast.Constant)
            and isinstance(node.value, str) and re.fullmatch('[A-Z0-9_]{8,}', node.value)}


def resolve(pr, conflicts):
    tests = 'tests/test_unittest_runner.py'
    expected = {'501': {'BACKLOG.md', tests}, '521': {tests}}
    assert set(conflicts) == expected[pr], conflicts
    for name in conflicts:
        path = Path(name)
        result = resolve_file(path, backlog if name == 'BACKLOG.md' else runner)
        if name == tests:
            for stage in ('2', '3'):
                side = subprocess.check_output(['git','show',f':{stage}:{name}']).decode('utf-8')
                missing = assertions(side) - assertions(result)
                assert not missing, f'missing guards from stage {stage}: {missing}'
        path.write_bytes(result.encode('utf-8'))
        subprocess.run(['git','add','--',name], check=True)
