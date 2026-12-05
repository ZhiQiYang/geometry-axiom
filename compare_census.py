"""Compare both hosted censuses using only the three set-iterated historical seed IDs."""
import gzip,itertools,zipfile
from common import *
first=saved("run-47476390300/original-census.stdout")
with zipfile.ZipFile(ROOT/"archives/15914955736.zip") as z:
    raw=z.read("candidates.json"); table=json.loads(raw); second=json.loads(z.read("verdict.json"))
assert sha(raw)==second["sha256"] and set(table["groups"]["retired"])=={"M35","M51","M55"}
assert table["counts"]==first["counts"]==second["counts"]=={"ambiguous":71,"no_fresh":78,"retired":3,"other":0}
assert table["anomalies"]==first["anomalies"]==second["anomalies"]==[]
batch=table["batches"][0]["ordered_ids"];tail=batch[-3:];assert set(tail)==set(table["groups"]["retired"])
attempts=[];matches=[]
for order in itertools.permutations(tail):
    table["batches"][0]["ordered_ids"]=batch[:-3]+list(order)
    output=(json.dumps(table,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
    digest=sha(output);attempts.append(dict(retiredVisitOrder=order,sha256=digest))
    if digest==first["sha256"]:matches.append((order,output))
assert len(matches)==1
order,output=matches[0];(ROOT/"original-order-reconstructed.json.gz").write_bytes(gzip.compress(output,mtime=0))
dump("census-order-compare.json",dict(firstFullTableDigest=first["sha256"],secondFullTableDigest=sha(raw),firstRetiredVisitOrder=order,
     secondRetiredVisitOrder=tail,onlyVaryingField="batches[0].ordered_ids[-3:]",attempts=attempts,
     firstSource=47476390300,secondSource=47477439112,observed=table["counts"],verified=True))
print(json.dumps(saved("census-order-compare.json"),ensure_ascii=False))
