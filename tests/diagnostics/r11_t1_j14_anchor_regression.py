#!/usr/bin/env python3
"""J14 exact-site and real apiRequest VM diagnostic, not a browser kill.

The wire-only mutant must reach fetch with the original local receipt/lease
alive; all other commands retain their wire receipts. No C11 oracle changes.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
BASE = "d02b97941778d2a341cf27ba607be3f9df1283f2"
MANIFEST = "geometry-web/timber_reuse_mutations.json"
NAME = "R485_J14_STALE_RECEIPT_ANCHOR"
IDENTIFIER = "J14-unwire-confirm-receipt-id"
VM_JUDGE = r"""
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(process.argv[1],'utf8');
const begin=source.indexOf('async function apiRequest(cmd, roomLease = null) {');
const end=source.indexOf('\nasync function api(cmd)',begin);
assert.ok(begin>=0&&end>begin,'P485_J14_REAL_API_FUNCTION');
async function run(cmd,mutant) {
  const lease={},calls=[],released=[],observed=[];
  const context={performance:{now:()=>1},crypto:{randomUUID:()=> 'owned-request'},
    pageRuntimeVersion:'diagnostic',connection:{session:'owned-session',phase:'ready'},
    pendingApiResults:new Map(),pendingAssemblyConfirmations:new Map(),acknowledgedApiResults:new Set(['previous-request']),
    AbortSignal:{timeout:()=>null},checkApiSession(){},CustomEvent:class{},
    window:{dispatchEvent(){}},
    ReferenceWorkspace:{assertTimberPreviewToken(){},assertAssemblyIdle(){},assertEditable(){},
      beginTimberConfirmation:()=>lease,beginAssemblyConfirmation:()=>lease,
      assemblyConfirmationCurrent:value=>value===lease,
      finishAssemblyConfirmation:value=>released.push(value),observe:(...args)=>observed.push(args)},
    connectionFailed:message=>{throw Error(message);},
    fetch:async(url,options)=>{
      const body=JSON.parse(options.body);calls.push({url,body});
      if(cmd.startsWith('timber-edit-confirm '))
        assert.equal(context.pendingAssemblyConfirmations.get('owned-request'),lease,'P485_J14_LOCAL_LEASE_RETAINS_RECEIPT_ID');
      const unwired=mutant&&cmd.startsWith('timber-edit-confirm ');
      for(const key of ['requestId','session','ack'])
        assert.equal(Object.hasOwn(body,key),!unwired,'P485_J14_ONLY_CONFIRM_WIRE_FIELDS_REMOVED');
      if(!unwired) {
        assert.equal(body.requestId,'owned-request','P485_J14_OTHER_WIRE_RECEIPTS_UNCHANGED');
        assert.equal(body.session,'owned-session','P485_J14_OTHER_WIRE_RECEIPTS_UNCHANGED');
        assert.deepEqual(body.ack,['previous-request'],'P485_J14_OTHER_WIRE_RECEIPTS_UNCHANGED');
      }
      return {ok:true,headers:{get:()=>null},json:async()=>({ok:true,history_changed:false})};
    }};
  vm.createContext(context);vm.runInContext(source.slice(begin,end),context);
  const result=await context.apiRequest(cmd);
  assert.equal(calls.length,1,'P485_J14_CONFIRM_REACHES_FETCH');
  assert.equal(result.ok,true,'P485_J14_CONFIRM_REACHES_FETCH');
  assert.equal(context.pendingApiResults.size,0,'P485_J14_LOCAL_RECEIPT_SETTLES');
  assert.equal(context.pendingAssemblyConfirmations.size,0,'P485_J14_LOCAL_RECEIPT_SETTLES');
  assert.equal(context.acknowledgedApiResults.has('owned-request'),true,'P485_J14_LOCAL_RECEIPT_SETTLES');
  if(cmd.startsWith('timber-edit-confirm '))assert.deepEqual(released,[lease],'P485_J14_LOCAL_RECEIPT_SETTLES');
  assert.equal(observed.length,1,'P485_J14_LOCAL_RECEIPT_SETTLES');
}
(async()=>{for(const cmd of ['timber-edit-confirm token','timber-edit-cancel token','line space 1'])
  await run(cmd,process.argv[2]==='mutant');console.log('P485_J14_WIRE_BOUNDARY_VM_OK');})()
 .catch(error=>{console.error(error);process.exitCode=1;});
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--withdraw", choices=[NAME])
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("p485_anchor_parser", ROOT / "geometry-web/browser_mutation_check.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    current = (ROOT / MANIFEST).read_bytes()
    source = subprocess.check_output(["git", "show", BASE + ":" + MANIFEST], cwd=ROOT) if args.withdraw else current
    report = {"schema": "p485-j14-anchor-regression/1", "acceptance": False,
              "scope": "manifest-anchor-and-real-api-vm", "withdrawal": args.withdraw,
              "base": BASE, "command": [sys.executable, *sys.argv],
              "manifestSha256": sha(source), "currentManifestSha256": sha(current)}
    try:
        with tempfile.TemporaryDirectory(prefix="p485-j14-anchor-") as temporary:
            directory = Path(temporary)
            manifest_file = directory / "manifest.json"
            manifest_file.write_bytes(source)
            manifest = runner.read_manifest(manifest_file)
            mutation = next(row for row in manifest["mutations"] if row["id"] == IDENTIFIER)
            assert len(mutation["changes"]) == 1, "P485_J14_SINGLE_MUTATION_SITE"
            change = mutation["changes"][0]
            assert change["file"] == "geometry-web/app.js", "P485_J14_REAL_APP_TARGET"
            target = runner.safe_path(ROOT, change["file"])
            original = target.read_bytes()
            before, after = change["before"].encode(), change["after"].encode()
            report.update(targetSha256=sha(original), anchorCount=original.count(before),
                          existingAssertions=mutation["assertions"])
            assert report["anchorCount"] == 1, "P485_J14_ANCHOR_EXACTLY_ONCE"
            assert mutation["assertions"] == ["C11_PASTE_ONE_CONFIRM", "C11_PASTE_REQUEST_RECEIPT"], "P485_J14_C11_ORACLES_UNCHANGED"
            # Apply exactly the same literal replacement as the original
            # browser runner, then execute the shipped API function in a VM.
            mutated = original.replace(before, after, 1)
            candidate = directory / "app.js"
            candidate.write_bytes(mutated)
            command = ["node", "--check", str(candidate)]
            syntax = subprocess.run(command, capture_output=True)
            report["syntax"] = {"command": command, "exit": syntax.returncode,
                                "stdout": syntax.stdout.decode(), "stderr": syntax.stderr.decode()}
            assert syntax.returncode == 0, "P485_J14_MUTANT_SYNTAX_VALID"
            vm_runs = []
            original_file = directory / "original-app.js"
            original_file.write_bytes(original)
            for file, mode in ((original_file, "baseline"), (candidate, "mutant"), (original_file, "restored")):
                command = ["node", "-e", VM_JUDGE, str(file), mode]
                result = subprocess.run(command, capture_output=True, timeout=20)
                vm_runs.append({"phase": mode, "exit": result.returncode,
                                "stdout": result.stdout.decode(), "stderr": result.stderr.decode()})
            report["vm"] = vm_runs
            assert all(row["exit"] == 0 for row in vm_runs), "P485_J14_WIRE_BOUNDARY_VM"
            assert before.startswith(b"body: JSON.stringify({ cmd,"), "P485_J14_EXACT_FETCH_BODY_SITE"
            assert b'!cmd.startsWith("timber-edit-confirm ") && requestId' in after, "P485_J14_ONLY_CONFIRM_WIRE_REMOVED"
            report.update(mutatedSha256=sha(mutated), removedBytes=len(original)-len(mutated),
                          rootAppUnchanged=target.read_bytes() == original,
                          rootManifestUnchanged=(ROOT / MANIFEST).read_bytes() == current)
            assert report["rootAppUnchanged"] and report["rootManifestUnchanged"], "P485_J14_CHECKOUT_UNCHANGED"
            report["ok"] = True
    except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        report.update(ok=False, failure=str(error))
    print("P485_J14_ANCHOR " + json.dumps(report, ensure_ascii=False, sort_keys=True), flush=True)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
