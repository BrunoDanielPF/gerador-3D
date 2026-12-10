import test from 'node:test';
import assert from 'node:assert/strict';
import {buildExportChecks} from '../web/export-check.js';
const meta={size_m:2,up_axis:'Y',collision:{file:'collision.glb',type:'convex approximation',triangles:124}};
const model={min:[-1,0,-.5],max:[1,1,.5]};
const hull={min:[-1.002,-.003,-.51],max:[1.01,1.01,.51]};
const states=(...input)=>buildExportChecks(...input).map(row=>row.state);
test('measures bounds but leaves front and convex fit for manual review',()=>{
  assert.deepEqual(states(meta,model,hull),['ok','ok','manual','manual']);
  assert.match(buildExportChecks(meta,model,hull)[3].detail,/124 tri/);
});
test('flags the requested scale, lifted base, unexpected axis and undersized hull',()=>{
  assert.deepEqual(states({...meta,settings:{size_m:3},up_axis:'Z'},{min:[-1,.08,-.5],max:[1,1,.5]},{min:[-.5,0,-.5],max:[.6,1,.5]}),['warn','warn','warn','warn']);
});
test('does not report success for missing or invalid files and missing metadata',()=>{
  assert.deepEqual(states(meta,null,null),['unknown','unknown','manual','warn']);
  assert.deepEqual(states({}, {min:[0,0,0],max:[0,0,0]},null),['unknown','unknown','manual','unknown']);
  assert.deepEqual(states({},model,null),['unknown','ok','manual','unknown']);
});
