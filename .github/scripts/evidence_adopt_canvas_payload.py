"""Derive writer-allowed canvas bytes from authenticated originals as data.

Only the trusted main registry is required by Node. PR modules are fetched at
the immutable source head, parsed and hashed in an external data directory;
they are never required, imported, or executed. The existing raw measurement
verifiers remain the authority for counts, timing and driver evidence.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path, PurePosixPath
import posixpath
import subprocess
import tempfile


REGISTRY = Path(__file__).resolve().parents[2] / 'geometry-web/canvas_registry.js'

# This gathers literal dependency names solely to fetch data. Acceptance uses
# the original strict sourceClosure below, including its AST restrictions.
DEPENDENCIES = r"""
const fs=require('node:fs'),p=JSON.parse(fs.readFileSync(0,'utf8'));
const native=process.binding('natives')['internal/deps/acorn/acorn/dist/acorn'];
if(typeof native!=='string')throw Error('R386_CANVAS_SOURCE_PARSER');
const acorn={};require('node:vm').runInNewContext(native,{exports:acorn,module:{exports:acorn}});
const source=Buffer.from(p.source,'base64').toString('utf8').replace(/\r\n/g,'\n');
const tree=acorn.parse(source,{ecmaVersion:'latest',sourceType:p.path.endsWith('.mjs')?'module':'script',allowReturnOutsideFunction:true});
const names=new Set(),literal=n=>n?.type==='Literal'&&typeof n.value==='string'?n.value:null;
function visit(n){
  if(!n||typeof n!=='object')return;
  if(n.type==='CallExpression'&&n.callee?.type==='Identifier'&&n.callee.name==='require'&&n.arguments.length===1){
    const name=literal(n.arguments[0]);if(name!==null)names.add(name);
  }
  if(n.type==='ImportExpression'){const name=literal(n.source);if(name!==null)names.add(name);}
  if(['ImportDeclaration','ExportNamedDeclaration','ExportAllDeclaration'].includes(n.type)&&n.source){
    const name=literal(n.source);if(name!==null)names.add(name);
  }
  for(const v of Object.values(n))if(Array.isArray(v))v.forEach(visit);else if(v&&typeof v==='object')visit(v);
}
visit(tree);process.stdout.write(JSON.stringify([...names].sort()));
"""

DERIVE = r"""
const fs=require('node:fs'),R=require(process.argv[1]);
const p=JSON.parse(fs.readFileSync(0,'utf8'));
const members=Object.fromEntries(Object.entries(p.members).map(([k,v])=>[k,Buffer.from(v,'base64')]));
const manifest=R.parseJson(members['manifest.json'],'manifest.json');
const results=members['stdout.log'].toString('utf8').split(/\r?\n/).filter(line=>line.startsWith('CDP_RESULT '));
R.requireThat(results.length===1,'R386_CANVAS_COST_RESULT_COUNT');
const actual=R.parseJson(results[0].slice(11),'CDP_RESULT');
const proposed={...p.before,assertions:actual?.sections?.[p.id]};
let measured;
if(p.before.execution.kind==='module'){
  measured=R.verifyMeasurement(manifest,members['stdout.log'],members['stderr.log'],proposed,
    R.moduleSourceHash(p.sourceRoot,p.before.execution.module));
}else{
  const entry=R.DRIVER_SECTIONS[p.id];
  R.requireThat(entry&&p.before.execution.driver===entry.driver&&p.before.execution.flag===entry.flag,
    'R386_CANVAS_DRIVER_UNREVIEWED');
  measured=R.verifyDriverMeasurement(members,proposed,
    {sha256:manifest.driver_sha256,dispatchSha256:manifest.dispatch_sha256});
}
const prefix='geometry-web/canvas-registry/costs/'+p.id+'/'+p.artifactId+'/';
const receipt={schema:'geometry-canvas-section-cost/1',artifact:{id:p.artifactId,
  url:'https://api.github.com/repos/ZhiQiYang/geometry-axiom/actions/artifacts/'+p.artifactId,
  path:prefix+'artifact.zip',sha256:p.archiveSha256,runId:measured.runId},measured};
const receiptRaw=R.encode(receipt);
const updated={...p.before,assertions:measured.assertions,
  provenance:{kind:'ci-capture',executionSha:manifest.execution_sha,headSha:manifest.head_sha,
    runId:measured.runId,attempt:measured.attempt},
  cost:{receipt:prefix+'receipt.json',sha256:R.sha(receiptRaw)}};
