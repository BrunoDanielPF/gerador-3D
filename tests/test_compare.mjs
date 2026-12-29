import assert from 'node:assert/strict';
import test from 'node:test';
import {comparableViews,comparableModels,ComparisonView} from '../web/compare.js';
const camera={position:[4,1,0],target:[0,1,0],fov:40};

test('scale review requires an accepted isolated pair with safe paths',()=>{
  const review={geometry_preview_accepted:true,applied_to_final_model:false,
    control:'diagnostics/shape-scale/original.glb',preview:'diagnostics/shape-scale/shared.glb'};
  const variants=comparableModels({shape_scale_review:review});
  assert.deepEqual(variants.map(v=>v.file),['model.glb',review.control,review.preview]);
  assert.match(variants[2].note,/pintura.*validação/);
  for(const bad of [{geometry_preview_accepted:false},{applied_to_final_model:true},
    {control:'diagnostics/../original.glb'},{preview:'https://example.com/shared.glb'}]){
    assert.equal(comparableModels({shape_scale_review:{...review,...bad}}).length,1);
  }
});

test('head cycle exposes only accepted isolated candidates and never refused attempts',()=>{
  const head={paint_candidate_accepted:true,applied_to_final_model:false,preview:'diagnostics/head-quality/candidate.glb'};
  assert.equal(comparableModels({head_quality_cycle:head}).length,2);
  for(const bad of [{...head,paint_candidate_accepted:false},{...head,preview:'../candidate.glb'},{...head,applied_to_final_model:true}])assert.equal(comparableModels({head_quality_cycle:bad}).length,1);
});

test('body paint review adds a separate candidate without replacing the current model',()=>{
  const body={experimental:true,geometry_changed:false,preview:'diagnostics/body-alignment/candidate.glb'};
  const variants=comparableModels({body_panel_review:body});
  assert.equal(variants[0].file,'model.glb');assert.equal(variants.length,2);assert.match(variants[1].label,/parcial/);
  for(const preview of ['../candidate.glb','https://example.com/candidate.glb'])assert.equal(comparableModels({body_panel_review:{...body,preview}}).length,1);
  assert.equal(comparableModels({body_panel_review:{...body,geometry_changed:true}}).length,1);
});

test('spare component review compares the unchanged geometry control with an explicit partial candidate',()=>{
  const component={experimental:true,geometry_changed:false,control:'diagnostics/spare-component/control.glb'};
  const models=comparableModels({spare_component_paint:component});
  assert.match(models[0].label,/candidato parcial/);assert.equal(models.at(-1).file,component.control);
  for(const control of ['../control.glb','https://example.com/control.glb'])assert.equal(comparableModels({spare_component_paint:{...component,control}}).length,1);
  assert.equal(comparableModels({spare_component_paint:{...component,geometry_changed:true}}).length,1);
});
test('normal transfer exposes an actual baseline only when a normal map exists',()=>{
  const lod={normal_map:{matched_fraction:.9},diagnostic_models:{'normal-baseline':'diagnostics/normal-transfer/baseline.glb'}};
  assert.equal(comparableModels({lods:[lod]})[1].label,'Sem mapa de relevo · controle');
  assert.equal(comparableModels({lods:[{...lod,normal_map:null}]}).length,1);
  assert.equal(comparableModels({lods:[{...lod,diagnostic_models:{'normal-baseline':'diagnostics/../outside.glb'}}]}).length,1);
});
test('dense volume can be inspected without replacing the final model or allowing external paths',()=>{
  const models=comparableModels({high_mesh:'model-high.glb'});
  assert.deepEqual(models.map(x=>x.file),['model.glb','model-high.glb']);
  assert.match(models[1].note,/antes dos refinamentos/);
  for(const high_mesh of ['https://example.com/model-high.glb','../model-high.glb'])assert.equal(comparableModels({high_mesh}).length,1);
});
test('pairs only real named crops with valid matching cameras, in sheet order',()=>{
  const reference_images={right:'reference-right.png',front:'reference-front.png',left:'reference-left.png',back:'missing.png',front_left:'reference-front_left.png'};
  const reference_cameras={front:camera,left:{...camera,projection_enabled:false},right:{...camera,fov:0},back:camera};
  const result=comparableViews({reference_images,reference_cameras});
  assert.deepEqual(result.map(x=>x.role),['front','left']);
  assert.equal(result[1].camera.projection_enabled,false);
  assert.deepEqual(comparableViews({reference_camera:camera}),[]);
});

