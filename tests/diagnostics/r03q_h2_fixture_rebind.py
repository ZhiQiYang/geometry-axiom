"""Reproduce the frozen seed with verified old bytes; compare all H2 values.

Neither the original generator's strict --check nor its golden is changed.
The exact inverse of the two explained source changes must reproduce every
historical source hash before that old full-byte check runs. Current H2 output
is checked separately, including every member and real source provenance.
"""
from pathlib import Path
import argparse, hashlib, json, subprocess, sys, tempfile, types
ADAPTER="tests/diagnostics/r03_openings_q_oracle/adapter.py"
API="tests/r03_composition/api.py"
SEED="tests/diagnostics/r03q_seed_fixture.py"
GOLDEN="tests/fixtures/r03q-y1-seed-golden.json"
GOLDEN_SHA="087ceefa076e4a0ad3dc7bb50e26fbd6a41521faf2b805d1b81929fcee6ceb6d"
OLD_API="8be626c271678d4c157acf233e3cf313b0f59e8bf82d4802948e23455ffd9855"
NEW_API="a7d2c0e1f61476089876346bd2185e238e61ee8ab3d376d6c30a1e71bf72665d"
API_ADDITION=(b'    if isinstance(case, dict) and case.get("schema") == "r03-composition/2":\n'
 b'        from .beam_api import evaluate as evaluate_beam\n'
 b'        return evaluate_beam(case)\n')
ADAPTER_NOTE=(b'    # #533 adds only the /2 beam dispatch; Q still supplies /1 cases.\n'
 b'    # The old /1 evaluator body and the other six source pins are unchanged.\n')
# Stack merge (train 4 section 3 H3 #563 x section 5-1 H2): the adapter's expected
# member geometry also carries the three H3 source-range keys. Exact inverse:
ADAPTER_H3_CALL=(b"                axes=[length_axis,cross_axis,[0,0,1]],**_source_range(member))\n",
 b"                axes=[length_axis,cross_axis,[0,0,1]])\n")
ADAPTER_H3_START=b"\n\n# Every Q case seeds exactly `line surface 1`"
ADAPTER_H3_END=b"max=[r[2], r[3], member['z1']]))\n"
def adapter_without_h3(adapter):
 assert adapter.count(ADAPTER_H3_CALL[0])==1 and adapter.count(ADAPTER_H3_START)==1 and adapter.count(ADAPTER_H3_END)==1,"H2_Q_SEED_EXACT_ADAPTER_H3_INVERSE"
 start=adapter.index(ADAPTER_H3_START);end=adapter.index(ADAPTER_H3_END)+len(ADAPTER_H3_END)
 return (adapter[:start]+adapter[end:]).replace(*ADAPTER_H3_CALL)
def sha(data): return hashlib.sha256(data).hexdigest()
def check(root):
 root=Path(root).resolve(); frozen=(root/GOLDEN).read_bytes(); golden=json.loads(frozen)
 assert len(frozen)==6292 and sha(frozen)==GOLDEN_SHA,"H2_Q_SEED_FROZEN_FULL_BYTES"
 adapter=(root/ADAPTER).read_bytes(); api=(root/API).read_bytes()
 assert sha(api)==NEW_API,"H2_Q_SEED_CURRENT_API_PIN"
 assert api.count(API_ADDITION)==1,"H2_Q_SEED_EXACT_API_INVERSE"
 assert adapter.count(ADAPTER_NOTE)==1 and adapter.count(NEW_API.encode())==1,"H2_Q_SEED_EXACT_ADAPTER_INVERSE"
 old={API:api.replace(API_ADDITION,b""),ADAPTER:adapter_without_h3(adapter).replace(ADAPTER_NOTE,b"").replace(NEW_API.encode(),OLD_API.encode())}
 assert sha(old[API])==OLD_API==golden["sources"][API],"H2_Q_SEED_OLD_API_BYTES"
 with tempfile.TemporaryDirectory(prefix="h2-q-verified-history-") as folder:
  history=Path(folder)
  for name,digest in golden["sources"].items():
   data=old[name] if name in old else (root/name).read_bytes()
   assert sha(data)==digest,"H2_Q_SEED_EVERY_HISTORICAL_SOURCE: "+name
   dest=history/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
  command=[sys.executable,"-B",str(root/SEED),"--repo",str(history),"--check",str(root/GOLDEN)]
  result=subprocess.run(command,cwd=root,capture_output=True,text=True,timeout=120)
  assert result.returncode==0,"H2_Q_SEED_ORIGINAL_STRICT_CHECK: "+result.stderr
  assert json.loads(result.stdout)["fixture_sha256"]==GOLDEN_SHA,"H2_Q_SEED_FULL_BYTE_REPRODUCTION"
 data=(root/SEED).read_bytes()
 assert sha(data)==golden["sources"][SEED],"H2_Q_SEED_GENERATOR_UNCHANGED"
 module=types.ModuleType("h2_q_live_seed_generator");module.__file__=str(root/SEED)
 exec(compile(data,module.__file__,"exec"),module.__dict__)
 current,_,_=module.generate(root)
 assert set(current)==set(golden),"H2_Q_SEED_COMPLETE_FIELD_SET"
 for name in set(golden)-{"sources"}:
  assert current[name]==golden[name],"H2_Q_SEED_ALL_CURRENT_VALUES_EXACT: "+name
 assert set(current["sources"])==set(golden["sources"]),"H2_Q_SEED_PROVENANCE_FIELD_SET"
 changed={name for name in golden["sources"] if current["sources"][name]!=golden["sources"][name]}
 assert changed=={ADAPTER,API},"H2_Q_SEED_ONLY_TWO_EXPLAINED_SOURCE_CHANGES"
 for name,digest in current["sources"].items():
  assert digest==sha((root/name).read_bytes()),"H2_Q_SEED_CURRENT_PROVENANCE_IS_REAL: "+name
 assert (root/GOLDEN).read_bytes()==frozen,"H2_Q_SEED_GOLDEN_NOT_REWRITTEN"
 return dict(official_receipt=False,historical_check_exit=result.returncode,
  historical_check_stdout=result.stdout,historical_check_stderr=result.stderr,
  golden_bytes=len(frozen),golden_sha256=GOLDEN_SHA,current_generated_sha256=sha(module.encode(current)),
  all_non_source_fields_equal=True,changed_sources={name:dict(old=golden["sources"][name],new=current["sources"][name]) for name in sorted(changed)})
if __name__=="__main__":
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--repo",type=Path,required=True)
 args=parser.parse_args();print(json.dumps(check(args.repo),ensure_ascii=False,indent=2))
