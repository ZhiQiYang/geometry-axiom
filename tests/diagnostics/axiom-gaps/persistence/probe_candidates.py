#!/usr/bin/env python3
"""Run targeted existing suites against isolated real-product source mutations.

These results are limited to the recorded commands, not full repository coverage.
"""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
IDENTITY = [
    'tests/test_identity_ledger.js', 'tests/test_model_source_identity.js',
    'tests/test_model_identity_review.js', 'tests/test_model_creation_identity_pin.js',
    'tests/test_space_profile_ui.js', 'tests/test_space_profile_view.js',
    'tests/test_space_profile_update_ui.js', 'tests/test_identity_main_merge.js',
]
ROOM = [
    'tests/test_room_candidate_draft.js', 'tests/test_room_candidate_native_pins.js',
    'tests/test_room_candidate_save_warning.js', 'tests/test_room_candidate_workspace_review.js',
    'tests/test_shared_format17.js',
]
SOURCE = [
    'tests/test_issue77_attachment.js', 'tests/test_shared_room_display.js',
    'tests/test_issue77_history.js', 'tests/test_issue77_workspace.js',
    'tests/test_room_candidate_draft.js', 'tests/test_room_candidate_native_pins.js',
    'tests/test_room_candidate_workspace_review.js', 'tests/test_shared_format17.js',
    'tests/test_feature_attachments_vm.js',
]
CUTTING = [
    'tests/test_cutting_plan.js', 'tests/test_cutting_project_store.js',
    'tests/test_cutting_summary.js', 'tests/test_cutting_session.js',
    'tests/test_source_timber_schedule.js', 'tests/test_source_schedule_app.js',
    'tests/test_woodworking_frontend.js', 'tests/test_assembly_main_integration.js',
    'tests/test_identity_main_merge.js', 'tests/test_evidence_stack_merge.js',
]

def candidate(id, clause, file, old, new, reason, tests):
    return dict(id=id, clause=clause, file=file, old=old, new=new, reason=reason, tests=tests)

CANDIDATES = [
    candidate('P01', 'D47', 'geometry-templates/woodworking/cutting.js',
      's.section.length!==2', 's.section.length<2',
      '三維截面被當成 A/B 長方形原材保存。', CUTTING),
    candidate('P02', 'D48', 'geometry-templates/woodworking/cutting.js',
      '!integer(r.headTrim)', 'false',
      '負起端修整放行，錯誤增加餘料可用長度。', CUTTING),
    candidate('P03', 'I59', 'geometry-templates/woodworking/cutting.js',
      '!sameMaterial(a,b)', 'a.id!==b.id',
      '同材料 id 的不同版本被合成一個材料鍵。', CUTTING),
    candidate('P04', 'I60', 'geometry-templates/woodworking/cutting.js',
      "s.cuts!==(s.headTrim?1:0)+s.pieces.length-1+s.tail.cuts", 'false',
      '失去下刀次數守恆自檢，損壞方案可以匯出。', CUTTING),
    candidate('P05', 'R48', 'geometry-templates/woodworking/cutting.js',
      '(a.length-a.headTrim-a.tailTrim)-(b.length-b.headTrim-b.tailTrim)||a.key-b.key',
      '(a.length-a.headTrim-a.tailTrim)-(b.length-b.headTrim-b.tailTrim)',
      '同可用長度的餘料改依輸入順序，破壞 key 排序與確定性。', CUTTING),
    candidate('P06', 'D59', 'geometry-web/identity-ledger.js',
      'const MARK = /^[a-f0-9]{32}:[1-9][0-9]*$/;',
      'const MARK = /^[a-fA-F0-9]{32}:[1-9][0-9]*$/;',
      '存在期區段錯誤接受大寫十六進位。', IDENTITY),
    candidate('P07', 'D59', 'geometry-web/identity-ledger.js',
      'BigInt(value.slice(33)) <= 18446744073709551615n',
      'BigInt(value.slice(33)) < 18446744073709551615n',
      'uint64 最後一個合法序號被錯誤拒絕。', IDENTITY),
    candidate('P08', 'D62', 'geometry-web/identity-ledger.js',
      'a.role === b.role && a.kind === b.kind', 'a.role === b.role',
      'RC 柱與 RC 樑同號時把不同身分鍵配成同一個來源根。', IDENTITY),
    candidate('P09', 'D52', 'geometry-web/source-plane.js',
      'planeForRoom(next, room.id)?.id === planeId && room.reviewState !== "needs-reassociation"',
      'planeForRoom(next, room.id)?.id === planeId',
      '基準改變把已失去身分關聯的房間誤降為可複核狀態。', SOURCE),
    candidate('P10', 'I63', 'geometry-web/source-plane.js',
      'room.boundaryRef.id === boundaryId && room.reviewState !== "needs-reassociation"',
      'room.boundaryRef.id === boundaryId',
      '同號邊界後續改動把需重新關聯房間誤當仍有可信身分。', SOURCE),
    candidate('P11', 'R51', 'geometry-web/room-candidate-draft.js',
      'fields.mmPerPx, fields.x, fields.y, fields.rot,',
      'fields.mmPerPx, fields.x, fields.y, 0,',
      '圖頁旋轉前後錯用同一個 pagePin；R51 明列的 rot 未參與雜湊。', ROOM),
]

