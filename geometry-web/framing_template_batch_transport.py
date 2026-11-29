"""W8 native batch transport. Private files only; no geometry in Python."""
import json
from pathlib import Path
import re
import tempfile

from framing_template_transport import MAX_BYTES, _pairs, _constant, _strings, _u32, _key


def request(body, ask_bridge, *, mode):
    try:
        if mode not in ('preview', 'confirm', 'cancel') or type(body) is not bytes or not 0 < len(body) <= MAX_BYTES:
            raise ValueError('需 1 MiB 內完整批次 JSON')
        value = json.loads(body.decode('utf-8'), object_pairs_hook=_pairs, parse_constant=_constant)
        _strings(value)
        if type(value) is not dict:
            raise ValueError('整批資料必須是物件')
        if mode != 'preview':
            if set(value) != {'token', 'ownerKey'} or not _u32(value['token']) or value['token'] == 0 or not _key(value['ownerKey']):
                raise ValueError('需完整候選 token 與擁有碼')
            return ask_bridge(f"framing-template-batch-{mode} {value['token']} {value['ownerKey']}")
        if set(value) != {'schema', 'expectedRevision', 'contextKey', 'definitionFingerprint', 'faces'}:
            raise ValueError('需整批來源封印及明選的面集合')
        revision = value['expectedRevision']
        if (value['schema'] != 'framing-template-batch-generate/1' or not _key(value['contextKey'])
                or not _key(value['definitionFingerprint']) or type(revision) is not str
                or re.fullmatch('0|[1-9][0-9]{0,19}', revision) is None
                or int(revision) > 18446744073709551615):
            raise ValueError('需已知批次版本、原生 context、World 指紋及精確 uint64 修訂號')
        faces = value['faces']
        if type(faces) is not list or not 1 <= len(faces) <= 16:
            raise ValueError('整批必須明選 1–16 個面')
        for face in faces:
            if type(face) is not dict:
                raise ValueError('每面必須是明選輸入物件')
        # The authoritative native parser checks every row, so a refusal can
        # name the exact face and preserve the other rows' planning summaries.
    except (ValueError, UnicodeError, RecursionError, TypeError, KeyError) as error:
        return json.dumps({'ok': False, 'code': 'SCHEMA', 'error': str(error)}, ensure_ascii=False).encode()
    path = None
    try:
        with tempfile.NamedTemporaryFile('wb', suffix='.json', delete=False) as stream:
            stream.write(body)
            path = Path(stream.name)
        return ask_bridge(f'framing-template-batch-preview {path}')
    finally:
        if path is not None:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                # W8_CLEANUP_KEEPS_REPLY: once the bridge has answered, a cleanup
                # failure must neither hide a staged candidate (token/owner stay
                # with the caller) nor mask the bridge's own exception.
                pass
