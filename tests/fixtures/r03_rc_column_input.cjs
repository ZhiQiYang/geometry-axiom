'use strict';
// Test fixture goes through the real N1 public editor and adapter. No duplicate
// RC rectangle conversion is implemented by this producer.
const fs=require('node:fs'),crypto=require('node:crypto');
const {make,context,R}=require('./r13_rc_n1.cjs');
const adapter=require('../../geometry-web/reconstruction-rc-adapter.js');
const request=JSON.parse(fs.readFileSync(0,'utf8'));
const values=request.values||{x:1200,y:600,width:450,depth:450,bottom:0,top:3000,height:3000};
const record=make('rc-column',values).records[0];
const result={adapter:adapter.toGInput([record],request.context||context()),target:request.target||'c1',
 recordFingerprint:crypto.createHash('sha256').update(R.canonical(record)).digest('hex')};
process.stdout.write(JSON.stringify(result)+'\n');
