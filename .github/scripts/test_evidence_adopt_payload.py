"""L2 writer 的純資料原件映射裁判；所有收據均為明示合成夾具。"""
import copy
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import unittest

SCRIPT = Path(__file__).with_name('evidence_adopt_payload.py')
HEAD = 'b' * 40
MP = '.github/evidence/mutations/'
AP = '.github/evidence/architecture/'
MODULE = None


def enc(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + '\n').encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def zipped(raw):
    result = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=result, mtime=0) as stream:
        stream.write(raw)
    return result.getvalue()


def rows(mapping):
    return [dict(path=p, mode='100644', content=b) for p, b in sorted(mapping.items())]


def key(record):
    # 明確的協定夾具，不呼叫待測 helper 反推期望值。
    return sha(enc(dict(schema='geometry-mutation-input-identity/1',
                        definition_description=record['desc'], record_inputs={},
                        execution_inputs={'platform': 'posix', 'tool_sha256': '1' * 64})))


def mutation():
    ids = ['M' + str(i) for i in range(1, 8)]
    ledger = {rid: dict(desc='synthetic ' + rid, verdict='killed', record_sha256='2' * 64,
                       execution=dict(head=HEAD, platform='posix', tool_sha256='1' * 64)) for rid in ids}
    raw = enc(ledger)
    shards = []
    for name, rid in zip(['core-1', 'core-2', 'core-3', 'core-4', 'bridge-1', 'bridge-2', 'bridge-3'], ids):
        shards.append(dict(schema='geometry-mutation-ci-shard/1', shard=name, ids=[rid],
                           head=HEAD, platform='posix', tool_sha256='1' * 64,
                           supervisor_sha256='3' * 64, run_id='101', run_attempt='1'))
    counts = {n: 0 for n in ('killed', 'crashed', 'equivalent', 'retired', 'survived',
                            'invalid', 'blocked', 'stale', 'unrun')}
    counts['killed'] = len(ids)
    summary = enc(dict(schema='geometry-mutation-ci-summary/1', head=HEAD,
                       ledger_sha256=sha(raw), shards=shards, counts=counts,
                       table_size=7, active=7, binary_bytes_verified=True, full_table_strict_exit=0))
    members = {'summary.json': summary, 'mutants_results.json': raw}
    record = ledger['M1']
    obj = enc(dict(schema='geometry-mutation-record-object/1', id='M1', record=record))
    ref = enc(dict(schema='geometry-mutation-record-ref/1', id='M1', object_sha256=sha(obj),
                   origin_summary_sha256=sha(summary), origin_ledger_sha256=sha(raw)))
    outputs = {MP + 'objects/' + sha(obj) + '.json': obj,
               MP + 'origins/' + sha(summary) + '.json': summary,
               MP + 'ledgers/' + sha(raw) + '.json.gz': zipped(raw),
               MP + 'candidates/M1/' + key(record) + '/' + sha(ref) + '.json': ref,
               MP + 'refs/M1.json': enc(dict(schema='geometry-mutation-record-selector/2', id='M1'))}
    prior = {MP + 'refs/format.json': enc(dict(schema='geometry-mutation-record-store/2'))}
    plan = dict(tasks=[dict(kind='mutation', name='complete')], mutation_ids=['M1'], migration=False)
    return members, outputs, prior, plan


