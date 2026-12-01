from pathlib import Path
p = Path('tests/native_registry.py')
orig = b"'archive', '--format=tar', sha"
new = b"'--attr-source=' + sha, 'archive', '--worktree-attributes', '--format=tar', sha"
data = p.read_bytes()
assert data.count(orig) == 1
p.write_bytes(data.replace(orig,new))
