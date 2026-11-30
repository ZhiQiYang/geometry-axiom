# -*- coding: utf-8 -*-
"""issue #118 tests/mutate.py 靜態審查的查證探針（診斷檔，不登錄 suite、不寫任何證據）。

每項審查一個具名測試；在 main 上紅即代表該項缺陷成立。所有 fixture 都在
tempfile 隔離目錄內：MUT_ROOT 換成暫存 cache、結果檔寫暫存路徑，不碰
tests/mutants_results.json、.github/evidence/ 或共用的 /tmp/geometry-tests。

    python3 -B tests/diagnostics/mutate_review_118_probe.py           # 全部（含第 1 項真 CLI）
    python3 -B tests/diagnostics/mutate_review_118_probe.py -k item2  # 單項

第 1 項會把 core 的 #include 閉包複製到暫存目錄、用 mutate.compile_command 真編一支
未變異 exe，再以真 tests/run_tests.py 跑兩輪；只讀 repo 的夾具。
"""
import contextlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

TESTS_DIR = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TESTS_DIR))
import mutate  # noqa: E402


def quiet(fn, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args, **kwargs)


def structured(statuses, code):
    """與 run_tests.py 同 schema 的完整結果；statuses: {index: (status, detail)}。"""
    cases = [dict(scene=t['scene'], status='pass', detail='ok') for t in mutate.TESTS]
    for index, (status, detail) in statuses.items():
        cases[index].update(status=status, detail=detail)
    counts = {k: sum(c['status'] == k for c in cases) for k in ('pass', 'fail', 'infrastructure')}
    result = dict(schema='geometry-native-tests/1', total=len(cases), counts=counts, cases=cases)
    return subprocess.CompletedProcess([], code, 'GEOMETRY_TEST_RESULT ' + json.dumps(result), '')


PASS = lambda: structured({}, 0)  # noqa: E731
KILL = lambda: structured({0: ('fail', 'FAIL synthetic assertion')}, 1)  # noqa: E731
BLOCK = lambda: structured({0: ('infrastructure', 'INFRA 逾時')}, 2)  # noqa: E731


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='mutate-review-118-')
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        (self.root / 'current_geometry.c').write_text('int anchor = 1;\n')
        self.src = mutate.Sources(self.root)
        self.results = self.root / 'results.json'
        self.cache = self.root / 'cache'
        patcher = mock.patch.object(mutate, 'MUT_ROOT', self.cache)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.oracle = 'f' * 64
        self.run_m = dict(id='RV', desc='synthetic run mutant', old='anchor = 1', new='anchor = 2')
        self.retired_m = dict(id='RT', desc='synthetic retired mutant', old='gone_anchor', new='x',
                              retired='synthetic: logic removed')

    def retired_record(self):
        return mutate.make_record(self.retired_m, self.src, 'retired', self.retired_m['retired'],
                                  '2026-11-30', self.oracle)

    def core_record(self, procs, verdict):
        evidence = dict(schema='geometry-mutation-execution/1', head='a' * 40, platform=os.name,
                        tool_sha256=mutate.tool_hash(), compile_exit_code=0,
                        compile_sha256=mutate.compile_hash(),
                        compile_command=mutate.portable_compile_command(),
                        test_command=['<python>', 'tests/run_tests.py', '<binary>'],
                        exe_sha256='b' * 64, baseline_exe_sha256='c' * 64,
                        baseline=mutate.attempt_receipt(PASS(), self.root),
                        attempts=[mutate.attempt_receipt(p, self.root) for p in procs])
        return mutate.make_record(self.run_m, self.src, verdict, 'synthetic', '2026-11-30', self.oracle,
                                  killed_by=mutate.failed_scenes(procs[-1]) if verdict == 'killed' else None,
                                  execution=evidence)

    def check(self, mutants, text=None, records=None):
        if records is not None:
            mutate.save_records(self.results, records)
        if text is not None:
            self.results.write_text(text, encoding='utf-8')
        return quiet(mutate.check_pass, mutants, root=self.root, results_path=self.results, oracle=self.oracle)