process.stdout.write(JSON.stringify({
  [prefix+'receipt.json']:Buffer.from(receiptRaw).toString('base64'),
  ['geometry-web/cdp_sections.d/'+p.id+'.json']:Buffer.from(R.encode(updated)).toString('base64')
}));
"""


def _node(core, program, data):
    # Preserve the prior fragment's property order: the official importer uses
    # object spread and JSON.stringify, so its exact bytes depend on this order.
    payload = (json.dumps(data, ensure_ascii=False, allow_nan=False) + '\n').encode()
    completed = subprocess.run(['node', '-e', program, str(REGISTRY)], input=payload,
                               cwd=REGISTRY.parent, capture_output=True, timeout=60)
    core.require(completed.returncode == 0, 'CANVAS_ORIGINAL_VERIFIER',
                 completed.stderr.decode('utf-8', 'replace')[-4000:])
    return core.parse(completed.stdout)


def _relative(core, value):
    core.require(isinstance(value, str) and value and '\\' not in value and '\x00' not in value
                 and not value.startswith('/') and posixpath.normpath(value) == value
                 and all(part not in ('', '.', '..', '.git') for part in value.split('/')),
                 'CANVAS_SOURCE_PATH', value)
    return value


def _module_sources(core, directory, module, prior_bytes):
    pending, stored, visited, byte_count = [module], {}, set(), 0

    def read(name):
        nonlocal byte_count
        name = _relative(core, name)
        if name not in stored:
            raw = prior_bytes(name)
            core.require(raw is None or isinstance(raw, bytes), 'CANVAS_SOURCE_BYTES', name)
            stored[name] = raw
            if raw is not None:
                byte_count += len(raw)
                core.require(len(stored) <= 4096 and byte_count <= 64 * 1024 * 1024, 'CANVAS_SOURCE_SIZE')
                path = directory / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
        return stored[name]

    def resolve(target, seen=None):
        target = _relative(core, target)
        seen = set() if seen is None else set(seen)
        if target in seen:
            return None
        seen.add(target)
        for path in (target, target + '.js', target + '.json'):
            if read(path) is not None:
                return path
        package = read(target + '/package.json')
        if package is not None:
            main = core.parse(package).get('main')
            if isinstance(main, str) and main:
                value = resolve(posixpath.normpath(posixpath.join(target, main)), seen)
                if value is not None:
                    return value
        for path in (target + '/index.js', target + '/index.json'):
            if read(path) is not None:
                return path
        return None

    while pending:
        name = _relative(core, pending.pop())
        if name in visited:
            continue
        visited.add(name)
        raw = read(name)
        core.require(raw is not None, 'CANVAS_SOURCE_DEPENDENCY', name)
        if PurePosixPath(name).suffix not in ('.js', '.cjs', '.mjs'):
            continue
        dependencies = _node(core, DEPENDENCIES, {'path': name, 'source': base64.b64encode(raw).decode('ascii')})
        for dependency in dependencies:
            if not dependency.startswith('.'):
                continue  # The original strict checker rejects unapproved packages.
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name), dependency))
            resolved = resolve(target)
            core.require(resolved is not None, 'CANVAS_SOURCE_DEPENDENCY', name + ' -> ' + dependency)
            pending.append(resolved)


def verify_canvas_outputs(core, context, canvas_map, files, prior_bytes):
    """Require every canvas candidate byte to equal original-tool derivation.

``prior_bytes`` reads regular Git blobs at the already authenticated source
head; it must return None for absent paths and must never execute their data.
The caller has already authenticated each official archive/run/job/attempt.
"""
    expected = {}
    for section, (item, archive) in canvas_map.items():
        core.require(item.get('name') == section and item.get('kind') == 'canvas', 'CANVAS_TASK_IDENTITY')
        members = core.zip_members(archive)
        core.require({'manifest.json', 'stdout.log', 'stderr.log'} <= members.keys(), 'CANVAS_ORIGINAL_MEMBERS')
        manifest = core.parse(members['manifest.json'])
        core.require(manifest.get('execution_sha') == context['source_head']
                     and manifest.get('head_sha') == context['source_head']
                     and manifest.get('run_id') == str(item['run_id'])
                     and manifest.get('run_attempt') == str(item['run_attempt']), 'CANVAS_PUBLISH_ORIGIN')
        before_raw = prior_bytes('geometry-web/cdp_sections.d/' + section + '.json')
        core.require(isinstance(before_raw, bytes), 'CANVAS_PRIOR_DECLARATION')
        before = core.parse(before_raw)
        core.require(before.get('schema') == 'geometry-canvas-section/1' and before.get('id') == section
                     and before.get('execution', {}).get('kind') in ('module', 'driver'), 'CANVAS_PRIOR_DECLARATION')
        if before['execution']['kind'] == 'driver':
            core.require(all(len(raw) <= 16777216 for raw in members.values())
                         and sum(map(len, members.values())) <= 67108864, 'CANVAS_ORIGINAL_SIZE')
        else:
            core.require(all(len(members[name]) <= 16777216
                             for name in ('manifest.json', 'stdout.log', 'stderr.log')), 'CANVAS_ORIGINAL_SIZE')
        with tempfile.TemporaryDirectory(prefix='l2-canvas-source-data-') as temp:
            source = Path(temp)
            if before['execution']['kind'] == 'module':
                core.require(before['execution'].get('module') == 'geometry-web/canvas_sections/' + section + '.js',
                             'CANVAS_SOURCE_MODULE')
                _module_sources(core, source, before['execution']['module'], prior_bytes)
            result = _node(core, DERIVE, {
                'id': section, 'before': before, 'sourceRoot': str(source), 'artifactId': item['artifact_id'],
                'archiveSha256': core.sha(archive),
                'members': {name: base64.b64encode(raw).decode('ascii') for name, raw in members.items()}})
        prefix = 'geometry-web/canvas-registry/costs/%s/%d/' % (section, item['artifact_id'])
        core.require(set(result) == {prefix + 'receipt.json', 'geometry-web/cdp_sections.d/' + section + '.json'},
                     'CANVAS_DERIVED_PATHS')
        expected.update({name: base64.b64decode(raw, validate=True) for name, raw in result.items()})
        expected[prefix + 'artifact.zip'] = archive
    selected = [row for row in files if row['path'].startswith(('geometry-web/cdp_sections.d/',
                                                               'geometry-web/canvas-registry/costs/'))]
    core.require(len(selected) == len(expected) and {row['path'] for row in selected} == set(expected),
                 'CANVAS_EXACT_OUTPUTS')
    for row in selected:
        core.require(row.get('mode') == '100644' and row.get('content') == expected[row['path']],
                     'CANVAS_DERIVED_BYTES', row['path'])
