"""Offline GitHub GET compatibility for the original Python validators.

The surrounding container supplies the security boundary. This adapter never
falls back to the network for missing GitHub snapshot data. Loopback services
inside that same container remain usable by the original integration tests.
"""
import io
import os
from pathlib import Path
import sys
from email.message import Message
import urllib.parse
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from l2_execution import REPOSITORY, Replay, parse

_snapshot = None
_original_open = urllib.request.OpenerDirector.open


class SnapshotResponse(io.BytesIO):
    def __init__(self, raw, url):
        super().__init__(raw)
        self.url = url
        self.status = 200
        self.code = 200
        self.headers = Message()
        self.headers['Content-Length'] = str(len(raw))

    def getcode(self):
        return self.status

    def geturl(self):
        return self.url

    def info(self):
        return self.headers


def snapshot_open(self, request, data=None, timeout=None):
    global _snapshot
    url = request.full_url if isinstance(request, urllib.request.Request) else request
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme == 'http' and parsed.hostname in ('localhost', '127.0.0.1', '::1'):
        return _original_open(self, request, data, timeout)
    prefix = '/repos/' + REPOSITORY
    if (parsed.scheme != 'https' or parsed.hostname != 'api.github.com'
            or parsed.port not in (None, 443) or parsed.username is not None
            or parsed.password is not None or parsed.fragment
            or not (parsed.path == prefix or parsed.path.startswith(prefix + '/'))):
        raise ValueError('L2H_REPLAY_REFUSED')
    method = request.get_method() if isinstance(request, urllib.request.Request) else 'GET'
    body = request.data if isinstance(request, urllib.request.Request) else data
    if data is not None or body is not None:
        raise ValueError('L2H_REPLAY_REFUSED')
    if _snapshot is None:
        _snapshot = Replay(parse(Path(os.environ['L2_API_SNAPSHOT']).read_bytes()))
    endpoint = parsed.path[len(prefix):] + ('?' + parsed.query if parsed.query else '')
    return SnapshotResponse(_snapshot.bytes(method, endpoint), url)


urllib.request.OpenerDirector.open = snapshot_open
