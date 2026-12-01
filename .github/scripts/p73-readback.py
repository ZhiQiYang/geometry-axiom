import json,sys
from pathlib import Path
root=Path(sys.argv[1])
rows=[]
target='明示捨棄後新邊界不沿用舊頂點或擴大量且原始配置可保存'
def req(ok,reason):
 if not ok:raise ValueError(reason)
for stage,want in [('original',1),('fixed',0),('withdrawn',1),('restored',0)]:
 lines=(root/(stage+'.log')).read_text().splitlines()
 rc=int((root/(stage+'.exit')).read_text())
 def records(k):
  p='P73_DIAG_'+k+' ';return [json.loads(x[len(p):]) for x in lines if x.startswith(p)]
 pending,=records('PENDING');samples=records('SAMPLE');source,=records('SOURCE')
 req(rc==want,(stage,'exit',rc,want))
 req(pending['selected']=='802' and pending['grows'][0]=='120' and pending['oldVertexValue']=='90' and pending['oldVertexExists'] and not pending['saveEnabled'] and pending['worldUnchanged'],(stage,'old form',pending))
 req(len(pending['options'])==5 and any(text.endswith('(100, 200)') for _,text in pending['options']) and not any(text.endswith('(0, 600)') for _,text in pending['options']),(stage,'host vertices',pending))
 req(len(pending['requests'])==1 and pending['requests'][0]['ok'] and not pending['requests'][0]['released'] and pending['requests'][0]['fingerprint'],(stage,'native held',pending))
 req(len(samples)==2 and samples[0]['value'] is bool(want) and samples[1]['value'] is False,(stage,'causality',samples))
 req(lines.count('P73_DIAG_RELEASE_AFTER_TWO_ORIGINAL_EVALUATIONS')==1,(stage,'release'))
 if want:
  req(any('assertion failed: '+target in l for l in lines),(stage,'wrong red'))
  req('igGrow' in samples[1]['expression'],(stage,'missing original assertion'))
 else:
  final,=records('RESULT')
  req(final['selected']==final['rawBoundary']=='802' and final['grows']==['0']*4 and not final['oldVertexExists'] and final['worldUnchanged'] and final['saveEnabled'],(stage,'new UI state',final))
  req(len(final['requests'])>=2 and all(r['released'] and r['ok'] for r in final['requests']),(stage,'real native response',final))
  req(any(target in l and '✓' in l for l in lines),(stage,'missing original pass'))
  req('(0, 600)' in samples[1]['expression'],(stage,'early delivery'))
 rows.append({'stage':stage,'exit':rc,'source':source,'before':pending,'observations':samples,'final':None if want else final})
req(rows[0]['source']['candidate']==rows[2]['source']['candidate']==rows[0]['source']['baseline'] and rows[1]['source']['candidate']==rows[3]['source']['candidate']!=rows[0]['source']['candidate'],'source digest')
(root/'verified.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
print('P73B 1/0/1/0')

