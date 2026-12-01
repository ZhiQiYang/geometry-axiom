"""Run the original legacy export against a cold, local partial clone."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import native_registry

def git(root, *args, env=None):
    return subprocess.check_output(['git', '-C', str(root), *args], env=env, stderr=subprocess.PIPE)

def verify():
    with tempfile.TemporaryDirectory(prefix='a1-registry-archive-') as scratch:
        work = Path(scratch)
        origin = work / 'source'
        cold = work / 'cold'
        origin.mkdir()
        git(origin, 'init', '-q')
        git(origin, 'config', 'user.name', 'Fixture')
        git(origin, 'config', 'user.email', 'fixture@example.invalid')
        git(origin, 'config', 'uploadpack.allowFilter', 'true')
        git(origin, 'config', 'uploadpack.allowAnySHA1InWant', 'true')
        (origin / 'tests').mkdir()
        (origin / 'tests/run_all.expected.json').write_text('{"suites":{"snapshot":{"count":1}}}')
        (origin / 'tests/run_all.py').write_text(
            "import json\nfrom types import SimpleNamespace\nfrom pathlib import Path\n"
            "def load_expected(): return json.loads(Path('tests/run_all.expected.json').read_text()), None\n"
            "def build_suites():\n"
            "    assert not Path('tests/omit.dat').exists(), 'ARCHIVE_WRONG_ATTRIBUTE_SNAPSHOT'\n"
            "    pin = Path('tests/version.txt').read_text().strip()\n"
            "    assert len(pin) == 40 and all(c in '0123456789abcdef' for c in pin), 'ARCHIVE_COMMIT_SUBSTITUTION'\n"
            "    return [SimpleNamespace(name='snapshot', cmd=None, label='tests/run_all.py', revision=pin)]\n")
        (origin / 'tests/version.txt').write_text('$Format:%H$')
        (origin / 'tests/omit.dat').write_text('omit via the historical attribute rule')
        (origin / '.gitattributes').write_text('tests/omit.dat export-ignore\ntests/version.txt export-subst\n')
        (origin / 'unrelated').mkdir()
        (origin / 'unrelated/other.dat').write_text('unrelated object must stay remote')
        git(origin, 'add', '.')
        git(origin, 'commit', '-qm', 'legacy fixture')
        sha = git(origin, 'rev-parse', 'HEAD').decode().strip()
        unrelated = git(origin, 'rev-parse', 'HEAD:unrelated/other.dat').decode().strip()
        git(work, 'clone', '--quiet', '--filter=blob:none', '--no-checkout', '--depth=1', origin.as_uri(), str(cold))
        original_sha = git(cold, 'rev-parse', 'HEAD').decode().strip()
        assert original_sha == sha
        (cold / '.gitattributes').write_text('tests/version.txt export-ignore\n')
        def present():
            # Query only the local object database, without initiating a fetch.
            return unrelated in git(cold, 'cat-file', '--batch-all-objects',
                                    '--batch-check=%(objectname)').decode().splitlines()
        assert not present(), 'R386_FIXTURE_REQUIRES_ABSENT_UNRELATED_BLOB'
        records = native_registry.legacy_execution_from_git(cold, sha)
        assert records['snapshot']['execution']['revision'] == sha, 'R386_HISTORICAL_REVISION'
        assert not present(), 'R386_HISTORICAL_ARCHIVE_FETCHED_UNRELATED_BLOB'
        print('R386_HISTORICAL_REVISION and R386_HISTORICAL_ARCHIVE_FETCHED_UNRELATED_BLOB checks passed')
if __name__ == '__main__':
    verify()
