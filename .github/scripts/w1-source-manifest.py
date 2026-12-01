import hashlib
from pathlib import Path
import sys
sys.path.insert(0, 'tests')
import architecture_contract as arch
p=Path('geometry-core/domain-decoupling/product-architecture.json')
m=arch.load_manifest(p)
path='geometry-web/canvas_sections/P5121.js'
row,=[x for x in m['exclusions'] if x['path']==path]
assert row['sha256']=='9f9ed9b85703c9b6f9566d7e3437b30ff81bc5cea1994ef8caa3325d243e2467' and row['hashMode']=='lf'
row['sha256']=hashlib.sha256(Path(path).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
generated=arch.fragment_manifest_files(m)
target='product-architecture.d/exclusions/'+path+'.json'
(p.parent/target).write_bytes(generated[target])
