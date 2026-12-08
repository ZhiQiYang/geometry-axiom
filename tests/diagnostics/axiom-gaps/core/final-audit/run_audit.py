#!/usr/bin/env python3
"""Existing-test-only final audit; does not add to the twenty new guards."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import sys

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("core_gap_replay",HERE.parent/"replay.py")
replay=importlib.util.module_from_spec(spec);spec.loader.exec_module(replay)
replay.HERE=HERE
replay.BOOTSTRAP=replay.BOOTSTRAP.replace('source.parent==self.kernel',
    'source.parent==getattr(self,config.get("native_parent","kernel"))')

CASES=[
 {"id":"D4-source-frame-domain","clauses":["D4"],"mode":"kernel",
  "source":"geometry-core/geometry_kernel/graph.py",
  "old":"if isinstance(self.value, FrameDef) and self.context.domain is not None and self.value.domain != self.context.domain:","new":"if False:",
  "tests":["tests.test_geometry_kernel_graph.KernelGraphTests.test_source_type_context_and_identity_are_checked"],
  "behavior":"A frame source cannot claim a different coordinate domain from its actual frame."},
 {"id":"I33-exact-cell-midpoint","clauses":["I33"],"mode":"kernel",
  "source":"geometry-core/geometry_kernel/geometry.py",
  "old":"center = tuple(Fraction(grid[a][i]+grid[a][i+1],2) for a,i in enumerate(cell))",
  "new":"center = tuple((grid[a][i]+grid[a][i+1])//2 for a,i in enumerate(cell))",
  "tests":["tests.test_modeling_runtime.ModelingAcceptance.test_vector_edge_contact_does_not_weld"],
  "behavior":"Flooring the exact midpoint erases real one-mm volume cells."},
 {"id":"D10b-R22-negative-odd-band","clauses":["D10b","R22"],"mode":"native",
  "source":"geometry-core/kernel/grid.c",
  "old":"return set&&(row&1)?delta:0;","new":"return set&&(row%2==1)?delta:0;",
  "tests":["tests.test_geo261_native_grid.NativeGrid.test_negative_odd_bands_and_explicit_omission"],
  "behavior":"Signed negative odd bands must receive the same delta as positive odd bands; C remainder == 1 wrongly omits them."},
 {"id":"R19-lower-priority-cannot-cut","clauses":["R19"],"mode":"native","native_parent":"woodworking",
  "source":"geometry-templates/woodworking/native/contacts.c",
  "old":"if (owner_prio >= self->cut_priority) {","new":"if (false) {",
  "tests":["tests.test_geo261_wood_contacts.WoodContacts.test_strict_priority_extension_override_and_full_coord_width"],
  "behavior":"An equal or lower cutting-priority member cannot become the receiving member's cutting stop."},
 {"id":"R20-shared-member-collision","clauses":["R20"],"mode":"native","native_parent":"woodworking",
  "source":"geometry-templates/woodworking/native/world_validation.c",
  "old":"for(size_t i=0;i<context->member_count;++i){WoodWorldMemberFact a;",
  "new":"for(size_t i=0;i<0;++i){WoodWorldMemberFact a;",
  "tests":["tests.test_geo261_wood_world_validation.WoodWorldValidation.test_positive_area_collision_obeys_host_and_placed_membership"],
  "behavior":"Full-world revalidation must compare all placed same-host members in the registered shared collision scope."},
]

def main():
 previous=json.loads((HERE/'results.json').read_text()) if (HERE/'results.json').exists() else []
 records={r['id']:r for r in previous};executed=[]
 for item in CASES:
  if sys.argv[1:] and item['id'] not in sys.argv[1:]:continue
  source=replay.normalized(replay.ROOT/item['source']);old=item['old'].encode();assert source.count(old)==1
  row={**item,'file':item['source'],'line':source[:source.index(old)].count(b'\n')+1,
       'source_sha256':hashlib.sha256(source).hexdigest(),
       'mutant_sha256':hashlib.sha256(source.replace(old,item['new'].encode())).hexdigest(),
       'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=replay.ROOT,text=True).strip()}
  for label,mutant in [('baseline',False),('mutant',True),('restored',False)]:
   row[label]=replay.run_one(item,label,mutant,item['tests'])
  error=(replay.ROOT/row['mutant']['stderr']).read_text()
  row['named_assertion_red']=row['mutant'].get('failures')==1 and row['mutant'].get('errors')==0 and 'AssertionError' in error
  row['non_equivalent']=row['named_assertion_red']
  row['status']='guarded_existing' if row['baseline']['returncode']==0 and row['restored']['returncode']==0 and row['named_assertion_red'] else 'unresolved'
  records[row['id']]=row;executed.append(row)
  (HERE/'results.json').write_text(json.dumps(list(records.values()),ensure_ascii=False,indent=2)+'\n')
 return 0 if executed and all(r['status']=='guarded_existing' for r in executed) else 1

if __name__=='__main__':raise SystemExit(main())
