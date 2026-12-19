"""真舊／新 bridge 的容量相容矩陣；沒有模擬 native，也不生成正式驗收收據。"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tests'))
from test_timber_edit import Session

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--old-bridge', type=Path, required=True)
parser.add_argument('--new-bridge', type=Path, required=True)
parser.add_argument('--out', type=Path, required=True)


class CapacityCompatibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = ARGS.out
        cls.out.mkdir(parents=True, exist_ok=False)
        cls.executables = {'old': ARGS.old_bridge.resolve(), 'new': ARGS.new_bridge.resolve()}
        cls.originals, cls.transactions = {}, []
        for label, executable in cls.executables.items():
            if not executable.is_file():
                raise RuntimeError('H6_CAPACITY_BINARY_REQUIRED:' + label)
        for label, count in [('old',16),('new',17),('new',128)]:
            s = Session(cls.executables[label])
            try:
                for command in ['reset','line surface 1 origin 0 0 0 u +x v +y outline 0,0 2000,0 2000,2000 0,2000','line spec retained 100',
                                *(f'line guide {i} 1 u spec:retained' for i in range(1,count+1))]:
                    result = s.command(command)
                    if result.get('ok') is not True:
                        raise RuntimeError('H6_CAPACITY_FIXTURE_NATIVE_BUILD:' + json.dumps(result))
                dump = s.command('dump')
                if dump.get('ok') is not True:
                    raise RuntimeError('H6_CAPACITY_FIXTURE_DUMP')
                cls.originals[count] = dump
                (cls.out/f'guides-{count}.scene').write_bytes(dump['text'].encode('utf-8'))
            finally:
                cls.transactions.append({'producer':label,'count':count,'native':s.receipts})
                s.stop()

    @classmethod
    def tearDownClass(cls):
        data = {'source_heads':{'old':'1f0716dfaa74ca86ad607e08e6e6a1016c7284cf','new':'c00a01b6a92791a34bc5041422cab05f9d84af17'},
                'binaries':{k:{'path':str(v),'sha256':hashlib.sha256(v.read_bytes()).hexdigest()} for k,v in cls.executables.items()},
                'transactions':cls.transactions,'formal_acceptance_receipt':False}
        (cls.out/'native-transcript.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

    def session(self, label):
        s = Session(self.executables[label])
        self.addCleanup(s.stop)
        self.transactions.append({'test':self.id(),'reader':label,'native':s.receipts})
        self.assertTrue(s.command('reset').get('ok'), 'H6_CAPACITY_SESSION_RESET')
        return s

    def test_01_capacity_changes_no_scene_version_or_capability(self):
        old = self.originals[16]
        for count in [17,128]:
            new = self.originals[count]
            self.assertEqual(new['required_capabilities'],old['required_capabilities'],'H6_CAPACITY_NO_NEW_REQUIRED_CAPABILITY')
            self.assertEqual(new['capabilities'],old['capabilities'],'H6_CAPACITY_NO_NEW_READER_CAPABILITY')
            trim = ''.join(line for line in new['text'].splitlines(keepends=True)
                           if not (line.startswith('guide ') and int(line.split()[1])>16))
            self.assertEqual(trim,old['text'],'H6_CAPACITY_ONLY_EXTRA_GUIDE_RECORDS')

    def test_02_new_reader_preserves_old_file_bytes(self):
        s = self.session('new')
        self.assertTrue(s.command('loadfile '+str(self.out/'guides-16.scene')).get('ok'),'H6_CAPACITY_NEW_READS_OLD')
        self.assertEqual(s.command('dump')['text'],self.originals[16]['text'],'H6_CAPACITY_OLD_FILE_NOT_REWRITTEN')
        self.assertEqual(len(s.command('references')['guides']),16,'H6_CAPACITY_OLD_ALL_RECORDS_RETAINED')

    def test_03_expanded_reader_cold_opens_every_new_guide(self):
        for count in [17,128]:
            with self.subTest(count=count):
                s = self.session('new')
                self.assertTrue(s.command('loadfile '+str(self.out/f'guides-{count}.scene')).get('ok'),'H6_CAPACITY_NEW_COLD_OPEN')
                self.assertEqual(s.command('dump')['text'],self.originals[count]['text'],'H6_CAPACITY_NEW_FILE_EXACT')
                self.assertEqual([r['id'] for r in s.command('references')['guides']],list(range(1,count+1)),'H6_CAPACITY_NO_TRUNCATION')

    def test_04_old_reader_explicitly_refuses_without_changing_world_or_history(self):
        for count in [17,128]:
            with self.subTest(count=count):
                s = self.session('old')
                self.assertTrue(s.command('loadfile '+str(self.out/'guides-16.scene')).get('ok'),'H6_CAPACITY_OLD_SEED')
                before = s.command('dump')
                result = s.command('loadfile '+str(self.out/f'guides-{count}.scene'))
                self.assertIs(result.get('ok'),False,'H6_CAPACITY_OLD_READER_EXPLICIT_REFUSAL')
                self.assertEqual(result.get('code'),'SCENE_INVALID','H6_CAPACITY_PINNED_OLD_READER_CODE')
                self.assertRegex(result.get('error',''),r'^line [0-9]+: D6: guide capacity exceeded$','H6_CAPACITY_EXPLICIT_DIAGNOSTIC')
                after = s.command('dump')
                for field in ['text','definition_sha256','revision']:
                    self.assertEqual(after[field],before[field],'H6_CAPACITY_REFUSAL_ZERO_WRITE:'+field)
                self.assertTrue(s.command('line undo').get('ok'),'H6_CAPACITY_PRIOR_HISTORY_REMAINS')
                self.assertEqual(s.command('dump')['text'],'','H6_CAPACITY_REJECTION_ADDS_NO_HISTORY')


if __name__ == '__main__':
    ARGS = parser.parse_args()
    unittest.main(argv=[sys.argv[0]],verbosity=2)
