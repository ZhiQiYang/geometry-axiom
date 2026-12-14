"""Server-owned transport for the saved-space finish copy (D41a / I52a / R41a).

The source of every geometry value is the saved plan model itself: the stored
input/result is replayed (D63/I31), the exchange package is verified (Q38) and
only then is the selected generated face read from the rebuilt definitions.
The client supplies the record it saw, its fingerprints and the explicit target
choices; it never supplies source coordinates. A fingerprint mismatch, an
unfilled/negative/non-integer retreat d or a non-boundary face is refused
before any native candidate exists. Native then re-derives the source value
fingerprint, allocates fresh ids and validates D3/D4/D41 in one candidate.

serve.py routes /space-finish-copy/read (zero-write) and
/space-finish-copy/preview (recorded by operation id, so a lost reply is read
back, never re-run). Confirm and cancel stay ordinary /api commands, but only
through terminal_request: the exact candidate token, the current runtime
version and the original service session with a request id (I52a: a lost
confirm reply is recovered by the same operation id, never resent).
"""
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'geometry-core'))
from modeling import ModelError, canonical_bytes, strict_json_loads
import space_modeling
from section_profile_transport import saved_hosts

REQUEST_SCHEMA = 'saved-space-finish-copy-request/1'
READ_SCHEMA = 'saved-space-finish-copy-read/1'
TRANSACTION_SCHEMA = 'saved-space-finish-copy-transaction/1'
SOURCE_SCHEMA = 'saved-space-finish-source/1'
OPERATION = 'create-saved-space-finish-copy'
FACE_KIND = 'generated-face'
MAX_BYTES = 16 * 1024 * 1024
MODEL_ID_MAX = 128
TARGET_KEYS = {'name', 'kind', 'fixity', 'structureSide', 'retreat', 'obstacles'}
COORD_LIMIT = 100_000_000  # D1: input coordinates and sizes
UUID = re.compile(r'[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}')


def _fail(code, message, clause='I52a', status='INVALID'):
    raise ModelError(status, code, clause, message)


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def record_fingerprints(record):
    """The complete record version: model input and result (D41a)."""
    return {'inputSha256': _sha256(canonical_bytes(record['input'])),
            'resultSha256': _sha256(canonical_bytes(record['result']))}


def source_text(frame, region):
    """Same bytes as native sfc_source_sha; geometry only, no labels."""
    lines = [SOURCE_SCHEMA, 'origin %d %d %d' % tuple(frame['origin']),
             'axes %s %s %s' % (frame['U'], frame['V'], frame['N'])]
    ring = lambda word, points: ' '.join([word] + ['%d,%d' % (u, v) for u, v in points])
    lines.append(ring('outline', region['outline']))
    lines.extend(ring('hole', hole) for hole in region['holes'])
    return ''.join(line + '\n' for line in lines)


def source_fingerprint(frame, region):
    return _sha256(source_text(frame, region).encode('ascii'))


def _record(record):
    if (type(record) is not dict or type(record.get('id')) is not str or not record['id']
            or len(record['id'].encode('utf-8')) > MODEL_ID_MAX
            or type(record.get('input')) is not dict or type(record.get('result')) is not dict):
        _fail('SOURCE_MISSING', '請明選一筆已確認保存的空間模型。', 'D41a')
    if record['input'].get('mode') != 'plan':
        _fail('SOURCE_ROLE', '本能力首版只接受 plan 空間模型的生成面。', 'D41a', 'UNSUPPORTED')
    if type(record['result'].get('space')) is not dict:
        _fail('SOURCE_MISSING', '保存模型缺少空間交換包，不能一次取值。', 'D41a')
    return record


def _placement(face_key):
    if (type(face_key) is not dict or set(face_key) != {'kind', 'placementId'} or face_key['kind'] != FACE_KIND
            or type(face_key['placementId']) is not int or not 0 <= face_key['placementId'] <= 0xFFFFFFFF):
        _fail('SOURCE_MISSING', '請以具型別的生成面鍵明選一個面；名稱或畫面索引不構成來源。', 'D41a')
    return face_key['placementId']


