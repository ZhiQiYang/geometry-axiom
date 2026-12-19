"""Real native fixture and shipping HTTP adapter for the PF4B Node integration.

This process only frames JSON requests. Y3's RecordedBridge retains the exact
native command/response bytes; no candidate, geometry or owner is simulated.
"""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'geometry-web'))
from tests import test_y3_candidate_arbitration as y3
import panel_fill_snapshot_transport as adapter


def main():
    y3.CandidateArbitration.setUpClass()
    case = y3.CandidateArbitration()
    case._testMethodName = os.environ.get('GEOMETRY_PF4B_CASE', 'h4-pf4b-native')
    try:
        case.setUp()
        print(json.dumps({'ready': True}), flush=True)
        for line in sys.stdin:
            request = json.loads(line)
            action = request['action']
            if action == 'command':
                result = case.command(request['command'])
            elif action == 'packet':
                result = case.bridge.packet(request['command'], request['body'])
            elif action == 'prepare':
                result = case.prepare(request['family'])
            elif action == 'invoke':
                result = case.invoke(request['request'])
            elif action == 'release':
                result = case.release(request['family'], request['result'])
            elif action == 'snapshot':
                result = json.loads(adapter.request(json.dumps(request['body'], ensure_ascii=False).encode(),
                    lambda command: json.dumps(case.command(command), ensure_ascii=False).encode()))
            elif action == 'formal':
                result = case.formal()
            elif action == 'history':
                result = case.history_walk()
            else:
                raise AssertionError('H4_PF4B_UNKNOWN_FIXTURE_ACTION ' + action)
            print(json.dumps({'result': result}, ensure_ascii=False), flush=True)
    finally:
        if not case.doCleanups():
            raise RuntimeError('H4_PF4B_NATIVE_CLEANUP_FAILED')


if __name__ == '__main__':
    main()
