"""Closed PF4B App input; native engineering owns evaluation and publication."""
import hashlib
import json

from engineering_transport import file_request
from panel_fill_builder_transport import MAX_BYTES, _ack, _constant, _pairs, _strings, _u32, _u64, _uuid


def receipt_request(headers, body, *, version, session, max_receipts):
    request_id = headers.get('X-Geometry-Request-Id')
    if (headers.get('X-Geometry-Version') != version or headers.get('X-Geometry-Session') != session
            or not _uuid(request_id)):
        raise ValueError('獨立快照需要目前版本、原服務工作階段及本次請求識別。')
    ack = json.loads(headers.get('X-Geometry-Ack', '[]'), parse_constant=_constant)
    return {'cmd': 'pf4b-preview:' + hashlib.sha256(body).hexdigest(), 'requestId': request_id,
            'session': session, 'ack': _ack(ack, request_id, max_receipts)}


def request(body, ask_bridge):
    try:
        if type(body) is not bytes or not 0 < len(body) <= MAX_BYTES:
            raise ValueError('需 1 MiB 內完整快照 JSON。')
        value = json.loads(body.decode('utf-8'), object_pairs_hook=_pairs, parse_constant=_constant)
        _strings(value)
        if (type(value) is not dict or set(value) != {'schema', 'expectedRevision', 'input'}
                or value['schema'] != 'panel-fill-snapshot-preview/1' or not _u64(value['expectedRevision'])):
            raise ValueError('快照需完整明示欄位與精確 uint64 文字版本。')
        item = value['input']
        if (type(item) is not dict or set(item) != {'fillId', 'gridId', 'name', 'mainAlong'}
                or not _u32(item['fillId'], positive=True) or not _u32(item['gridId'])
                or type(item['name']) is not str or not 1 <= len(item['name'].encode('utf-8')) <= 96
                or item['mainAlong'] not in ('none', 'u', 'v')):
            raise ValueError('請指定正式鋪排、新網格識別、名稱與主支方向；不接受附加操作。')
        native = {'schema': 'engineering-transaction/1', 'expectedRevision': int(value['expectedRevision']),
                  'operations': [{'op': 'export-fill-grid-snapshot', 'value': {
                      'id': item['gridId'], 'fillId': item['fillId'], 'name': item['name'], 'mainAlong': item['mainAlong']}}]}
    except (ValueError, UnicodeError, RecursionError, TypeError, KeyError) as error:
        return json.dumps({'ok': False, 'code': 'SCHEMA', 'error': str(error)}, ensure_ascii=False).encode()
    raw = file_request(json.dumps(native, ensure_ascii=False).encode(), ask_bridge)
    try:
        result = json.loads(raw)
    except (ValueError, UnicodeError, TypeError):
        # Preserve an uncertain native response for the original receipt path.
        # A parse failure after execution must not become a preflight rejection.
        return raw
    # Lossless wire representation only; never evaluate geometry or source values.
    preview = result.get('preview') if type(result) is dict else None
    if type(preview) is dict and type(preview.get('revision')) is int:
        preview['revision'] = str(preview['revision'])
    return json.dumps(result, ensure_ascii=False, separators=(',', ':')).encode()