def architecture():
    raw = {name: b'synthetic\n' for name in (
        'product-architecture-scan.json', 'PRODUCT-ARCHITECTURE.md',
        'architecture-cli.stdout', 'architecture-cli.stderr', 'architecture-unit.stdout',
        'architecture-unit.stderr', 'architecture-product.stdout', 'architecture-product.stderr')}
    origin = dict(sourceHead=HEAD, runId='101', runAttempt='1', adoptedMain='a' * 40)
    raw['product-architecture-receipt.json'] = enc(dict(schema='geometry-architecture-ci-receipt/1',
                                                       complete=True, **origin))
    context = dict(schema='geometry-architecture-inputs/1', synthetic=True)
    input_key = sha(json.dumps(context, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())
    bundle = enc(dict(schema='geometry-architecture-bundle/1', inputKey=input_key, context=context,
                      origin=origin, files={name: dict(bytes=len(b), sha256=sha(b)) for name, b in raw.items()}))
    prefix = input_key + '/' + sha(raw['product-architecture-receipt.json']) + '/'
    official = {prefix + name: b for name, b in dict(raw, **{'bundle.json': bundle}).items()}
    return official, {AP + p: b for p, b in official.items()}


class PayloadTests(unittest.TestCase):
    def product(self, marker):
        self.assertTrue(SCRIPT.is_file(), marker + ': 純資料 verifier 尚未實作')
        global MODULE
        if MODULE is None:
            spec = importlib.util.spec_from_file_location('l2_payload_test', SCRIPT)
            MODULE = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = MODULE
            spec.loader.exec_module(MODULE)
        return MODULE

    def verify(self, m, members, output, prior, plan):
        return m.verify_mutation_outputs({'source_head': HEAD}, plan, members, rows(output), prior.get)

    def test_official_mutation_mapping_is_accepted(self):
        m = self.product('P536L2_PAYLOAD_OFFICIAL_MAPPING')
        self.verify(m, *mutation())

    def test_resealed_object_cannot_replace_official_execution(self):
        marker = 'P536L2_PAYLOAD_NO_RESEALED_RECORD'
        m = self.product(marker)
        members, output, prior, plan = mutation()
        path = next(p for p in output if '/objects/' in p)
        value = json.loads(output.pop(path))
        value['record']['execution']['head'] = 'c' * 40
        changed = enc(value)
        output[MP + 'objects/' + sha(changed) + '.json'] = changed
        with self.assertRaises(ValueError, msg=marker):
            self.verify(m, members, output, prior, plan)

    def test_resealed_summary_and_recompressed_different_ledger_are_rejected(self):
        marker = 'P536L2_PAYLOAD_RAW_ORIGIN_BYTES'
        m = self.product(marker)
        for family in ('origins', 'ledgers'):
            members, output, prior, plan = mutation()
            path = next(p for p in output if '/' + family + '/' in p)
            original = output.pop(path)
            changed = original + b' ' if family == 'origins' else zipped(b'{}\n')
            new_path = MP + 'origins/' + sha(changed) + '.json' if family == 'origins' else path
            output[new_path] = changed
            with self.subTest(family=family), self.assertRaises(ValueError, msg=marker):
                self.verify(m, members, output, prior, plan)

    def test_partial_dependency_chain_is_rejected(self):
        marker = 'P536L2_PAYLOAD_COMPLETE_CHAIN'
        m = self.product(marker)
        members, output, prior, plan = mutation()
        del output[next(p for p in output if '/objects/' in p)]
        with self.assertRaises(ValueError, msg=marker):
            self.verify(m, members, output, prior, plan)

    def test_unreferenced_object_cannot_be_smuggled_with_valid_chain(self):
        marker = 'P536L2_PAYLOAD_NO_EXTRA_OBJECT'
        m = self.product(marker)
        members, output, prior, plan = mutation()
        unrelated = enc({'schema': 'geometry-mutation-record-object/1', 'id': 'M999',
                         'record': {'synthetic': 'not from the official ledger'}})
        output[MP + 'objects/' + sha(unrelated) + '.json'] = unrelated
        with self.assertRaises(ValueError, msg=marker):
            self.verify(m, members, output, prior, plan)

    def test_official_original_parts_do_not_mix_attempts(self):
        marker = 'P536L2_PAYLOAD_ORIGINAL_ATTEMPT_BOUNDARY'
        m = self.product(marker)
        members, _, _, _ = mutation()
        summary = json.loads(members['summary.json'])
        summary['shards'][-1]['run_attempt'] = '2'
        members['summary.json'] = enc(summary)
        with self.assertRaises(ValueError, msg=marker):
            m.official_mutation({'source_head': HEAD}, members)

    def test_ids_not_in_rerun_plan_cannot_be_adopted(self):
        marker = 'P536L2_PAYLOAD_RETAIN_CURRENT_FRESH'
        m = self.product(marker)
        members, output, prior, plan = mutation()
        plan['mutation_ids'] = ['M2']
        with self.assertRaises(ValueError, msg=marker):
            self.verify(m, members, output, prior, plan)

    def test_original_summary_must_match_real_head_and_one_attempt(self):
        marker = 'P536L2_PAYLOAD_OFFICIAL_HEAD_ATTEMPT'
        m = self.product(marker)
        for field, value in (('head', 'c' * 40), ('run_attempt', '2')):
            members, output, prior, plan = mutation()
            summary = json.loads(members['summary.json'])
            summary['shards'][-1][field] = value
            members['summary.json'] = enc(summary)
            with self.subTest(field=field), self.assertRaises(ValueError, msg=marker):
                self.verify(m, members, output, prior, plan)

    def migration(self):
        members, output, _, _ = mutation()
        candidate = next(p for p in output if '/candidates/' in p)
        ref = json.loads(output[candidate])
        old_raw = (json.dumps(ref, sort_keys=True, separators=(',', ':')) + '\n').encode()
        prior = {p: b for p, b in output.items() if any('/' + n + '/' in p for n in ('objects', 'origins', 'ledgers'))}
        prior[MP + 'refs/M1.json'] = old_raw
        candidate_path = '/'.join(candidate.split('/')[:-1]) + '/' + sha(old_raw) + '.json'
        adopted = {candidate_path: old_raw,
                   MP + 'refs/M1.json': enc(dict(schema='geometry-mutation-record-selector/2', id='M1')),
                   MP + 'refs/format.json': enc(dict(schema='geometry-mutation-record-store/2'))}
        return {}, adopted, prior, dict(tasks=[], mutation_ids=[], migration=True, migration_ids=['M1'])

    def test_migration_preserves_original_ref_bytes(self):
        m = self.product('P536L2_PAYLOAD_MIGRATION_BYTES')
        self.verify(m, *self.migration())

    def test_migration_cannot_reformat_even_equivalent_reference(self):
        marker = 'P536L2_PAYLOAD_NO_REF_REENCODING'
        m = self.product(marker)
        members, output, prior, plan = self.migration()
        path = next(p for p in output if '/candidates/' in p)
        changed = enc(json.loads(output.pop(path)))
        output['/'.join(path.split('/')[:-1]) + '/' + sha(changed) + '.json'] = changed
        with self.assertRaises(ValueError, msg=marker):
            self.verify(m, members, output, prior, plan)

    def test_migration_cannot_drop_old_reference(self):
        marker = 'P536L2_PAYLOAD_MIGRATION_NO_LOSS'
        m = self.product(marker)
        members, output, prior, plan = self.migration()
        del output[next(p for p in output if '/candidates/' in p)]
        with self.assertRaises(ValueError, msg=marker):
            self.verify(m, members, output, prior, plan)

    def test_migration_cannot_publish_format_without_all_old_references(self):
        marker = 'P536L2_PAYLOAD_COMPLETE_MIGRATION'
        m = self.product(marker)
        members, output, prior, plan = self.migration()
        output = {path: raw for path, raw in output.items() if path == MP + 'refs/format.json'}
        with self.assertRaises(ValueError, msg=marker):
            self.verify(m, members, output, prior, plan)

    def test_migration_requires_explicit_plan(self):
        marker = 'P536L2_PAYLOAD_MIGRATION_PLANNED'
        m = self.product(marker)
        members, output, prior, plan = self.migration()
        plan['migration'] = False
        with self.assertRaises(ValueError, msg=marker):
            self.verify(m, members, output, prior, plan)

    def test_mutation_outputs_reject_symlink_mode_and_duplicate_path(self):
        marker = 'P536L2_PAYLOAD_REGULAR_UNIQUE'
        m = self.product(marker)
        members, output, prior, plan = mutation()
        for change in ('mode', 'duplicate'):
            items = rows(output)
            if change == 'mode':
                items[0]['mode'] = '120000'
            else:
                items.append(copy.deepcopy(items[0]))
            with self.subTest(change=change), self.assertRaises(ValueError, msg=marker):
                m.verify_mutation_outputs({'source_head': HEAD}, plan, members, items, prior.get)

    def test_architecture_bundle_is_exact_official_bytes(self):
        m = self.product('P536L2_PAYLOAD_ARCHITECTURE_BYTES')
        official, output = architecture()
        m.verify_architecture_outputs({'source_head': HEAD},
            dict(tasks=[dict(kind='architecture')]), official, rows(output), {}.get)

    def test_architecture_raw_file_cannot_be_replaced(self):
        marker = 'P536L2_PAYLOAD_NO_ARCHITECTURE_REWRITE'
        m = self.product(marker)
        official, output = architecture()
        path = next(p for p in output if p.endswith('/architecture-cli.stdout'))
        output[path] += b'changed\n'
        with self.assertRaises(ValueError, msg=marker):
            m.verify_architecture_outputs({'source_head': HEAD},
                dict(tasks=[dict(kind='architecture')]), official, rows(output), {}.get)

    def test_architecture_partial_bundle_is_rejected(self):
        marker = 'P536L2_PAYLOAD_ARCHITECTURE_COMPLETE'
        m = self.product(marker)
        official, output = architecture()
        del output[next(p for p in output if p.endswith('/architecture-cli.stderr'))]
        with self.assertRaises(ValueError, msg=marker):
            m.verify_architecture_outputs({'source_head': HEAD},
                dict(tasks=[dict(kind='architecture')]), official, rows(output), {}.get)

    def test_architecture_unofficial_extra_bundle_is_rejected(self):
        marker = 'P536L2_PAYLOAD_NO_EXTRA_ARCHITECTURE'
        m = self.product(marker)
        official, output = architecture()
        output[AP + 'f' * 64 + '/' + 'e' * 64 + '/architecture-cli.stdout'] = b'unrelated\n'
        with self.assertRaises(ValueError, msg=marker):
            m.verify_architecture_outputs({'source_head': HEAD},
                dict(tasks=[dict(kind='architecture')]), official, rows(output), {}.get)

    def test_architecture_existing_identical_members_can_be_retained(self):
        m = self.product('P536L2_PAYLOAD_ARCHITECTURE_KEEP_PRIOR')
        official, output = architecture()
        path = next(p for p in output if p.endswith('/architecture-cli.stderr'))
        prior = {path: output.pop(path)}
        m.verify_architecture_outputs({'source_head': HEAD},
            dict(tasks=[dict(kind='architecture')]), official, rows(output), prior.get)


if __name__ == '__main__':
    unittest.main()
