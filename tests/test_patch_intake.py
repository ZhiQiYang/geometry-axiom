#!/usr/bin/env python3
"""L1 intake contracts against real synthetic Git trees and owner comments."""
from __future__ import annotations

import base64
import copy
import hashlib
import importlib.util
import json
import lzma
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / '.github/scripts/patch_intake.py'
if not CONTROL.is_file():
    CONTROL = Path(__file__).with_name('patch_intake.py')
MODULE = None
if CONTROL.is_file():
    spec = importlib.util.spec_from_file_location('patch_intake', CONTROL)
    MODULE = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = MODULE
    spec.loader.exec_module(MODULE)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class IntakeCoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='l1-core-contract-')
        self.addCleanup(self.tmp.cleanup)
        self.area = Path(self.tmp.name)
        self.repo = self.area / 'repo'; self.repo.mkdir()
        self.git('init', '--initial-branch=main')
        self.git('config', 'user.name', 'L1 synthetic test')
        self.git('config', 'user.email', 'l1-test@example.invalid')
        self.git('config', 'core.quotepath', 'false')
        self.write('geometry-core/value.txt', b'0\n')
        self.write('.github/workflows/keep.yml', b'name: keep\n')
        self.write('公理層.md', b'synthetic immutable fixture\n')
        self.git('add', '-A'); self.git('commit', '-m', 'synthetic base')
        self.base = self.git('rev-parse', 'HEAD').decode().strip()
        test = (b'import unittest\nfrom pathlib import Path\nclass Probe(unittest.TestCase):\n'
                b'    def test_value(self):\n'
                b'        value=(Path(__file__).resolve().parents[1]/"geometry-core/value.txt").read_text()\n'
                b'        self.assertEqual(value,"1\\n","L1_VALUE")\n')
        declaration = {'schema':'geometry-native-suite/1','name':'py:test_probe','order':'new/py__test_probe',
                       'execution':{'kind':'unittest','cmd':['{python}','{root}/tests/_unittest_runner.py','{root}/tests/test_probe.py'],
                                    'needs':[],'timeout':1200,'needs_node':False,'extra_env':{},'label':'tests/test_probe.py'},
                       'files':['tests/test_probe.py'],'expected':{'mode':'pending-ci-census'}}
        self.t_patch,self.t_artifact = self.change({'tests/test_probe.py':test,
            'tests/suites.d/py__test_probe.json':(json.dumps(declaration,indent=2)+'\n').encode()},'T','test',101)
        self.git('commit', '-m', 'synthetic T')
        self.p_patch,self.p_artifact = self.change({'geometry-core/value.txt':b'1\n'},'P','product',102)
        self.git('commit', '-m', 'synthetic P')
        self.comments={101:self.comment(101,self.body(self.t_patch)),102:self.comment(102,self.body(self.p_patch))}
        red={'command':{'profile':'python-unittest','target':'tests/test_probe.py'},
             'expected':{'outcome':'assertion-failure','total':1,
                         'failures':[{'test':'test_probe.Probe.test_value','marker':'L1_VALUE'}]}}
        green=copy.deepcopy(red);green['expected']={'outcome':'pass','total':1}
        self.manifest={'schema':'geometry-patch-intake/1','repository':'ZhiQiYang/geometry-axiom','source_issue':536,
                       'base':{'kind':'commit','value':self.base,'witness_branch':'main'},
                       'branch_hint':'intake/100','title':'合成進件契約',
                       'artifacts':[self.t_artifact,self.p_artifact],
                       'steps':[{'artifact_id':'T','checks':[red]},{'artifact_id':'P','checks':[green]}],
                       'withdrawals':[{'id':'M_VALUE','path':'geometry-core/value.txt','source_sha256':sha(b'1\n'),
                                       'before':'1\n','after':'0\n','checks':[copy.deepcopy(red)]}],
                       'declarations':{'native_suites':[{'id':'py:test_probe','path':'tests/suites.d/py__test_probe.json'}],
                                       'canvas_sections':[]},'unrun':[]}

    def require_control(self):
        self.assertIsNotNone(MODULE, 'L1_CORE_IMPLEMENTATION_PRESENT')

    def git(self,*args):
        result=subprocess.run(['git','-C',str(self.repo),*args],capture_output=True,timeout=20)
        self.assertEqual(result.returncode,0,result.stderr.decode('utf-8','replace'))
        return result.stdout

    def write(self,path,data):
        dest=self.repo/path;dest.parent.mkdir(parents=True,exist_ok=True)
        if data is None:dest.unlink()
        else:dest.write_bytes(data)

    def state(self,path):
        file=self.repo/path
        if not file.exists() and not file.is_symlink():return None
        data=os.readlink(file).encode() if file.is_symlink() else file.read_bytes()
        mode='120000' if file.is_symlink() else ('100755' if file.stat().st_mode & 0o111 else '100644')
        return {'sha256':sha(data),'mode':mode,'bytes':len(data)}

    def change(self,changes,ident='X',role='followup',cid=103):
        before={path:self.state(path) for path in changes}
        for path,data in changes.items():self.write(path,data)
        self.git('add','-A')
        patch=self.git('diff','--cached','--binary','--full-index','--no-ext-diff','--no-renames','HEAD','--')
        files=[]
        for path in sorted(changes):
            old,new=before[path],self.state(path)
            files.append({'path':path,'operation':'add' if old is None else 'delete' if new is None else 'modify',
                          'before':old,'after':new})
        return patch,self.artifact(patch,files,ident,role,cid)

    @staticmethod
    def body(transport):return '原件\n\n```base64\n'+base64.b64encode(transport).decode()+'\n```\n'

    @staticmethod
    def comment(cid,body,issue=536):
        return {'id':cid,'body':body,'user':{'login':'ZhiQiYang','id':59477728,'type':'User'},
                'issue_url':f'https://api.github.com/repos/ZhiQiYang/geometry-axiom/issues/{issue}',
                'html_url':f'https://github.com/ZhiQiYang/geometry-axiom/issues/{issue}#issuecomment-{cid}',
                'created_at':'2026-12-01T00:00:00Z','updated_at':'2026-12-01T00:00:00Z'}

    def artifact(self,patch,files,ident='X',role='followup',cid=103,compression='none'):
        transport=lzma.compress(patch) if compression=='xz' else patch
        return {'id':ident,'role':role,'name':ident+'.patch','compression':compression,
                'comments':[{'id':cid,'body_sha256':sha(self.body(transport).encode())}],
                'transport_bytes':len(transport),'transport_sha256':sha(transport),
                'decoded_bytes':len(patch),'decoded_sha256':sha(patch),'files':files}

    def reject_manifest(self,manifest,marker):
        with self.assertRaises(MODULE.IntakeError,msg=marker):MODULE.parse_manifest(json.dumps(manifest))

    def tree(self):return MODULE.GitTree(self.repo,self.base,self.area/'private')

    def manual_api(self, index=100):
        class PublicReads:
            def __init__(inner):
                inner.calls = []

            def get(inner, path, *, missing_ok=False):
                inner.calls.append(path)
                if path == '/git/ref/heads/main':
                    return {'ref': 'refs/heads/main', 'object': {'type': 'commit', 'sha': self.base}}
                if path == '/git/ref/heads/intake%2F100' and missing_ok:
                    return None
                if path.startswith('/issues/comments/'):
                    key = int(path.split('/')[-1])
                    if key == index:
                        return self.comment(index, '```json\n' + json.dumps(self.manifest) + '\n```')
                    return self.comments[key]
                self.fail('Unexpected public read ' + path)
        return PublicReads()

    def test_manual_receipt_exports_checked_bytes_and_leaves_source_unchanged(self):
        self.require_control()
        api = self.manual_api()
        target = self.area / 'review'
        before = self.git('rev-parse', 'HEAD')
        receipt = MODULE.audit_index(api, 100, self.repo, target)
        self.assertEqual(receipt['test_status'], 'unrun', 'L1_MANUAL_PRESERVES_TEST_BOUNDARY')
        self.assertEqual(receipt['base_sha'], self.base)
        self.assertEqual([s['artifact_id'] for s in receipt['steps']], ['T', 'P'])
        self.assertEqual((target / '01.patch').read_bytes(), self.t_patch)
        self.assertEqual((target / '02.patch').read_bytes(), self.p_patch)
        self.assertEqual(json.loads((target / 'receipt.json').read_bytes()), receipt)
        self.assertEqual(json.loads((target / 'manifest.json').read_bytes()), self.manifest)
        self.assertEqual(self.git('rev-parse', 'HEAD'), before)
        self.assertEqual(self.git('status', '--porcelain'), b'')
        self.assertEqual(len(api.calls), len(set(api.calls)), 'L1_MANUAL_READS_EACH_SOURCE_ONCE')

    def test_manual_invalid_product_leaves_no_delivery(self):
        self.require_control()
        target = self.area / 'review'
        self.manifest['artifacts'][-1]['files'][0]['after']['sha256'] = '0' * 64
        with self.assertRaisesRegex(MODULE.IntakeError, 'L1_FILES_AFTER'):
            MODULE.audit_index(self.manual_api(), 100, self.repo, target)
        self.assertFalse(target.exists(), 'L1_MANUAL_REJECT_PUBLISHES_NOTHING')

    def test_manual_refuses_existing_destination(self):
        self.require_control()
        target = self.area / 'operator-owned'
        target.mkdir()
        original = target / '01.patch'
        original.write_bytes(b'operator-owned')
        with self.assertRaisesRegex(MODULE.IntakeError, 'L1_MANUAL_OUTPUT_EXISTS'):
            MODULE.audit_index(self.manual_api(), 100, self.repo, target)
        self.assertEqual(original.read_bytes(), b'operator-owned')



    def test_manifest_accepts_real_synthetic_artifact(self):
        self.require_control()
        self.assertEqual(MODULE.parse_manifest(json.dumps(self.manifest)),self.manifest,'L1_VALID_MANIFEST')

    def test_manifest_rejects_shell(self):
        self.require_control()
        manifest=copy.deepcopy(self.manifest)
        manifest['steps'][0]['checks'][0]['command']['shell']='echo unavailable'
        self.reject_manifest(manifest,'L1_NO_MANIFEST_SHELL')

    def test_manifest_rejects_unknown_profile(self):
        self.require_control()
        manifest=copy.deepcopy(self.manifest);manifest['steps'][0]['checks'][0]['command']['profile']='arbitrary'
        self.reject_manifest(manifest,'L1_PROFILE_ALLOWLIST')

    def test_manifest_rejects_environment_injection(self):
        self.require_control()
        manifest=copy.deepcopy(self.manifest)
        manifest['steps'][0]['checks'][0]['command']['env']={'NODE_OPTIONS':'inert-negative-fixture'}
        self.reject_manifest(manifest,'L1_NO_MANIFEST_ENV')

    def test_manifest_rejects_command_target_injection(self):
        self.require_control()
        manifest=copy.deepcopy(self.manifest)
        manifest['steps'][0]['checks'][0]['command']['target']='tests/test_probe.py;echo inert'
        self.reject_manifest(manifest,'L1_NO_TARGET_INJECTION')

    def test_manifest_rejects_duplicate_json_keys(self):
        self.require_control()
        text=json.dumps(self.manifest).replace('"schema":', '"schema":"ignored","schema":',1)
        with self.assertRaises(MODULE.IntakeError,msg='L1_NO_DUPLICATE_JSON_KEYS'):MODULE.parse_manifest(text)

    def test_manifest_requires_total(self):
        self.require_control()
        manifest=copy.deepcopy(self.manifest);del manifest['steps'][0]['checks'][0]['expected']['total']
        self.reject_manifest(manifest,'L1_TOTAL_REQUIRED')

    def test_manifest_rejects_step_reordering(self):
        self.require_control()
        manifest=copy.deepcopy(self.manifest);manifest['steps'].reverse()
        self.reject_manifest(manifest,'L1_ORDER_T_THEN_P')

    def test_manifest_rejects_duplicate_artifact_ids(self):
        self.require_control()
        manifest=copy.deepcopy(self.manifest);manifest['artifacts'][1]['id']='T'
        self.reject_manifest(manifest,'L1_UNIQUE_ARTIFACT_ID')

    def test_manifest_rejects_test_without_named_red(self):
        self.require_control()
        manifest=copy.deepcopy(self.manifest);manifest['steps'][0]['checks'][0]['expected']={'outcome':'pass','total':1}
        self.reject_manifest(manifest,'L1_T_MUST_HAVE_NAMED_RED')

    def test_manifest_rejects_product_still_red(self):
        self.require_control()
        manifest=copy.deepcopy(self.manifest);manifest['steps'][1]['checks'][0]['expected']=copy.deepcopy(manifest['steps'][0]['checks'][0]['expected'])
        self.reject_manifest(manifest,'L1_P_MUST_BE_GREEN')

    def test_manifest_rejects_duplicate_failure_ids(self):
        self.require_control()
        manifest=copy.deepcopy(self.manifest)
        failures=manifest['steps'][0]['checks'][0]['expected']['failures'];failures.append(copy.deepcopy(failures[0]))
        self.reject_manifest(manifest,'L1_UNIQUE_FAILURE_ID')

    def test_manifest_rejects_withdrawing_test(self):
        self.require_control()
        manifest=copy.deepcopy(self.manifest);manifest['withdrawals'][0]['path']='tests/test_probe.py'
        self.reject_manifest(manifest,'L1_NO_TEST_WITHDRAWAL')

    def test_manifest_rejects_noop_withdrawal(self):
        self.require_control()
        manifest=copy.deepcopy(self.manifest);manifest['withdrawals'][0]['after']=manifest['withdrawals'][0]['before']
        self.reject_manifest(manifest,'L1_NO_NOOP_WITHDRAWAL')

    def test_extract_owner_index(self):
        self.require_control()
        index=self.comment(100,'說明\n```json\n'+json.dumps(self.manifest)+'\n```\n')
        self.assertEqual(MODULE.extract_manifest(index),self.manifest,'L1_OWNER_INDEX')

    def test_extract_rejects_non_owner(self):
        self.require_control()
        for key,value in [('login','someone-else'),('id',123),('type','Bot')]:
            index=self.comment(100,'```json\n'+json.dumps(self.manifest)+'\n```\n');index['user'][key]=value
            with self.subTest(key=key),self.assertRaises(MODULE.IntakeError,msg='L1_OWNER_LOGIN_ID_TYPE'):
                MODULE.extract_manifest(index)

    def test_extract_rejects_multiple_json_blocks(self):
        self.require_control()
        block='```json\n'+json.dumps(self.manifest)+'\n```\n'
        with self.assertRaises(MODULE.IntakeError,msg='L1_SINGLE_INDEX_BLOCK'):
            MODULE.extract_manifest(self.comment(100,block+block))

    def test_decode_raw_and_xz(self):
        self.require_control()
        for compression in ('none','xz'):
            artifact=self.artifact(self.t_patch,self.t_artifact['files'],'T','test',101,compression)
            transport=lzma.compress(self.t_patch) if compression=='xz' else self.t_patch
            actual=MODULE.decode_artifact(artifact,{101:self.comment(101,self.body(transport))},536)
            self.assertEqual(actual,self.t_patch,'L1_TRANSPORT_BYTES_EXACT')

    def test_decode_identifies_changed_comment(self):
        self.require_control()
        comments=copy.deepcopy(self.comments);comments[101]['body']+='changed'
        with self.assertRaises(MODULE.IntakeError,msg='L1_COMMENT_DIGEST_REQUIRED') as caught:
            MODULE.decode_artifact(self.t_artifact,comments,536)
        self.assertIn('101',str(caught.exception),'L1_DIAGNOSE_CHANGED_SEGMENT')

    def test_decode_rejects_nonowner_chunk(self):
        self.require_control()
        comments=copy.deepcopy(self.comments);comments[101]['user']['id']=123
        with self.assertRaises(MODULE.IntakeError,msg='L1_CHUNK_OWNER_REQUIRED'):
            MODULE.decode_artifact(self.t_artifact,comments,536)

    def test_decode_rejects_cross_issue_chunk(self):
        self.require_control()
        comments=copy.deepcopy(self.comments);comments[101]['issue_url']='https://api.github.com/repos/ZhiQiYang/geometry-axiom/issues/1'
        with self.assertRaises(MODULE.IntakeError,msg='L1_SAME_SOURCE_ISSUE'):
            MODULE.decode_artifact(self.t_artifact,comments,536)

    def test_decode_rejects_transport_hash(self):
        self.require_control()
        artifact=copy.deepcopy(self.t_artifact);artifact['transport_sha256']='0'*64
        with self.assertRaises(MODULE.IntakeError,msg='L1_TRANSPORT_HASH_REQUIRED'):
            MODULE.decode_artifact(artifact,self.comments,536)

    def test_decode_rejects_decoded_size_and_hash(self):
        self.require_control()
        for key,value in [('decoded_bytes',1),('decoded_sha256','0'*64)]:
            artifact=copy.deepcopy(self.t_artifact);artifact[key]=value
            with self.subTest(key=key),self.assertRaises(MODULE.IntakeError,msg='L1_DECODED_BYTES_HASH_REQUIRED'):
                MODULE.decode_artifact(artifact,self.comments,536)

    def test_decode_rejects_invalid_base64(self):
        self.require_control()
        comments=copy.deepcopy(self.comments);comments[101]['body']='```base64\nnot_base64!\n```\n'
        artifact=copy.deepcopy(self.t_artifact);artifact['comments'][0]['body_sha256']=sha(comments[101]['body'].encode())
        with self.assertRaises(MODULE.IntakeError,msg='L1_STRICT_BASE64'):
            MODULE.decode_artifact(artifact,comments,536)

    def test_decode_rejects_two_payload_blocks(self):
        self.require_control()
        comments=copy.deepcopy(self.comments);comments[101]['body']+=comments[101]['body']
        artifact=copy.deepcopy(self.t_artifact);artifact['comments'][0]['body_sha256']=sha(comments[101]['body'].encode())
        with self.assertRaises(MODULE.IntakeError,msg='L1_SINGLE_PAYLOAD_BLOCK'):
            MODULE.decode_artifact(artifact,comments,536)

    def test_decode_rejects_xz_trailing_stream(self):
        self.require_control()
        transport=lzma.compress(self.t_patch)+lzma.compress(b'extra')
        artifact=self.artifact(self.t_patch,self.t_artifact['files'],'T','test',101,'xz')
        artifact.update(transport_bytes=len(transport),transport_sha256=sha(transport))
        body=self.body(transport);artifact['comments'][0]['body_sha256']=sha(body.encode())
        with self.assertRaises(MODULE.IntakeError,msg='L1_SINGLE_XZ_STREAM'):
            MODULE.decode_artifact(artifact,{101:self.comment(101,body)},536)

    def test_decode_enforces_xz_decoded_bound(self):
        self.require_control()
        transport=lzma.compress(b'x'*(16777216+1))
        artifact=self.artifact(b'x',self.t_artifact['files'],'T','test',101,'xz')
        artifact.update(transport_bytes=len(transport),transport_sha256=sha(transport))
        body=self.body(transport);artifact['comments'][0]['body_sha256']=sha(body.encode())
        with self.assertRaises(MODULE.IntakeError,msg='L1_XZ_OUTPUT_BOUND'):
            MODULE.decode_artifact(artifact,{101:self.comment(101,body)},536)

    def test_git_tree_applies_T_then_P_exact_bytes(self):
        self.require_control()
        tree=self.tree();t=tree.apply(self.t_artifact,self.t_patch);p=tree.apply(self.p_artifact,self.p_patch)
        self.assertRegex(t,r'^[0-9a-f]{40}$','L1_T_TREE_ID');self.assertNotEqual(t,p,'L1_SEPARATE_T_P_TREE')
        self.assertEqual(tree.file_bytes('geometry-core/value.txt'),b'1\n','L1_FINAL_PRODUCT_BYTES')
        dest=self.area/'materialized';tree.materialize(dest)
        self.assertEqual((dest/'geometry-core/value.txt').read_bytes(),b'1\n','L1_MATERIALIZED_TREE_BYTES')
        self.assertEqual((dest/'tests/test_probe.py').read_bytes(),self.git('show','HEAD:tests/test_probe.py'),'L1_TEST_BYTES_UNCHANGED')

    def test_git_tree_delete_is_explicit(self):
        self.require_control()
        self.git('reset','--hard',self.base)
        patch,artifact=self.change({'geometry-core/value.txt':None},'P','product')
        tree=self.tree();tree.apply(artifact,patch)
        self.assertNotIn('geometry-core/value.txt',tree.entries(),'L1_EXPLICIT_DELETE')

    def test_git_tree_rejects_unlisted_change(self):
        self.require_control()
        artifact=copy.deepcopy(self.t_artifact);artifact['files'].pop()
        with self.assertRaises(MODULE.IntakeError,msg='L1_NO_UNLISTED_PATH'):
            self.tree().apply(artifact,self.t_patch)

    def test_git_tree_rejects_invented_change(self):
        self.require_control()
        artifact=copy.deepcopy(self.t_artifact);extra=copy.deepcopy(artifact['files'][0]);extra['path']='tests/not-present.py';artifact['files'].append(extra)
        with self.assertRaises(MODULE.IntakeError,msg='L1_NO_INVENTED_PATH'):
            self.tree().apply(artifact,self.t_patch)

    def test_git_tree_rejects_wrong_after_hash(self):
        self.require_control()
        artifact=copy.deepcopy(self.t_artifact);artifact['files'][0]['after']['sha256']='0'*64
        with self.assertRaises(MODULE.IntakeError,msg='L1_AFTER_HASH_REQUIRED'):
            self.tree().apply(artifact,self.t_patch)

    def test_git_tree_rejects_wrong_before_hash(self):
        self.require_control()
        tree=self.tree();tree.apply(self.t_artifact,self.t_patch)
        artifact=copy.deepcopy(self.p_artifact);artifact['files'][0]['before']['sha256']='0'*64
        with self.assertRaises(MODULE.IntakeError,msg='L1_BEFORE_HASH_REQUIRED'):
            tree.apply(artifact,self.p_patch)

    def test_git_tree_rejects_wrong_mode(self):
        self.require_control()
        artifact=copy.deepcopy(self.t_artifact);artifact['files'][0]['after']['mode']='100755'
        with self.assertRaises(MODULE.IntakeError,msg='L1_MODE_EXACT'):
            self.tree().apply(artifact,self.t_patch)

    def test_git_tree_rejects_protected_path_every_step(self):
        self.require_control()
        for protected in ('.github/workflows/keep.yml','.github/actions/new/action.yml',
                          '.github/prompts/new.md','.github/scripts/new.py','公理層.md','nested/公理層.md'):
            self.git('reset','--hard',self.base);self.git('clean','-fd')
            patch,artifact=self.change({protected:b'changed\n'},'T','test')
            private=self.area/('private-'+sha(protected.encode())[:10])
            tree=MODULE.GitTree(self.repo,self.base,private);before=tree.entries()
            with self.subTest(path=protected),self.assertRaises(MODULE.IntakeError,msg='L1_PROTECTED_INTERMEDIATE_TREE'):
                tree.apply(artifact,patch)
            self.assertEqual(tree.entries(),before,'L1_FAILED_APPLY_ATOMIC_TREE')

    def test_git_tree_rejects_symlink(self):
        self.require_control()
        self.git('reset','--hard',self.base)
        link=self.repo/'geometry-core/link.txt';link.symlink_to('value.txt')
        self.git('add','-A');patch=self.git('diff','--cached','--full-index','HEAD','--')
        artifact=self.artifact(patch,[{'path':'geometry-core/link.txt','operation':'add','before':None,'after':self.state('geometry-core/link.txt')}])
        with self.assertRaises(MODULE.IntakeError,msg='L1_NO_SYMLINK_TREE_ENTRY'):
            self.tree().apply(artifact,patch)

    def test_git_tree_rejects_path_traversal_declaration(self):
        self.require_control()
        artifact=copy.deepcopy(self.t_artifact);artifact['files'][0]['path']='../escape'
        with self.assertRaises(MODULE.IntakeError,msg='L1_NO_PATH_TRAVERSAL'):
            self.tree().apply(artifact,self.t_patch)

    def test_materialize_rejects_existing_symlink_parent(self):
        self.require_control()
        tree=self.tree();tree.apply(self.t_artifact,self.t_patch)
        dest=self.area/'output';dest.mkdir();outside=self.area/'outside';outside.mkdir()
        (dest/'tests').symlink_to(outside,target_is_directory=True)
        with self.assertRaises(MODULE.IntakeError,msg='L1_MATERIALIZE_NO_SYMLINK_ESCAPE'):
            tree.materialize(dest)
        self.assertEqual(list(outside.iterdir()),[],'L1_MATERIALIZE_OUTSIDE_UNTOUCHED')

    def test_workspace_rejects_linked_parent_with_identical_leaf_bytes(self):
        self.require_control()
        tree=self.tree();dest=self.area/'workspace';tree.materialize(dest)
        outside=self.area/'outside';outside.mkdir()
        (outside/'value.txt').write_bytes(b'0\n')
        (dest/'geometry-core/value.txt').unlink();(dest/'geometry-core').rmdir()
        (dest/'geometry-core').symlink_to(outside,target_is_directory=True)
        with self.assertRaises(MODULE.IntakeError,msg='L1_WORKSPACE_NO_PARENT_LINK'):
            tree.check_workspace(dest)
        self.assertEqual((outside/'value.txt').read_bytes(),b'0\n','L1_WORKSPACE_OUTSIDE_UNCHANGED')

    def test_workspace_rejects_hardlinked_leaf_with_identical_bytes(self):
        self.require_control()
        tree=self.tree();dest=self.area/'workspace';tree.materialize(dest)
        outside=self.area/'outside.txt';outside.write_bytes(b'0\n')
        (dest/'geometry-core/value.txt').unlink()
        os.link(outside,dest/'geometry-core/value.txt')
        with self.assertRaises(MODULE.IntakeError,msg='L1_WORKSPACE_NO_HARDLINK'):
            tree.check_workspace(dest)
        self.assertEqual(outside.read_bytes(),b'0\n','L1_WORKSPACE_HARDLINK_OUTSIDE_UNCHANGED')

    def test_existing_long_base_paths_do_not_relax_manifest_limit(self):
        self.require_control()
        long_path='archive/'+'a'*130+'/'+'b'*130+'.txt'
        self.git('reset','--hard',self.base)
        self.write(long_path,b'legacy bytes\n');self.git('add','-A');self.git('commit','-m','synthetic long legacy path')
        base=self.git('rev-parse','HEAD').decode().strip()
        tree=MODULE.GitTree(self.repo,base,self.area/'long-private')
        self.assertEqual(tree.file_bytes(long_path),b'legacy bytes\n','L1_BASE_LONG_PATH_PRESERVED')
        dest=self.area/'long-workspace';tree.materialize(dest);tree.check_workspace(dest)
        manifest=copy.deepcopy(self.manifest);manifest['artifacts'][0]['files'][0]['path']=long_path
        with self.assertRaises(MODULE.IntakeError,msg='L1_MANIFEST_PATH_BOUND_UNCHANGED'):
            MODULE.parse_manifest(json.dumps(manifest))


if __name__ == '__main__':unittest.main(verbosity=2)