test('offers a structural prototype only as a separate local comparison model',()=>{
  assert.equal(comparableModels({}).length,1);
  const spare={applied_to_final_model:false,preview:'diagnostics/spare-depth/v2-spare-volume.glb'};
  const models=comparableModels({structural_experiments:{spare}});
  assert.equal(models[0].file,'model.glb');assert.equal(models.length,2);
  assert.match(models[1].note,/pintura não foi aplicada/);
  for(const preview of ['https://example.com/model.glb','../model.glb','diagnostics/../../model.glb']){
    assert.equal(comparableModels({structural_experiments:{spare:{...spare,preview}}}).length,1);
  }
});

test('switching prototype preserves the selected camera and ignores an older load failure',async()=>{
  const e=()=>({hidden:true,attrs:{},classList:{toggle(){},remove(){}},style:{setProperty(){}},setAttribute(k,v){this.attrs[k]=v;},replaceChildren(){},focus(){},scrollIntoView(){}});
  globalThis.document={createElement:e};
  const nodes=Object.fromEntries(['toggle','root','angles','models','image','imageError','viewport','status','close','floor'].map(k=>[k,e()]));
  const pending=[],captures=[];
  const vm=new ComparisonView(nodes,()=>({load(url){return new Promise((resolve,reject)=>pending.push({url,resolve:()=>{this.object={};resolve();},reject}));},
    referenceView(c){captures.push(c);},originHeight(){return 78;},dispose(){}}));
  const back={...camera,position:[0,1,-4]};
  vm.setJob('/models/test',{reference_images:{left:'reference-left.png',back:'reference-back.png'},reference_cameras:{left:camera,back},
    structural_experiments:{spare:{applied_to_final_model:false,preview:'diagnostics/spare-depth/v2-spare-volume.glb'}}});
  vm.open();vm.select(vm.views[1]);vm.selectModel(vm.variants[1]);
  assert.equal(pending[1].url,'/models/test/diagnostics/spare-depth/v2-spare-volume.glb');
  pending[1].resolve();await Promise.resolve();pending[0].reject(new Error('old request'));await Promise.resolve();await Promise.resolve();
  assert.deepEqual(captures,[back]);assert.match(nodes.status.textContent,/Protótipo separado/);
  assert.equal(nodes.image.src,'/models/test/reference-back.png');
  vm.hide();
});
test('a late model load uses the last selected angle and disposal prevents stale camera updates',async()=>{
  const e=()=>({hidden:true,attrs:{},classList:{toggle(){},remove(){}},style:{setProperty(){}},setAttribute(k,v){this.attrs[k]=v;},replaceChildren(){},focus(){},scrollIntoView(){}});
  globalThis.document={createElement:e};
  const nodes=Object.fromEntries(['toggle','root','angles','image','imageError','viewport','status','close','floor'].map(k=>[k,e()]));
  const captures=[];let pending;
  const vm=new ComparisonView(nodes,()=>({
    load(){return new Promise(resolve=>{pending=()=>{this.object={};resolve();};});},
    referenceView(c){captures.push(c);},originHeight(){return 78;},dispose(){captures.push('disposed');},
  }));
  const front={...camera,position:[0,1,4]};
  vm.setJob('/models/test',{reference_images:{front:'reference-front.png',left:'reference-left.png'},reference_cameras:{front,left:camera}});
  vm.open();assert.equal(nodes.image.src,'/models/test/reference-left.png');
  vm.select(vm.views[0]);pending();await Promise.resolve();
  assert.deepEqual(captures,[front]);
  assert.equal(nodes.image.src,'/models/test/reference-front.png');
  vm.hide();vm.open();vm.hide();pending();await Promise.resolve();
  assert.deepEqual(captures,[front,'disposed','disposed']);
  assert.equal(nodes.root.hidden,true);
});

test('compares both spare paint variants without replacing the main model or accepting unsafe paths',()=>{
  const variants=comparableModels({structural_experiments:{spare_paint:{applied_to_final_model:false,baseline:'diagnostics/spare-paint/baseline.glb',preview:'diagnostics/spare-paint/by-part.glb'}}});
  assert.deepEqual(variants.map(v=>v.file),['model.glb','diagnostics/spare-paint/baseline.glb','diagnostics/spare-paint/by-part.glb']);
  assert.match(variants[2].note,/cor estimada/);
  assert.equal(comparableModels({structural_experiments:{spare_paint:{applied_to_final_model:false,preview:'diagnostics/../../outside.glb'}}}).length,1);
  assert.equal(comparableModels({structural_experiments:{spare_paint:{applied_to_final_model:true,preview:'diagnostics/spare-paint/by-part.glb'}}}).length,1);
});

