from pathlib import Path
import json,re,subprocess
test=Path('product/tests/test_source_schedule_app.js')
original=test.read_bytes()
extra=r"""
test('H3_SCOPE_REVIEW_CURRENT_DESTINATION',async()=>{
  const h=harness();h.requiredRows();
  const select=h.element('timberScheduleScope');select.value='surface';await h.fire(select,'change');
  function state(){return {scope:h.element('timberScheduleScope').value,ids:h.element('faceTimberSchedule').querySelectorAll('[data-schedule-timber]').map(row=>row.dataset.scheduleTimber)};}
  const direct=state();assert.deepEqual(direct,{scope:'surface',ids:[]});
  const button=h.element('faceLayerList').querySelectorAll('button').find(b=>b.textContent==='面 9 的鋪排承載面上有 2 支角材 · 前往角材');
  await h.fire(button,'click');const reached=state();
  assert.deepEqual(h.calls.tabs,['timber']);assert.deepEqual(reached,{scope:'surface',ids:[]});
  console.log('H3_SCOPE_HANDOFF '+JSON.stringify({direct,reached,label:button.textContent,tab:h.calls.tabs[0]}));
});
"""
try:
    test.write_bytes(original+b'\n'+extra.encode())
    cp=subprocess.run(['node','--test','--test-reporter=tap','--test-name-pattern=^H3_SCOPE_REVIEW_CURRENT_DESTINATION$','tests/test_source_schedule_app.js'],cwd='product',capture_output=True)
    tap=cp.stdout.decode();Path('out/h3-scope-handoff.tap').write_bytes(cp.stdout);Path('out/h3-scope-handoff.stderr').write_bytes(cp.stderr)
    assert cp.returncode==0 and re.search(r'^# pass 1$',tap,re.M) and re.search(r'^# fail 0$',tap,re.M),tap
    hit=re.search(r'^# H3_SCOPE_HANDOFF (.+)$',tap,re.M);assert hit
    Path('out/h3-scope-handoff.json').write_text(json.dumps(json.loads(hit[1]),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
finally:
    test.write_bytes(original)