class MutateReview118(Fixture):
    # ---- 第 1 項：真 I/O 失敗被當成斷言殺死 ----
    @unittest.skipUnless(shutil.which(os.environ.get('CC', 'cc')), 'needs a C compiler')
    def test_item1_svg_output_io_failure_after_passing_baseline_is_blocked_not_killed(self):
        real = mutate.Sources(mutate.ROOT)
        work = self.root / 'checkout'
        for rel, text in real.texts.items():
            path = work / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8', newline='\n')
        exe = self.root / 'unmutated.exe'
        build = subprocess.run(mutate.compile_command(work / mutate.MAIN_REL, exe), cwd=self.root,
                               capture_output=True, text=True, timeout=900)
        self.assertEqual(build.returncode, 0, build.stderr[-400:])

        def oracle_run():
            proc = mutate.run_cmd([sys.executable, '-B', str(mutate.HERE / 'run_tests.py'), str(exe)],
                                  cwd=self.root, timeout=1800)
            outcome, why = mutate.classify_test_run(proc)
            return proc, outcome, why

        _, baseline, why = oracle_run()
        self.assertEqual(baseline, 'survived', 'baseline must pass first: ' + why)
        svg = work / 'current_geometry.svg'
        svg.unlink(missing_ok=True)
        svg.mkdir()      # 預設 SVG 目的地變成目錄：fopen 失敗，CLI exit 1
        try:
            proc, outcome, why = oracle_run()
        finally:
            svg.rmdir()
        verdict = mutate.verdict_from_attempts(
            [(outcome, why, mutate.access_violation_scenes(proc), mutate.failed_scenes(proc))])
        print(f'\n[item1] unmutated exe under unwritable SVG target: outcome={outcome} '
              f'verdict={verdict[0]} killed_by={verdict[2]} exit={proc.returncode}\n[item1] why={why}')
        self.assertNotEqual(outcome, 'killed',
                            'ITEM1_IO_FAILURE_COUNTED_AS_KILLED: unmutated binary killed by unwritable output: ' + why)

    # ---- 第 2 項：exe／sidecar 不是同一筆原子發布 ----
    def test_item2_concurrent_same_id_build_cannot_bind_other_binary_to_fingerprint(self):
        m_a = dict(self.run_m)
        m_b = dict(self.run_m, new='anchor = 3')
        compile_sha = 'd' * 64
        fp_a = mutate.mutant_fingerprint(m_a, self.src, compile_sha)
        self.assertNotEqual(fp_a, mutate.mutant_fingerprint(m_b, self.src, compile_sha))
        mut_dir = self.cache / 'RV'

        def compile_b(_m, exe):
            exe.write_bytes(b'binary built from definition B')
            return True, ''

        def compile_a(_m, exe):
            exe.write_bytes(b'binary built from definition A')
            # A 的 compile_fn 已返回前、write_sidecar 前：另一個行程完成同 ID 的 B。
            status_b = mutate.prepare_mutant_exe(m_b, self.src, mut_dir, compile_b, None, compile_sha)[0]
            self.assertEqual(status_b, 'built')
            return True, ''

        status_a, exe, _ = mutate.prepare_mutant_exe(m_a, self.src, mut_dir, compile_a, None, compile_sha)
        state = mutate.cache_state(exe, fp_a)
        print(f'\n[item2] A status={status_a} cache_state(exe, fp A)={state} bytes={exe.read_bytes()!r}')
        self.assertFalse(state == 'hit' and exe.read_bytes() != b'binary built from definition A',
                         'ITEM2_FINGERPRINT_A_CERTIFIES_BINARY_B: sidecar for A hashes B and reports hit')

    # ---- 第 3 項：strict 回放接受 runner 不可能產生的重試序列 ----
    def test_item3_core_strict_rejects_retry_after_terminal_assertion_result(self):
        self.assertEqual(self.check([self.run_m], records={'RV': self.core_record([BLOCK(), KILL()], 'killed')}), 0,
                         'control: legal blocked -> killed retry must stay acceptable')
        after_survived = self.check([self.run_m], records={'RV': self.core_record([PASS(), KILL()], 'killed')})
        too_many = self.check([self.run_m], records={
            'RV': self.core_record([BLOCK()] * mutate.RUN_RETRIES + [KILL()], 'killed')})
        print(f'\n[item3] survived->killed check={after_survived}; '
              f'{mutate.RUN_RETRIES}x blocked + killed check={too_many}')
        self.assertNotEqual(after_survived, 0,
                            'ITEM3_STRICT_ACCEPTS_RETRY_AFTER_TERMINAL_SURVIVED')
        self.assertNotEqual(too_many, 0, 'ITEM3_STRICT_ACCEPTS_MORE_THAN_RUN_RETRIES_ATTEMPTS')

    # ---- 第 4 項：讀不了的既有 ledger 被當空白並覆寫 ----
    def test_item4_unreadable_existing_ledger_is_preserved_not_overwritten(self):
        original = b'{"M01": {"verdict": "killed", "desc": "older evidence"}, "M02": {"verdict": "kil'
        self.results.write_bytes(original)
        code = quiet(mutate._run_core_pass, [self.retired_m], ['RT'], root=self.root,
                     results_path=self.results, oracle=self.oracle)
        after = self.results.read_bytes()
        print(f'\n[item4] subset exit={code}; ledger bytes preserved={after == original}; now={after[:80]!r}')
        self.assertTrue(after == original or code != 0,
                        'ITEM4_CORRUPT_LEDGER_OVERWRITTEN_WITH_SUCCESS: original bytes lost and exit 0')

    # ---- 第 5 項：direct --check 靜默折疊重複 ID ----
    def test_item5_direct_check_rejects_duplicate_json_keys(self):
        blocked = json.dumps({'verdict': 'blocked', 'desc': self.retired_m['desc'], 'why': 'earlier conflicting'})
        valid = json.dumps(self.retired_record())
        self.assertEqual(self.check([self.retired_m], text='{"RT": ' + blocked + '}'), 2,
                         'control: the blocked row alone is blocked')
        code = self.check([self.retired_m], text='{"RT": ' + blocked + ', "RT": ' + valid + '}')
        print(f'\n[item5] duplicate RT (blocked, then valid retired) check exit={code}')
        self.assertNotEqual(code, 0, 'ITEM5_DUPLICATE_KEY_FOLDED_TO_LAST_VALUE')

    # ---- 第 6 項：完整 run 與 --check 對孤兒 stale 的結束碼不一致 ----
    def test_item6_full_run_and_check_agree_on_orphan_stale(self):
        orphan = dict(self.retired_record(), desc='orphan')
        mutate.save_records(self.results, {'RT': self.retired_record(), 'GONE': orphan})
        run_code = quiet(mutate._run_core_pass, [self.retired_m], None, root=self.root,
                         results_path=self.results, oracle=self.oracle)
        saved = json.loads(self.results.read_text(encoding='utf-8'))
        check_code = self.check([self.retired_m])
        print(f'\n[item6] full run exit={run_code}; saved GONE verdict={saved["GONE"]["verdict"]}; '
              f'--check exit={check_code}')
        self.assertEqual(saved['GONE']['verdict'], 'stale')
        self.assertEqual(run_code, check_code, 'ITEM6_FULL_RUN_EXIT_IGNORES_ORPHAN_STALE')


if __name__ == '__main__':
    unittest.main(verbosity=2)
