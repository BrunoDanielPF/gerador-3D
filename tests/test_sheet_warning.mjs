import test from 'node:test';
import assert from 'node:assert/strict';
import {aspect,sideFirst} from '../web/reference-sheet.js';
const mapping=['front','front_left','left','back_left','back','back_right','right','front_right'];
test('Remapping a side-first sheet removes the advisory',()=>{
 const ratios=[2,1,.8,1,2,1,.8,1];
 assert.equal(sideFirst(ratios,mapping),true);
 assert.equal(sideFirst(ratios,[...mapping.slice(2),...mapping.slice(0,2)]),false);
 ratios[0]=null;
 assert.equal(sideFirst(ratios,mapping),false);
 ratios[0]=1;
 assert.equal(sideFirst(ratios,mapping),false);
});
test('Ignores frame lines, transparent pixels and empty crops',()=>{
 const data=new Uint8ClampedArray(80*80*4).fill(255);
 const crop={width:80,height:80,data};
 assert.equal(aspect(crop),null);
 data.fill(0,0,4*80*2);
 for(let y=20;y<40;y++) for(let x=20;x<60;x++) data[(y*80+x)*4]=120;
 assert.equal(aspect(crop),2);
 data.fill(0);
 assert.equal(aspect(crop),null);
});
