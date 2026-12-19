"""由固定基底的真實 Git blob 封存舊 reader；不生成驗收收據。"""
import base64
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BASE = '1f0716dfaa74ca86ad607e08e6e6a1016c7284cf'
ENTRY = 'geometry-web/project-store.js'
OUT = ROOT / 'tests/fixtures/h6-reader-1f0716df.json'
REQUIRE = re.compile(r'require\([\x22\x27]([^\x22\x27]+)[\x22\x27]\)')


def resolve(parent, relative):
    if not relative.startswith('.'):
        raise AssertionError('H6_READER_NONLOCAL_REQUIRE:' + relative)
    parts = []
    for part in (PurePosixPath(parent).parent / relative).parts:
        if part == '..':
            if not parts:
                raise AssertionError('H6_READER_PATH_ESCAPE')
            parts.pop()
        elif part != '.':
            parts.append(part)
    name = '/'.join(parts)
    return name if name.endswith('.js') else name + '.js'


def main():
    pending, files, blobs = [ENTRY], {}, {}
    while pending:
        name = pending.pop()
        if name in files:
            continue
        data = subprocess.check_output(['git', 'show', BASE + ':' + name], cwd=ROOT)
        source = data.decode('utf-8', errors='strict')
        files[name] = source
        blobs[name] = hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest()
        for dep in REQUIRE.findall(source):
            pending.append(resolve(name, dep))
    decoded = json.dumps(files, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    fixture = {'schema': 'h6-pinned-project-reader/1', 'base': BASE, 'entry': ENTRY,
               'decodedBytes': len(decoded), 'decodedSha256': hashlib.sha256(decoded).hexdigest(),
               'gitBlobs': dict(sorted(blobs.items())),
               'gzipBase64': base64.b64encode(gzip.compress(decoded, mtime=0)).decode('ascii')}
    OUT.write_text(json.dumps(fixture, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({k: v for k, v in fixture.items() if k != 'gzipBase64'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
