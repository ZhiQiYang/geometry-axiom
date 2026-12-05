"""Apply immutable #533 inputs only to L4's temporary offline replay tree."""
import base64
import gzip
import hashlib
import json
from pathlib import Path

import native_registry

HERE = Path(__file__).resolve().parent
MAIN = '16f64b652bf9100c8db1d563dbba5b1c7f42a459'
BASE = '43d7e01f98515d894cbd3a539391efcb0cc51e7c'
BASE_FIXTURE_SHA256 = '25d6e1e2148d4d548473347e0e822b7941780634f5de418e0244f23a078329ea'
OVERLAY_SHA256 = '6844e258d4211c97ea726ac389a74d2bf0fc697f9d255a036c99f46d83268af9'


def apply_main_overlay(destination):
    destination = Path(destination).resolve()
    if destination == HERE.parent.resolve():
        raise AssertionError('L4_MAIN_OVERLAY_TEMPORARY_TREE_REQUIRED')
    raw = (HERE / 'fixtures/l4_native_main_16f64b65_overlay.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != OVERLAY_SHA256:
        raise AssertionError('L4_MAIN_OVERLAY_BYTES_PIN')
    value = json.loads(raw)
    if (value['schema'] != 'geometry-l4-native-main-overlay/1'
            or value['base_sha'] != BASE or value['main_sha'] != MAIN
            or value['base_fixture_sha256'] != BASE_FIXTURE_SHA256
            or value['acceptance'] is not False):
        raise AssertionError('L4_MAIN_OVERLAY_PROVENANCE')
    payload = gzip.decompress(base64.b64decode(''.join(value['payload_gzip_base64']), validate=True))
    if hashlib.sha256(payload).hexdigest() != value['payload_sha256']:
        raise AssertionError('L4_MAIN_OVERLAY_PAYLOAD_BYTES')
    delta = json.loads(payload)
    originals, existence = delta['originals'], delta['existence_only']
    if originals.keys() & existence.keys() or set(delta['remove']) & (originals.keys() | existence.keys()):
        raise AssertionError('L4_MAIN_OVERLAY_DISJOINT_PATHS')
    for relative in [*originals, *existence, *delta['remove']]:
        if not native_registry._relative(relative):
            raise AssertionError('L4_MAIN_OVERLAY_RELATIVE_PATH: ' + relative)
    for relative in delta['remove']:
        (destination / relative).unlink()
    for relative in [*originals, *existence]:
        path = destination / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(originals[relative].encode('utf-8') if relative in originals else
                         b'L4 synthetic existence-only placeholder; never executed.\n')
