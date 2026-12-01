'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {spawnSync}=require('node:child_process');
const path=require('node:path');

test('G2_NATIVE_SESSION_REOPEN_PRESERVES_SCOPE_OWNERS',()=>{
  assert.ok(process.env.GEOMETRY_TEST_BRIDGE,'G2_REQUIRES_REAL_NATIVE_BRIDGE');
  const python=process.env.PYTHON||(process.platform==='win32'?'python':'python3');
  const result=spawnSync(python,['-B',path.join(__dirname,'g2_cutting_reopen_native.py')],
    {encoding:'utf8',timeout:60000});
  assert.ifError(result.error);
  assert.equal(result.status,0,'G2_NATIVE_SESSION_REOPEN:\n'+result.stdout+result.stderr);
  process.stdout.write(result.stdout);
});