def read_source(record, face_key, *, base_executable=None):
    """Rebuild the saved model, then return the complete selected face.

    Read is zero-write: it never calls the World bridge.
    """
    record, placement = _record(record), _placement(face_key)
    space_modeling.replay_stored(record['input'], record['result'], base_executable=base_executable)
    uses = [face for face in (record['result'].get('summary') or {}).get('generated_faces') or []
            if type(face) is dict and face.get('placement_id') == placement]
    if len(uses) != 1:
        _fail('SOURCE_FACE_MISSING', '所選生成面不存在或不唯一。', 'D41a')
    if uses[0].get('purpose') != 'boundary':
        _fail('SOURCE_ROLE', '只有用途為邊界面的生成面可以取值；計算封口不在本能力範圍。', 'D41a', 'UNSUPPORTED')
    hosts = [host for host in saved_hosts(record['result']['space'])['hosts'] if host['placementId'] == placement]
    if len(hosts) != 1:
        _fail('SOURCE_FACE_MISSING', '重建後的模型沒有所選生成面的唯一完整來源。', 'D41a')
    frame, region = hosts[0]['frame'], hosts[0]['region']
    return {'schema': READ_SCHEMA, 'modelId': record['id'], 'modelName': str(record.get('name') or ''),
            'faceKey': {'kind': FACE_KIND, 'placementId': placement}, 'purpose': 'boundary',
            'orientation': uses[0].get('orientation'), 'label': uses[0].get('label'),
            'frame': frame, 'region': region, 'sourceSha256': source_fingerprint(frame, region),
            **record_fingerprints(record)}


def _retreat(target):
    if 'retreat' not in target or target['retreat'] is None:
        _fail('RETREAT_REQUIRED', '請明填退縮距離 d（可明填 0）；未填不會預設為 0。')
    value = target['retreat']
    if type(value) is not int:
        _fail('RETREAT_NOT_INTEGER', '退縮距離 d 必須是整數 mm。')
    if value < 0:
        _fail('RETREAT_NEGATIVE', '退縮距離 d 不得為負。')
    if value > COORD_LIMIT:
        _fail('RANGE', '退縮距離 d 是輸入尺寸，須在 D1 範圍內（不超過 100,000,000 mm）。', 'D1')
    return value


def build_transaction(request, *, base_executable=None):
    """Return the native transaction for exactly the record the user read."""
    if (type(request) is not dict or request.get('schema') != REQUEST_SCHEMA
            or set(request) != {'schema', 'expectedRevision', 'record', 'faceKey', 'expected', 'target'}
            or type(request['expectedRevision']) is not int or request['expectedRevision'] < 0):
        _fail('INPUT_SCHEMA', '一次取值請求需要 schema、expectedRevision、record、faceKey、expected 與 target。', 'R41a')
    target = request['target']
    if type(target) is not dict or set(target) - TARGET_KEYS:
        _fail('INPUT_SCHEMA', '新面選擇只接受名稱、分類、fixity、結構側、退縮距離與障礙。', 'R41a')
    _retreat(target)
    expected = request['expected']
    if type(expected) is not dict or set(expected) != {'inputSha256', 'resultSha256', 'sourceSha256'}:
        _fail('INPUT_SCHEMA', '請附上讀取時的模型輸入、結果與來源值指紋。', 'I52a')
    source = read_source(request['record'], request['faceKey'], base_executable=base_executable)
    if any(source[key] != expected[key] for key in expected):
        _fail('SOURCE_FINGERPRINT', '保存模型或所選面已與讀取時不同；請重新讀取並預覽。', 'I52a')
    value = {'source': {'modelId': source['modelId'], 'inputSha256': source['inputSha256'],
                        'resultSha256': source['resultSha256'], 'faceKey': source['faceKey'],
                        'purpose': source['purpose'], 'sourceSha256': source['sourceSha256'],
                        'frame': source['frame'], 'outline': source['region']['outline'],
                        'holes': source['region']['holes']},
             'target': target}
    return {'schema': TRANSACTION_SCHEMA, 'expectedRevision': request['expectedRevision'],
            'operations': [{'op': OPERATION, 'value': value}]}


