import json,os,pathlib,collections
root=pathlib.Path(os.environ['TIME_AUDIT_DIR'])
info=json.loads((root/'driver.json').read_bytes())
events=sorted(info.pop('events'))
active=collections.Counter()
points=[]
for start,end,k in events:
    group='timer' if k.startswith('timer/') else ('input' if k.startswith('Input.') else 'settle' if k.endswith('settle') else 'frame' if k.endswith('frame') else 'evaluate' if k.startswith('Runtime.') else 'other')
    points.extend([(start,1,group),(end,-1,group)])
times=collections.Counter()
last=0
for t,sign,g in sorted(points):
    present='+'.join(sorted(k for k,v in active.items() if v))
    if present:times[present]+=(t-last)*1e-6
    active[g]+=sign
    last=t
src=pathlib.Path(os.environ['GEOMETRY_FEEDBACK_DIR'])/'wait-trace.jsonl'
locks=collections.defaultdict(list)
stats=collections.Counter()
for line in src.open('rb'):
    row=json.loads(line)
    stage=row['stage']
    stats[stage]+=1
    for k in ('seconds','heldSeconds'):
        if k in row:locks[stage+'.'+k].append(row[k])
def lockstats(l):
    return [len(l),round(sum(l),3),round(max(l),4)]
out={'wall':round(info['wallMs']/1000,3),'unmatched':info['unmatched'],'code':info['code'],
     'driverSeconds':{k:round(v,3) for k,v in times.most_common()},
     'counts':dict(stats),'server':{k:lockstats(v) for k,v in locks.items()},
     'driver':{k:[v['calls'],round(v['ms']/1000,3)] for k,v in sorted(info['stats'].items(),key=lambda pair:-pair[1]['ms'])}}
(root/'metrics.json').write_text(json.dumps(out,indent=2))
print('WAIT_METRICS',json.dumps(out))
