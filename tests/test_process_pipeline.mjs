import test from 'node:test';
import assert from 'node:assert/strict';
import {pipelineSteps,artifactsForStage,isStageInspectable,ProcessView} from '../web/process.js';
const stages=['references','contours','geometry','alignment','texture','export'].map(id=>({id,label:id}));
const process={stages,stage:'alignment',events:[{stage:'references'},{stage:'geometry'},{stage:'alignment'}]};
const states=(status,p=process,params={})=>pipelineSteps({status,process:p,...params}).map(s=>s.state);
test('shows actual marks and never marks unseen stages done',()=>{
  assert.deepEqual(states('running'),['done','untracked','done','active','waiting','waiting']);
  assert.deepEqual(states('completed'),['done','untracked','done','done','untracked','untracked']);
});
test('preserves completed steps when a job fails or is cancelled',()=>{
  assert.deepEqual(states('failed'),['done','untracked','done','failed','waiting','waiting']);
  assert.deepEqual(states('cancelled'),['done','untracked','done','cancelled','waiting','waiting']);
  assert.deepEqual(states('running',process,{cancel_requested:true}),['done','untracked','done','cancelling','waiting','waiting']);
});
test('handles queued and legacy jobs without fabricated stages',()=>{
  assert.deepEqual(states('queued'),Array(6).fill('waiting'));
  assert.deepEqual(states('queued',null),['waiting']);
  assert.deepEqual(states('running',null),['active']);
  assert.deepEqual(states('completed',null),['done']);
});

test('reused evidence is inspectable and distinguished from new execution',()=>{
  const data={stages,stage:'export',events:[{stage:'contours',origin:'reused'},{stage:'geometry',origin:'reused'},{stage:'texture',origin:'reused'},{stage:'texture'}],artifacts:[{file:'diagnostics/spare-component/masks.jpg',kind:'image',stage:'parts'}]};
  assert.deepEqual(states('completed',data),['untracked','reused','reused','untracked','done','done']);
  assert.equal(artifactsForStage(data,'parts').length,1);
});

test('artifact grouping and manual model selection use only recorded files',()=>{
  const process={events:[{stage:'alignment'}],artifacts:[
    {file:'references/prepared-sheet.png',kind:'image'},
    {file:'process/volume-depth.png',kind:'image'},
    {file:'process/volume.glb',kind:'model'},
    {file:'model.glb',kind:'model',label:'early'},
    {file:'model.glb',kind:'model',label:'final'},
  ]};
  assert.equal(isStageInspectable(process,'alignment'),true);
  assert.equal(isStageInspectable(process,'parts'),false);
  assert.deepEqual(artifactsForStage(process,'parts'),[]);
  assert.deepEqual(artifactsForStage(process,'geometry').map(a=>a.file),['process/volume-depth.png','process/volume.glb']);
  assert.deepEqual(artifactsForStage(process,'texture').map(a=>a.label),['final']);
  const loads=[];
  const view=new ProcessView({},url=>loads.push(url));
  view.update=()=>{};
  view.pickStage({id:'test',process},{id:'geometry'});
  assert.equal(view.hasPinnedModel,true);
  view.pickStage({id:'test',process},{id:'texture'});
  assert.deepEqual(loads,['/models/test/process/volume.glb','/models/test/model.glb']);
});