def terminal_request(data, *, version, client_version, session, max_receipts):
    """Only a receipt-recorded confirm/cancel of one exact candidate passes /api."""
    match = re.fullmatch(r'space-finish-copy-(confirm|cancel) ([1-9][0-9]{0,9})', data.get('cmd') or '')
    ack = data.get('ack', [])
    if (not match or int(match.group(2)) > 0xFFFFFFFF or client_version != version
            or type(data.get('requestId')) is not str or UUID.fullmatch(data['requestId']) is None
            or data.get('session') != session or not {'cmd', 'requestId', 'session'} <= set(data)
            or set(data) - {'cmd', 'requestId', 'session', 'ack'}
            or type(ack) is not list or len(ack) > max_receipts or len(set(map(str, ack))) != len(ack)
            or any(type(v) is not str or UUID.fullmatch(v) is None for v in ack) or data['requestId'] in ack):
        raise ValueError('一次取值的確認／取消需目前版本、精確候選及原工作階段的回執識別。')


def _error(error):
    # I52a: the refusal names its own reason; code and message are derived from
    # the existing diagnostics only (each message with its clause and code).
    reply = error.as_dict()
    shown = [d for d in reply['diagnostics'] if type(d) is dict and type(d.get('message')) is str and d['message']]
    def tagged(d):
        tag = ' '.join(v for v in (d.get('clause'), d.get('code')) if type(v) is str and v)
        return d['message'] + (f'（{tag}）' if tag else '')
    if shown:
        reply['code'] = shown[0].get('code')
        reply['message'] = '；'.join(tagged(d) for d in shown)
    return canonical_bytes({'ok': False, **reply})


def _native_read(ask_bridge):
    """The World revision and capability declaration; a read-only bridge query."""
    native = json.loads(ask_bridge('space-finish-copy-read'))
    if (type(native) is not dict or native.get('ok') is not True or native.get('schema') != TRANSACTION_SCHEMA
            or type(native.get('declared')) is not bool or type(native.get('revision')) is not int):
        _fail('NATIVE_READ', '原生服務沒有回報一次取值的版本與能力；未產生候選。', 'I52a', 'UNSUPPORTED')
    return {key: native[key] for key in ('capability', 'declared', 'revision', 'capacity')}


def read_request(body, ask_bridge=None, *, base_executable=None):
    """Zero-write read: the rebuilt source plus, with a bridge, its World revision."""
    try:
        if not isinstance(body, bytes) or len(body) > MAX_BYTES:
            _fail('INPUT_SCHEMA', '讀取請求必須是完整位元組且不超過 16 MiB。', 'R41a')
        data = strict_json_loads(body)
        if type(data) is not dict or set(data) != {'record', 'faceKey'}:
            _fail('INPUT_SCHEMA', '讀取請求只接受 record 與 faceKey。', 'R41a')
        reply = {'ok': True, 'source': read_source(data['record'], data['faceKey'], base_executable=base_executable)}
        if ask_bridge is not None:
            reply['native'] = _native_read(ask_bridge)
        return canonical_bytes(reply)
    except ModelError as error:
        return _error(error)
    except (ValueError, UnicodeError):
        return _error(ModelError('UNSUPPORTED', 'NATIVE_READ', 'I52a', '原生服務回覆無法解讀；未產生候選。'))


def preview_request(body, ask_bridge, *, base_executable=None):
    try:
        if not isinstance(body, bytes) or len(body) > MAX_BYTES:
            _fail('INPUT_SCHEMA', '預覽請求必須是完整位元組且不超過 16 MiB。', 'R41a')
        transaction = build_transaction(strict_json_loads(body), base_executable=base_executable)
    except ModelError as error:
        return _error(error)
    path = None
    try:
        with tempfile.NamedTemporaryFile('wb', suffix='.json', delete=False) as stream:
            stream.write(json.dumps(transaction, ensure_ascii=False).encode('utf-8'))
            path = Path(stream.name)
        return ask_bridge(f'space-finish-copy-preview {path}')
    finally:
        if path is not None:
            path.unlink(missing_ok=True)
