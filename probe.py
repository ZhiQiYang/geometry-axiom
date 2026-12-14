from pathlib import Path
f = Path('geometry-web/space_model_test.js')
s=f.read_text(encoding='utf8')
old='await click(\'[data-sm-view="iso"]\');await viewport(1280,720);await click(\'#smFit\');'
assert s.count(old)==1 and old in s.splitlines()[1155]
f.write_text(s.replace(old,old.split('await viewport')[0]+'\n'+Path('../audit/observe.js').read_text(encoding='utf8')+'\n'),encoding='utf8')