def run(label, command, out, env):
    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, timeout=240)
    (out / (label + '.stdout')).write_bytes(result.stdout)
    (out / (label + '.stderr')).write_bytes(result.stderr)
    return dict(command=command, returncode=result.returncode,
                stdout=label + '.stdout', stderr=label + '.stderr')

def main():
    chosen = set(sys.argv[1:])
    manifests = []
    baseline_cache = {}
    for item in CANDIDATES:
        if chosen and item['id'] not in chosen:
            continue
        out = HERE / item['id']; out.mkdir(parents=True, exist_ok=True)
        raw = (ROOT / item['file']).read_bytes()
        source = raw.decode('utf8')
        if source.count(item['old']) != 1:
            raise AssertionError((item['id'], 'anchor count', source.count(item['old'])))
        item['line'] = source[:source.index(item['old'])].count('\n') + 1
        item['source_sha256'] = hashlib.sha256(raw).hexdigest()
        item['mutant_sha256'] = hashlib.sha256(source.replace(item['old'], item['new']).encode()).hexdigest()
        spec = out / 'mutation.json'; spec.write_text(json.dumps(item, ensure_ascii=False, indent=2)+'\n')
        command = ['node', '--test', *item['tests']]
        key = tuple(item['tests'])
        if key not in baseline_cache:
            baseline_cache[key] = (run('existing-baseline', command, out, os.environ.copy()), out)
        baseline, baseline_dir = baseline_cache[key]
        item['existing_baseline'] = {**baseline, 'directory':str(baseline_dir.relative_to(HERE))}
        env = dict(os.environ, AXIOM_GAP_ROOT=str(ROOT), AXIOM_GAP_MUTANT=str(spec))
        item['existing_mutant'] = run('existing-mutant', ['node', '--require', str(HERE/'load_mutant.cjs'), '--test', *item['tests']], out, env)
        spec.write_text(json.dumps(item, ensure_ascii=False, indent=2)+'\n')
        manifests.append(item)
        print(item['id'], item['clause'], 'baseline', baseline['returncode'], 'mutant', item['existing_mutant']['returncode'], flush=True)
    records = [json.loads((HERE/item['id']/'mutation.json').read_text()) for item in CANDIDATES if (HERE/item['id']/'mutation.json').exists()]
    (HERE/'candidate-results.json').write_text(json.dumps(records, ensure_ascii=False, indent=2)+'\n')

if __name__ == '__main__':
    main()
