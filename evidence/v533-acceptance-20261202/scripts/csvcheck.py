import csv, sys, collections, hashlib
f=sys.argv[1]; raw=open(f,'rb').read()
rows=list(csv.DictReader(open(f,encoding='utf-8-sig',newline='')))
kinds=collections.Counter(r['row_kind'] for r in rows)
pieces=[r for r in rows if r['row_kind']=='piece']; ends=[r for r in rows if r['row_kind']=='end']
print('sha256',hashlib.sha256(raw).hexdigest(),'rows',len(rows),dict(kinds),'status',{r['plan_status'] for r in rows})
by=collections.defaultdict(list)
for p in pieces: by[p['stock_label']].append(p)
ok=True; T=dict(stock=0,cut=0,kerf=0,left=0,trim=0)
for e in sorted(ends,key=lambda r:r['stock_label']):
    ps=sorted(by[e['stock_label']],key=lambda r:int(r['seq']))
    L=int(e['stock_length_mm']); cut=sum(int(p['cut_length_mm']) for p in ps); fin=sum(int(p['finished_length_mm']) for p in ps)
    kerf=sum(int(p['kerf_mm']) for p in ps[1:])  # kerf between consecutive pieces
    tail=int(e['tail_consumed_mm'] or 0); left=int(e['leftover_mm'] or 0); head=int(e['head_trim_mm'] or 0)
    # tail_consumed includes the kerf after last piece (if any) -> report separately
    lhs=head+cut+kerf+tail+left
    good=(lhs==L); ok&=good
    T['stock']+=L;T['cut']+=cut;T['kerf']+=kerf+tail;T['left']+=left;T['trim']+=head
    print(f"{e['stock_label']}: 原材{L} = 成品{fin}(裁長{cut}, 件數{len(ps)}, 長度{[int(p['cut_length_mm']) for p in ps]}) + 鋸路{kerf+tail}(件間{kerf}+尾{tail}) + 端修{head} + 餘料{left} [{e['leftover_class']}] -> {'OK' if good else 'MISMATCH '+str(lhs)}")
ids=[p['timber_id'] for p in pieces]
print('pieces',len(pieces),'unique timbers',len(set(ids)),'stocks',len(ends),'totals',T,'sum check',T['cut']+T['kerf']+T['left']+T['trim']==T['stock'])
print('ALL_OK' if ok and len(set(ids))==len(ids) else 'FAIL')