test('hat experiment exposes its real baseline without replacing unrelated model labels',()=>{
  const meta={hat_paint:{experimental:true},structural_experiments:{hat_paint:{applied_to_final_model:false,baseline:'diagnostics/hat-paint/baseline/model.glb'}}};
  const models=comparableModels(meta);
  assert.equal(models.length,2);assert.equal(models[0].file,'model.glb');assert.match(models[0].note,/ainda não/);
  assert.equal(models[1].file,'diagnostics/hat-paint/baseline/model.glb');
  assert.equal(comparableModels({...meta,hat_paint:{experimental:false}}).length,1);
  assert.equal(comparableModels({...meta,structural_experiments:{hat_paint:{applied_to_final_model:false,baseline:'diagnostics/../outside.glb'}}}).length,1);
});


test('reviewed oblique cameras pair with exactly their own crops and never replace cardinal views',()=>{
  const front={position:[0,1,4],target:[0,1,0],fov:40};
  const oblique={position:[-3,3,4],target:[0,1,0],fov:40};
  const meta={reference_images:{front:'reference-front.png'},reference_cameras:{front},comparison_views:{
    front:{file:'references/front.png',camera:oblique},
    front_left:{file:'references/front_left.png',camera:oblique},
    back_left:{file:'references/front_left.png',camera:oblique},
    back_right:{file:'../../back_right.png',camera:oblique},
    front_right:{file:'references/front_right.png',camera:{...oblique,fov:0}}
  }};
  const views=comparableViews(meta);
  assert.deepEqual(views.map(v=>v.role),['front','front_left']);
  assert.equal(views[0].camera,front);
  assert.equal(views[1].camera,oblique);
  assert.equal(views[1].previewOnly,true);
  assert.deepEqual(Object.keys(meta.reference_cameras),['front']);
});

test('aspect comparison flags weak marks per angle and level and never follows arbitrary paths',async()=>{
  const e=()=>({hidden:true,classList:{toggle(){},remove(){}},style:{setProperty(){}},setAttribute(){},replaceChildren(){},focus(){},scrollIntoView(){}});
  globalThis.document={createElement:e};
  const nodes=Object.fromEntries(['toggle','root','angles','models','image','imageError','viewport','status','close','floor'].map(k=>[k,e()]));
  const urls=[];
  const vm=new ComparisonView(nodes,()=>({
    async load(url){urls.push(url);this.object={};},referenceView(){},originHeight(){return 80;},dispose(){}
  }));
  const meta={reference_images:{front:'reference-front.png',left:'reference-left.png'},reference_cameras:{front:camera,left:camera},
    lods:['model.glb','model-lod1.glb','model-lod2.glb'].map(file=>({file})),
    paint_variant:{method:'aspect',levels:[[.65,.3],[null,.66],[.5,.8]].map(([left,front])=>({adjusted:{front:[0,0,0,[front]],left:[0,0,0,[left]]}}))}};
  vm.setJob('/models/test/aspect',meta);
  vm.open();await Promise.resolve();
  assert.equal(vm.view.role,'front');
  assert.match(vm.buttons[0].button.textContent,/revisar/);
  assert.doesNotMatch(vm.buttons[1].button.textContent,/revisar/);
  assert.match(nodes.status.textContent,/30%/);
  vm.selectModel(vm.variants[1]);await Promise.resolve();
  assert.equal(vm.view.role,'front');
  assert.match(nodes.status.textContent,/66%/);
  assert.equal(urls[1],'/models/test/aspect/model-lod1.glb');
  vm.select(vm.views[1]);
  assert.match(nodes.status.textContent,/Sem marca/);
  vm.selectModel(vm.variants[2]);await Promise.resolve();
  assert.match(nodes.status.textContent,/50%/);
  vm.hide();
  meta.paint_variant.levels[2].adjusted.left[3]=[.1];
  vm.setJob('/models/test/aspect',meta);
  vm.open();await Promise.resolve();
  assert.equal(vm.view.role,'left');
  assert.equal(vm.variant.file,'model-lod2.glb');
  assert.match(nodes.status.textContent,/10%/);
  meta.lods[1].file='../other.glb';
  assert.equal(comparableModels(meta).length,1);
});
